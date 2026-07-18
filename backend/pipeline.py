"""
Pipecat Pipeline - Voice interview pipeline with SmallWebRTC transport
Uses AssemblyAI STT, Google TTS, and OpenAI/Groq LLM
Includes silence detection, user prompting, and transcript logging.
"""
import asyncio
import os
from datetime import datetime
from typing import Optional, Tuple

from loguru import logger
from pipecat.frames.frames import LLMMessagesFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.openai_llm_context import OpenAILLMContext
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport
from pipecat.transports.smallwebrtc.connection import SmallWebRTCConnection, IceServer
from pipecat.transports.base_transport import TransportParams

from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams

from config.settings import get_settings, load_custom_instructions, load_questions, load_sample_resume
from backend.processors.transcript_logger import TranscriptLogger
from backend.processors.transcript_processor import UserTranscriptProcessor, AssistantTranscriptProcessor
from backend.processors.user_idle_processor import UserIdleProcessor


# ICE servers for WebRTC connectivity
ICE_SERVERS = [
    IceServer(urls="stun:stun.l.google.com:19302"),
    IceServer(urls="stun:stun1.l.google.com:19302"),
]


async def create_and_run_pipeline(
    session_id: str,
    sdp_offer: str,
    settings
) -> Tuple[str, asyncio.Task, PipelineRunner]:
    """
    Create and run the interview pipeline with SmallWebRTC transport.
    
    Args:
        session_id: Unique session identifier
        sdp_offer: WebRTC SDP offer from client
        settings: Application settings
    
    Returns:
        Tuple of (sdp_answer, task, runner)
    """
    logger.info(f"Creating pipeline for session: {session_id}")
    
    # Initialize transcript logger
    transcript_logger = TranscriptLogger(
        session_id=session_id,
        output_dir=settings.transcript_dir
    )
    
    # Load interview configuration
    questions = load_questions()
    resume = load_sample_resume()
    custom_instructions = load_custom_instructions()
    
    # Set candidate info in transcript
    transcript_logger.set_candidate_name(resume.get("name", "Unknown"))
    
    # Build system prompt for the interview
    system_prompt = _build_system_prompt(
        custom_instructions=custom_instructions,
        resume=resume,
        questions=questions
    )
    
    # Create WebRTC connection and initialize with SDP offer
    webrtc_connection = SmallWebRTCConnection(ice_servers=ICE_SERVERS)
    await webrtc_connection.initialize(sdp=sdp_offer, type="offer")
    
    # Create SmallWebRTC transport with VAD
    transport = SmallWebRTCTransport(
        webrtc_connection=webrtc_connection,
        params=TransportParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            vad_enabled=True,
            vad_analyzer=SileroVADAnalyzer(
                params=VADParams(
                    min_volume=0.4,
                    start_secs=0.2,
                    stop_secs=0.8,
                )
            ),
            vad_audio_passthrough=True,
        )
    )
    
    # Initialize STT (AssemblyAI)
    from pipecat.services.assemblyai.stt import AssemblyAISTTService
    
    stt = AssemblyAISTTService(
        api_key=settings.assemblyai_api_key,
    )
    
    # Initialize TTS (Google Cloud)
    from pipecat.services.google.tts import GoogleTTSService
    
    # Set Google credentials environment variable
    credentials_path = os.path.join(
        os.path.dirname(os.path.dirname(__file__)),
        settings.google_cloud_tts_credentials
    )
    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = credentials_path
    
    tts = GoogleTTSService(
        voice_id=settings.tts_voice_name,
    )
    
    # Initialize LLM (OpenAI or Groq)
    if settings.llm_provider.lower() == "groq":
        from pipecat.services.groq.llm import GroqLLMService
        
        llm = GroqLLMService(
            api_key=settings.groq_api_key,
            model=settings.llm_model or "llama-3.1-70b-versatile",
        )
    else:
        from pipecat.services.openai.llm import OpenAILLMService
        
        llm = OpenAILLMService(
            api_key=settings.openai_api_key,
            model=settings.llm_model or "gpt-4",
        )
    
    # Create LLM context with system prompt and initial greeting
    messages = [
        {
            "role": "system",
            "content": system_prompt
        },
    ]
    
    context = OpenAILLMContext(messages)
    context_aggregator = llm.create_context_aggregator(context)
    
    # Create transcript processors
    user_transcript = UserTranscriptProcessor(transcript_logger=transcript_logger)
    assistant_transcript = AssistantTranscriptProcessor(transcript_logger=transcript_logger)
    
    # Define termination callback for idle processor
    async def on_interview_terminate():
        """Called when interview is auto-terminated due to user inactivity."""
        logger.warning(f"🛑 Auto-terminating interview session {session_id} due to user inactivity")
        transcript_logger.add_message("System", "Interview auto-terminated due to user inactivity")
        transcript_logger.finalize(summary="Interview auto-terminated - user unresponsive after multiple prompts")
    
    # Create user idle processor for silence detection with termination callback
    user_idle = UserIdleProcessor(
        prompt_seconds=settings.silence_prompt_seconds,
        threshold_seconds=settings.silence_threshold_seconds,
        max_threshold_attempts=settings.silence_max_attempts,  # Ask "are you there?" up to N times before terminating
        on_terminate=on_interview_terminate,
    )
    
    # Build the pipeline
    # Flow: Transport Input -> STT -> UserTranscript -> IdleProcessor -> LLM Context -> LLM -> AssistantTranscript -> TTS -> Transport Output
    pipeline = Pipeline([
        transport.input(),
        stt,
        user_transcript,           # Log user speech
        user_idle,                 # Monitor for silence
        context_aggregator.user(),
        llm,
        assistant_transcript,      # Log assistant speech
        tts,
        transport.output(),
        context_aggregator.assistant(),
    ])
    
    # Create pipeline task with params
    task = PipelineTask(
        pipeline,
        params=PipelineParams(
            allow_interruptions=True,
            enable_metrics=True,
            enable_usage_metrics=True,
        ),
    )
    
    # Set up event handlers
    @transport.event_handler("on_client_connected")
    async def on_client_connected(transport, client):
        logger.info(f"Client connected: {client}")
        transcript_logger.add_message("System", "Interview session started")
        # Send initial greeting when client connects
        await task.queue_frames([
            LLMMessagesFrame(messages),
        ])
    
    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport, client):
        logger.info(f"Client disconnected: {client}")
        transcript_logger.add_message("System", "Interview session ended")
        # Save transcript when client disconnects
        transcript_logger.finalize(summary="Interview completed")
        await task.cancel()
    
    # Create runner
    runner = PipelineRunner()
    
    # Get SDP answer from the WebRTC connection
    answer = webrtc_connection.get_answer()
    sdp_answer = answer["sdp"] if answer else None
    
    if not sdp_answer:
        raise Exception("Failed to generate SDP answer")
    
    # Start pipeline in background task
    async def run_pipeline_with_cleanup():
        """Run pipeline and ensure transcript is saved."""
        try:
            await runner.run(task)
        finally:
            # Ensure transcript is saved even on unexpected termination
            if not transcript_logger.transcript.get("end_time"):
                transcript_logger.finalize(summary="Interview terminated")
            logger.info(f"Pipeline completed for session: {session_id}")
    
    pipeline_task = asyncio.create_task(
        run_pipeline_with_cleanup(),
        name=f"pipeline_{session_id}"
    )
    
    logger.info(f"Pipeline started for session: {session_id}")
    
    return sdp_answer, pipeline_task, runner


