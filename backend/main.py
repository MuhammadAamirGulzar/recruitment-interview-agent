"""
FastAPI Server - Main entry point for voice interview system
Handles WebRTC connections via Pipecat SmallWebRTC transport
"""
import asyncio
import os
import sys
from pathlib import Path
from typing import Dict

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from loguru import logger

# Add parent directory to path for imports
sys.path.append(str(Path(__file__).parent.parent))

from config.settings import get_settings

# Ensure logs directory exists
logs_dir = Path(__file__).parent.parent / "logs"
logs_dir.mkdir(parents=True, exist_ok=True)
(logs_dir / "transcripts").mkdir(parents=True, exist_ok=True)

# Configure logger
logger.remove()  # Remove default handler

# Console logging
logger.add(
    sys.stderr,
    level="INFO",
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>"
)

# File logging - main server log
logger.add(
    str(logs_dir / "server.log"),
    rotation="1 day",
    retention="7 days",
    level="INFO",
    format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}"
)

# File logging - debug log with more details
logger.add(
    str(logs_dir / "debug.log"),
    rotation="1 day",
    retention="3 days",
    level="DEBUG",
    format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} - {message}"
)

# File logging - interview-specific log
logger.add(
    str(logs_dir / "interviews.log"),
    rotation="1 day",
    retention="14 days",
    level="INFO",
    filter=lambda record: "interview" in record["name"].lower() or "pipeline" in record["name"].lower() or "transcript" in record["name"].lower(),
    format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}"
)

