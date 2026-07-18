"""
User Idle Processor - Detects silence and prompts user
Tracks user activity based on actual transcriptions (not VAD) and sends prompts when user is idle.

IMPORTANT: Only resets timer on actual transcription text, NOT on VAD events.
This prevents background noise from incorrectly resetting the idle timer.
"""
import asyncio
import time
from typing import Optional, Callable

from loguru import logger
from pipecat.frames.frames import (
    Frame,
    TextFrame,
    StartFrame,
    EndFrame,
    CancelFrame,
    TranscriptionFrame,
    InterimTranscriptionFrame,
    UserStartedSpeakingFrame,
    UserStoppedSpeakingFrame,
    TTSStartedFrame,
    TTSStoppedFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor


class UserIdleProcessor(FrameProcessor):
    """
    Monitors user speech activity and sends prompts when user is idle.
    
    IMPORTANT: Only resets timer on actual transcriptions with real text,
    NOT on VAD events which can trigger from background noise.
    
    - After `prompt_seconds` of silence: Sends a gentle encouragement
    - After `threshold_seconds` of silence: Asks if user is still there
    - Repeats threshold prompt up to `max_threshold_attempts` times
    - Auto-terminates interview after max attempts with no response
    """
    
    # Gentle prompts after short silence
    GENTLE_PROMPTS = [
        "Take your time, I'm here when you're ready.",
        "No rush, think it through.",
        "I'm listening whenever you're ready to continue.",
    ]
    
    # Threshold prompts after long silence (will repeat)
    THRESHOLD_PROMPTS = [
        "I haven't heard from you in a while. Are you still there?",
        "Hello? Would you like to continue with the interview?",
        "I'm still here. If you'd like to continue, please let me know.",
    ]
    
    # Final warning before termination
    FINAL_WARNING = "I haven't heard from you for quite some time. I'll end the interview now, but feel free to start a new session whenever you're ready. Thank you for your time!"
    
    def __init__(
        self,
        *,
        prompt_seconds: float = 8.0,
        threshold_seconds: float = 20.0,
        max_threshold_attempts: int = 3,
        on_terminate: Optional[Callable] = None,
        **kwargs
    ):
        """
        Initialize the user idle processor.
        
        Args:
            prompt_seconds: Seconds of silence before gentle prompt
            threshold_seconds: Seconds of silence before threshold prompt
            max_threshold_attempts: Number of threshold prompts before terminating
            on_terminate: Callback when interview should terminate
        """
        super().__init__(**kwargs)
        
        self._prompt_seconds = prompt_seconds
        self._threshold_seconds = threshold_seconds
        self._max_threshold_attempts = max_threshold_attempts
        self._on_terminate = on_terminate
        
        self._last_user_speech_time = time.time()
        self._ai_is_speaking = False
        self._gentle_prompt_sent = False
        self._threshold_attempt_count = 0
        self._last_prompt_time = time.time()
        self._prompt_index = 0
        self._monitor_task: Optional[asyncio.Task] = None
        self._running = False
        self._started = False
        self._terminated = False
        
        logger.info(
            f"UserIdleProcessor initialized: gentle={prompt_seconds}s, threshold={threshold_seconds}s, max_attempts={max_threshold_attempts}"
        )
    
    async def process_frame(self, frame: Frame, direction: FrameDirection):
        """Process incoming frames and track user activity."""
        await super().process_frame(frame, direction)
        
        # Don't process if terminated
        if self._terminated:
            await self.push_frame(frame, direction)
            return
        
        # Handle lifecycle frames - start monitoring
        if isinstance(frame, StartFrame):
            await self._start_monitoring()
        
        # Handle lifecycle frames - stop monitoring
        elif isinstance(frame, (EndFrame, CancelFrame)):
            await self._stop_monitoring()
        
        # Track AI speaking (don't prompt while AI is talking)
        elif isinstance(frame, TTSStartedFrame):
            self._ai_is_speaking = True
            logger.debug("AI started speaking")
        
        elif isinstance(frame, TTSStoppedFrame):
            self._ai_is_speaking = False
            # Only reset timer after AI speaks if this wasn't an idle prompt
            # The key is to track time since LAST USER SPEECH, not since AI stopped
            logger.debug("AI stopped speaking")
        
        # ONLY reset on actual transcriptions with real text content
        elif isinstance(frame, TranscriptionFrame):
            if frame.text and frame.text.strip():
                self._reset_on_user_speech()
                logger.info(f"📝 User transcription: '{frame.text[:50]}' - idle timer reset")
        
        # InterimTranscriptionFrame also indicates user is speaking
        elif isinstance(frame, InterimTranscriptionFrame):
            if frame.text and frame.text.strip() and len(frame.text.strip()) > 2:
                self._reset_on_user_speech()
                logger.debug(f"User speaking (interim): '{frame.text[:30]}...'")
        
        # Pass frame through
        await self.push_frame(frame, direction)
    
    async def _start_monitoring(self):
        """Start the idle monitoring task."""
        if self._started:
            return
        self._started = True
        self._running = True
        self._last_user_speech_time = time.time()
        self._last_prompt_time = time.time()
        self._monitor_task = asyncio.create_task(self._monitor_idle())
        logger.info("🎯 UserIdleProcessor: Started monitoring for user silence")
    
    async def _stop_monitoring(self):
        """Stop the idle monitoring task."""
        self._running = False
        self._started = False
        if self._monitor_task:
            self._monitor_task.cancel()
            try:
                await self._monitor_task
            except asyncio.CancelledError:
                pass
            self._monitor_task = None
        logger.info("UserIdleProcessor: Stopped monitoring")
    
    def _reset_on_user_speech(self):
        """Reset all idle tracking when user actually speaks."""
        self._last_user_speech_time = time.time()
        self._last_prompt_time = time.time()
        self._gentle_prompt_sent = False
        self._threshold_attempt_count = 0  # Reset attempts when user speaks
        logger.debug("User spoke - all idle counters reset")
    
    async def _monitor_idle(self):
        """Background task to monitor user idle time."""
        logger.info(f"⏱️ Idle monitor started - gentle at {self._prompt_seconds}s, threshold at {self._threshold_seconds}s, max {self._max_threshold_attempts} attempts")
        
        while self._running and not self._terminated:
            try:
                await asyncio.sleep(1.0)  # Check every second
                
                # Don't check while AI is speaking
                if self._ai_is_speaking:
                    continue
                
                # Time since last user speech
                idle_since_speech = time.time() - self._last_user_speech_time
                # Time since last prompt (for repeat threshold prompts)
                idle_since_prompt = time.time() - self._last_prompt_time
                
                # Log idle time periodically for debugging (every 5 seconds)
                if int(idle_since_speech) % 5 == 0 and int(idle_since_speech) > 0:
                    logger.debug(
                        f"⏱️ User idle: {int(idle_since_speech)}s since speech, "
                        f"{int(idle_since_prompt)}s since prompt, "
                        f"attempts: {self._threshold_attempt_count}/{self._max_threshold_attempts}"
                    )
                
                # Check for termination (exceeded max attempts)
                if self._threshold_attempt_count >= self._max_threshold_attempts:
                    if idle_since_prompt >= self._threshold_seconds:
                        await self._terminate_interview()
                        break
                
                # Check for threshold prompt (repeating after each threshold_seconds)
                elif self._threshold_attempt_count > 0:
                    # Already sent at least one threshold prompt, check if time to repeat
                    if idle_since_prompt >= self._threshold_seconds:
                        await self._send_threshold_prompt()
                
                # Check for first threshold prompt
                elif idle_since_speech >= self._threshold_seconds and self._gentle_prompt_sent:
                    await self._send_threshold_prompt()
                
                # Check for gentle prompt (only once)
                elif idle_since_speech >= self._prompt_seconds and not self._gentle_prompt_sent:
                    await self._send_gentle_prompt()
            
            except asyncio.CancelledError:
                logger.debug("Idle monitor cancelled")
                break
            except Exception as e:
                logger.error(f"Error in idle monitor: {e}")
    
    async def _send_gentle_prompt(self):
        """Send a gentle encouragement prompt."""
        prompt = self.GENTLE_PROMPTS[self._prompt_index % len(self.GENTLE_PROMPTS)]
        self._prompt_index += 1
        self._gentle_prompt_sent = True
        self._last_prompt_time = time.time()
        
        logger.info(f"🔔 Sending GENTLE prompt (1/1): '{prompt}'")
        
        await self.push_frame(TextFrame(text=prompt), FrameDirection.DOWNSTREAM)
    
    async def _send_threshold_prompt(self):
        """Send a threshold warning prompt."""
        self._threshold_attempt_count += 1
        self._last_prompt_time = time.time()
        
        prompt = self.THRESHOLD_PROMPTS[
            (self._threshold_attempt_count - 1) % len(self.THRESHOLD_PROMPTS)
        ]
        
        remaining = self._max_threshold_attempts - self._threshold_attempt_count
        logger.info(
            f"⚠️ Sending THRESHOLD prompt ({self._threshold_attempt_count}/{self._max_threshold_attempts}): '{prompt}' "
            f"[{remaining} attempts remaining before termination]"
        )
        
        await self.push_frame(TextFrame(text=prompt), FrameDirection.DOWNSTREAM)
    
    async def _terminate_interview(self):
        """Terminate the interview after max attempts."""
        self._terminated = True
        
        logger.warning(f"🛑 TERMINATING interview - no response after {self._max_threshold_attempts} threshold prompts")
        
        # Send final message
        await self.push_frame(TextFrame(text=self.FINAL_WARNING), FrameDirection.DOWNSTREAM)
        
        # Wait for TTS to finish speaking the final message
        await asyncio.sleep(5)
        
        # Call termination callback if provided
        if self._on_terminate:
            try:
                await self._on_terminate()
            except Exception as e:
                logger.error(f"Error in termination callback: {e}")
        
        # Push end frame to stop the pipeline
        await self.push_frame(EndFrame(), FrameDirection.DOWNSTREAM)
    
    def get_idle_time(self) -> float:
        """Get current idle time in seconds since last user speech."""
        return time.time() - self._last_user_speech_time
    
    def get_threshold_attempts(self) -> int:
        """Get number of threshold prompts sent."""
        return self._threshold_attempt_count