def _build_system_prompt(
    custom_instructions: str,
    resume: dict,
    questions: list
) -> str:
    """Build the system prompt for the interviewer AI."""
    
    # Format questions for the prompt
    questions_text = "\n".join([f"- {q}" for q in questions])
    
    # Format resume info
    candidate_name = resume.get("name", "the candidate")
    skills = ", ".join(resume.get("skills", []))
    
    experience_text = ""
    for exp in resume.get("experience", []):
        experience_text += f"- {exp.get('role', 'Role')} at {exp.get('company', 'Company')} ({exp.get('years', 0)} years)\n"
    
    system_prompt = f"""You are a professional AI recruiter conducting a voice interview. You should be warm, professional, and conversational.

{custom_instructions}

## CANDIDATE INFORMATION
Name: {candidate_name}
Skills: {skills}
Experience:
{experience_text}

## INTERVIEW QUESTIONS TO COVER
{questions_text}

## GUIDELINES
1. Start with a warm greeting and introduce yourself
2. Ask one question at a time and wait for the response
3. Listen carefully and ask relevant follow-up questions
4. Be conversational - don't sound robotic
5. Keep responses concise - this is a voice conversation
6. If the candidate seems stuck, offer gentle encouragement
7. After covering all questions, thank them and conclude

## IMPORTANT
- Speak naturally as this is a voice interview
- Keep responses brief (2-3 sentences typically)
- Use conversational language
- React naturally to what the candidate says
- Start by greeting the candidate and asking them to introduce themselves"""

    return system_prompt


class InterviewContext:
    """
    Tracks interview context and state.
    Used for logging and analytics.
    """
    
    def __init__(self, session_id: str):
        self.session_id = session_id
        self.start_time = datetime.now()
        self.questions_asked = 0
        self.conversation_history = []
        self.is_complete = False
    
    def add_exchange(self, speaker: str, text: str):
        """Add an exchange to history."""
        self.conversation_history.append({
            "speaker": speaker,
            "text": text,
            "timestamp": datetime.now().isoformat()
        })
    
    def get_duration_minutes(self) -> float:
        """Get interview duration in minutes."""
        return (datetime.now() - self.start_time).total_seconds() / 60
    
    def get_summary(self) -> dict:
        """Get interview summary."""
        return {
            "session_id": self.session_id,
            "duration_minutes": round(self.get_duration_minutes(), 2),
            "questions_asked": self.questions_asked,
            "total_exchanges": len(self.conversation_history),
            "is_complete": self.is_complete
        }