# Initialize FastAPI app
app = FastAPI(
    title="Voice Recruiter API",
    description="AI-powered voice interview system using Pipecat WebRTC",
    version="2.0.0"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Settings
settings = get_settings()

# Mount static files (frontend)
frontend_dir = Path(__file__).parent.parent / "frontend"
if frontend_dir.exists():
    app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")

# Active interview sessions - stores pipeline runners
active_sessions: Dict[str, dict] = {}


@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve frontend"""
    frontend_path = Path(__file__).parent.parent / "frontend" / "index.html"
    if frontend_path.exists():
        return HTMLResponse(content=frontend_path.read_text())
    return HTMLResponse(content="<h1>Voice Recruiter API</h1><p>Frontend not found</p>")


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "active_sessions": len(active_sessions),
        "version": "2.0.0",
        "transport": "SmallWebRTC"
    }


@app.get("/api/config")
async def get_config():
    """Get client configuration for WebRTC"""
    return {
        "silence_threshold": settings.silence_threshold_seconds,
        "max_duration_minutes": settings.max_interview_duration_minutes,
        "voice_name": settings.tts_voice_name,
        "sample_rate": settings.stt_sample_rate,
        "transport": "webrtc"
    }


@app.post("/api/interview/start")
async def start_interview():
    """
    Initialize a new interview session.
    Returns session_id and WebRTC connection info.
    """
    try:
        import uuid
        session_id = f"session_{uuid.uuid4().hex[:8]}"
        
        logger.info(f"Creating new interview session: {session_id}")
        
        # Create session entry
        active_sessions[session_id] = {
            "status": "created",
            "task": None,
            "runner": None
        }
        
        return {
            "session_id": session_id,
            "status": "ready",
            "message": "Interview session created. Connect via WebRTC endpoint."
        }
    
    except Exception as e:
        logger.error(f"Failed to start interview: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/rtc-connect")
async def rtc_connect(request: Request):
    """
    WebRTC connection endpoint for SmallWebRTC transport.
    This handles the SDP offer/answer exchange for WebRTC connection.
    """
    try:
        from backend.pipeline import create_and_run_pipeline
        
        body = await request.json()
        session_id = body.get("session_id")
        sdp_offer = body.get("sdp")
        rtc_type = body.get("type")
        
        if not session_id or session_id not in active_sessions:
            raise HTTPException(status_code=400, detail="Invalid or missing session_id")
        
        if not sdp_offer:
            raise HTTPException(status_code=400, detail="Missing SDP offer")
        
        logger.info(f"WebRTC connect request for session: {session_id}")
        
        # Create and configure the pipeline with SmallWebRTC transport
        sdp_answer, task, runner = await create_and_run_pipeline(
            session_id=session_id,
            sdp_offer=sdp_offer,
            settings=settings
        )
        
        # Store pipeline references
        active_sessions[session_id]["task"] = task
        active_sessions[session_id]["runner"] = runner
        active_sessions[session_id]["status"] = "connected"
        
        return JSONResponse({
            "status": "connected",
            "sdp": sdp_answer,
            "type": "answer",
            "session_id": session_id
        })
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"WebRTC connect failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/interview/{session_id}/stop")
async def stop_interview(session_id: str):
    """Stop an active interview session"""
    try:
        if session_id not in active_sessions:
            raise HTTPException(status_code=404, detail="Session not found")
        
        session = active_sessions[session_id]
        
        logger.info(f"Stopping interview session: {session_id}")
        
        # Cancel the task if running
        task = session.get("task")
        if task and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        
        # Cleanup session
        del active_sessions[session_id]
        
        return {
            "session_id": session_id,
            "status": "stopped",
            "message": "Interview stopped successfully"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to stop interview: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/interview/{session_id}/status")
async def get_interview_status(session_id: str):
    """Get current status of an interview session"""
    if session_id not in active_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = active_sessions[session_id]
    
    return {
        "session_id": session_id,
        "status": session.get("status", "unknown"),
        "is_running": session.get("task") is not None and not session.get("task").done()
    }


@app.get("/api/transcripts")
async def list_transcripts():
    """List all available interview transcripts"""
    try:
        transcript_dir = Path(settings.transcript_dir)
        transcripts = []
        
        if transcript_dir.exists():
            for file in transcript_dir.glob("interview_*.json"):
                transcripts.append({
                    "filename": file.name,
                    "session_id": file.stem.replace("interview_", ""),
                    "size": file.stat().st_size,
                    "modified": file.stat().st_mtime
                })
        
        return {
            "count": len(transcripts),
            "transcripts": transcripts
        }
    
    except Exception as e:
        logger.error(f"Failed to list transcripts: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/transcripts/{session_id}")
async def get_transcript(session_id: str):
    """Get transcript for a specific session"""
    try:
        import json
        transcript_path = Path(settings.transcript_dir) / f"interview_{session_id}.json"
        
        if not transcript_path.exists():
            raise HTTPException(status_code=404, detail="Transcript not found")
        
        with open(transcript_path, 'r') as f:
            transcript = json.load(f)
        
        return transcript
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get transcript: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Startup event
@app.on_event("startup")
async def startup_event():
    logger.info("=" * 60)
    logger.info("Voice Recruiter API Starting...")
    logger.info(f"Transport: SmallWebRTC (Pipecat)")
    logger.info(f"Host: {settings.host}:{settings.port}")
    logger.info(f"LLM Provider: {settings.llm_provider} ({settings.llm_model})")
    logger.info(f"STT: AssemblyAI")
    logger.info(f"TTS: Google Cloud ({settings.tts_voice_name})")
    logger.info(f"Silence Prompt: {settings.silence_prompt_seconds}s")
    logger.info(f"Silence Threshold: {settings.silence_threshold_seconds}s")
    logger.info(f"Transcript Dir: {settings.transcript_dir}")
    logger.info("=" * 60)


# Shutdown event
@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Shutting down Voice Recruiter API...")
    
    # Stop all active sessions
    for session_id in list(active_sessions.keys()):
        try:
            session = active_sessions[session_id]
            task = session.get("task")
            if task and not task.done():
                task.cancel()
        except Exception as e:
            logger.error(f"Error stopping session {session_id}: {e}")
    
    active_sessions.clear()
    logger.info("Shutdown complete")


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "backend.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        log_level=settings.log_level.lower()
    )