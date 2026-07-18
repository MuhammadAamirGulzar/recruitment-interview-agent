"""
Processors module - Custom Pipecat frame processors

Includes:
- transcript_logger: Saves interview conversations to JSON files
- transcript_processor: Captures speech in pipeline for logging
- user_idle_processor: Detects silence and prompts user
- silence_detector: VAD-based silence detection utilities
- dispatcher: Interview state management
"""

from backend.processors.transcript_logger import TranscriptLogger, create_transcript_logger
from backend.processors.transcript_processor import (
    UserTranscriptProcessor,
    AssistantTranscriptProcessor,
    TranscriptProcessor,
)
from backend.processors.user_idle_processor import UserIdleProcessor

__all__ = [
    "TranscriptLogger",
    "create_transcript_logger",
    "UserTranscriptProcessor",
    "AssistantTranscriptProcessor",
    "TranscriptProcessor",
    "UserIdleProcessor",
]