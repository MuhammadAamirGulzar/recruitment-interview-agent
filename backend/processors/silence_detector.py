"""
Silence Detector - Utility for monitoring candidate silence
Note: Pipecat handles VAD (Voice Activity Detection) internally via the transport.
This module provides configuration and utility functions for silence handling.
"""
from loguru import logger
from typing import Optional, Callable
from dataclasses import dataclass


@dataclass
class SilenceConfig:
    """Configuration for silence detection."""
    threshold_seconds: int = 20
    max_prompts: int = 3
    adaptive: bool = False
    
    # Context-specific thresholds (for adaptive mode)
    greeting_threshold: int = 15
    simple_threshold: int = 20
    technical_threshold: int = 30
    thinking_threshold: int = 40
    conclusion_threshold: int = 15


def create_silence_config(
    threshold_seconds: int = 20,
    max_prompts: int = 3,
    adaptive: bool = False
) -> SilenceConfig:
    """
    Factory function to create silence configuration.
    
    Args:
        threshold_seconds: Default silence duration before prompting
        max_prompts: Maximum number of prompts before flagging issue
        adaptive: Use adaptive thresholds based on context
    
    Returns:
        SilenceConfig instance
    """
    return SilenceConfig(
        threshold_seconds=threshold_seconds,
        max_prompts=max_prompts,
        adaptive=adaptive
    )


def get_silence_prompt(attempt: int, max_prompts: int = 3) -> str:
    """
    Get appropriate silence prompt based on attempt number.
    Prompts escalate from gentle to more direct.
    
    Args:
        attempt: Current prompt attempt number (1-based)
        max_prompts: Maximum number of prompts
    
    Returns:
        Appropriate prompt text
    """
    if attempt >= max_prompts:
        # Final attempt - check connection
        return (
            "I'm not receiving any response. Let's make sure we're still connected. "
            "If you can hear me, please say something or we may need to reconnect."
        )
    
    # Escalating prompts
    prompts = [
        # First prompt - gentle and encouraging
        "Take your time, no rush at all. I'm here when you're ready to continue.",
        
        # Second prompt - check if they're there
        "Are you still there? Feel free to take a moment to gather your thoughts. "
        "Just let me know when you're ready.",
        
        # Third prompt - technical check
        "I want to make sure we have a good connection. "
        "Can you hear me clearly? Please respond if you're still there."
    ]
    
    # Return appropriate prompt
    index = min(attempt - 1, len(prompts) - 1)
    return prompts[index]


def get_threshold_for_context(context: str, config: SilenceConfig) -> int:
    """
    Get silence threshold for a specific interview context.
    
    Args:
        context: Interview context (greeting, simple, technical, thinking, conclusion)
        config: Silence configuration
    
    Returns:
        Threshold in seconds
    """
    if not config.adaptive:
        return config.threshold_seconds
    
    context_thresholds = {
        "greeting": config.greeting_threshold,
        "simple": config.simple_threshold,
        "technical": config.technical_threshold,
        "thinking": config.thinking_threshold,
        "conclusion": config.conclusion_threshold,
    }
    
    return context_thresholds.get(context.lower(), config.threshold_seconds)


class SilenceTracker:
    """
    Tracks silence patterns during an interview.
    Used for analytics and improving interview experience.
    """
    
    def __init__(self, config: Optional[SilenceConfig] = None):
        self.config = config or SilenceConfig()
        self.silence_events = []
        self.prompt_count = 0
        self.current_context = "normal"
        
        logger.info(
            f"SilenceTracker initialized (threshold: {self.config.threshold_seconds}s, "
            f"adaptive: {self.config.adaptive})"
        )
    
    def record_silence_event(self, duration_seconds: float, context: str = "normal"):
        """Record a silence event for analytics."""
        self.silence_events.append({
            "duration_seconds": duration_seconds,
            "context": context,
            "threshold": get_threshold_for_context(context, self.config)
        })
    
    def record_prompt(self):
        """Record that a silence prompt was issued."""
        self.prompt_count += 1
    
    def set_context(self, context: str):
        """Set current interview context for adaptive thresholds."""
        self.current_context = context
        if self.config.adaptive:
            logger.debug(
                f"Context set to '{context}' - "
                f"threshold: {get_threshold_for_context(context, self.config)}s"
            )
    
    def get_current_threshold(self) -> int:
        """Get threshold for current context."""
        return get_threshold_for_context(self.current_context, self.config)
    
    def get_stats(self) -> dict:
        """Get silence tracking statistics."""
        if not self.silence_events:
            return {
                "total_events": 0,
                "prompts_issued": self.prompt_count,
                "average_duration": 0,
                "max_duration": 0
            }
        
        durations = [e["duration_seconds"] for e in self.silence_events]
        return {
            "total_events": len(self.silence_events),
            "prompts_issued": self.prompt_count,
            "average_duration": sum(durations) / len(durations),
            "max_duration": max(durations),
            "events": self.silence_events
        }
    
    def reset(self):
        """Reset tracker state."""
        self.silence_events = []
        self.prompt_count = 0
        self.current_context = "normal"
        logger.debug("SilenceTracker reset")