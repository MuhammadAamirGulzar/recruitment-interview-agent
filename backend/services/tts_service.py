"""
TTS Service - Google Cloud Text-to-Speech configuration for Pipecat
This module provides configuration and utilities for Google Cloud TTS.
The actual TTS service is created directly in the pipeline using Pipecat's GoogleTTSService.
"""
import os
from typing import Optional
from loguru import logger


class TTSConfig:
    """
    Configuration for Google Cloud TTS service.
    Used to configure the TTS parameters for the interview pipeline.
    Note: Streaming synthesis requires Chirp 3 HD voices.
    """
    
    def __init__(
        self,
        credentials_path: str,
        voice_name: str = "en-US-Chirp3-HD-Charon",
        language_code: str = "en-US",
        speaking_rate: float = 1.0,
        pitch: float = 0.0,
        sample_rate: int = 16000
    ):
        self.credentials_path = credentials_path
        self.voice_name = voice_name
        self.language_code = language_code
        self.speaking_rate = speaking_rate
        self.pitch = pitch
        self.sample_rate = sample_rate
        
        # Set environment variable for Google credentials
        if os.path.exists(credentials_path):
            os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = credentials_path
            logger.info(f"Google credentials set from: {credentials_path}")
        else:
            logger.warning(f"Google credentials file not found: {credentials_path}")
        
        logger.info(
            f"TTSConfig initialized (voice: {voice_name}, rate: {speaking_rate}, pitch: {pitch})"
        )
    
    def to_dict(self) -> dict:
        """Convert config to dictionary for service initialization."""
        return {
            "voice_id": self.voice_name,
            "sample_rate": self.sample_rate,
        }


def create_tts_config(
    credentials_path: str,
    voice_name: str = "en-US-Chirp3-HD-Zephyr",
    language_code: str = "en-US",
    speaking_rate: float = 1.0,
    pitch: float = 0.0,
    sample_rate: int = 16000
) -> TTSConfig:
    """
    Factory function to create TTS configuration.
    
    Args:
        credentials_path: Path to Google Cloud service account JSON
        voice_name: Google TTS voice ID (e.g., "en-US-Neural2-F")
        language_code: Language code (e.g., "en-US")
        speaking_rate: Speech speed (0.25 to 4.0)
        pitch: Voice pitch adjustment (-20.0 to 20.0)
        sample_rate: Audio sample rate in Hz
    
    Returns:
        TTSConfig instance
    """
    return TTSConfig(
        credentials_path=credentials_path,
        voice_name=voice_name,
        language_code=language_code,
        speaking_rate=speaking_rate,
        pitch=pitch,
        sample_rate=sample_rate
    )


def get_google_tts_service(config: TTSConfig):
    """
    Get Google TTS service instance for Pipecat pipeline.
    
    Args:
        config: TTS configuration
    
    Returns:
        Pipecat GoogleTTSService instance
    
    Note:
        Streaming synthesis requires Chirp 3 HD voices.
    """
    try:
        from pipecat.services.google.tts import GoogleTTSService
        
        return GoogleTTSService(
            voice_id=config.voice_name,
        )
    except ImportError as e:
        logger.error(f"Failed to import Google TTS service: {e}")
        logger.error("Install with: pip install 'pipecat-ai[google]'")
        raise


# Available Google TTS Chirp 3 HD voices for streaming synthesis
# Note: Only Chirp 3 HD voices support streaming synthesis
AVAILABLE_VOICES = {
    "en-US": [
        # Chirp 3 HD voices (required for streaming)
        "en-US-Chirp3-HD-Achernar",
        "en-US-Chirp3-HD-Aoede",
        "en-US-Chirp3-HD-Charon",      # Default - professional female
        "en-US-Chirp3-HD-Fenrir",
        "en-US-Chirp3-HD-Kore",
        "en-US-Chirp3-HD-Leda",
        "en-US-Chirp3-HD-Orus",
        "en-US-Chirp3-HD-Puck",
        "en-US-Chirp3-HD-Schedar",
        "en-US-Chirp3-HD-Zephyr",
    ],
    "en-GB": [
        "en-GB-Chirp3-HD-Achernar",
        "en-GB-Chirp3-HD-Aoede",
        "en-GB-Chirp3-HD-Charon",
        "en-GB-Chirp3-HD-Fenrir",
        "en-GB-Chirp3-HD-Kore",
    ],
    "en-AU": [
        "en-AU-Chirp3-HD-Achernar",
        "en-AU-Chirp3-HD-Aoede",
        "en-AU-Chirp3-HD-Charon",
        "en-AU-Chirp3-HD-Fenrir",
    ]
}


def list_available_voices(language_code: str = "en-US") -> list:
    """Get list of available voices for a language."""
    return AVAILABLE_VOICES.get(language_code, [])


def get_voice_info(voice_name: str) -> dict:
    """Get information about a specific voice."""
    voice_info = {
        "en-US-Chirp3-HD-Charon": {
            "name": "en-US-Chirp3-HD-Charon",
            "gender": "Female",
            "type": "Chirp3-HD",
            "description": "Professional female voice, great for interviews (streaming supported)"
        },
        "en-US-Chirp3-HD-Fenrir": {
            "name": "en-US-Chirp3-HD-Fenrir",
            "gender": "Male",
            "type": "Chirp3-HD",
            "description": "Professional male voice (streaming supported)"
        },
        "en-US-Chirp3-HD-Aoede": {
            "name": "en-US-Chirp3-HD-Aoede",
            "gender": "Female",
            "type": "Chirp3-HD",
            "description": "Warm female voice (streaming supported)"
        },
        "en-US-Chirp3-HD-Puck": {
            "name": "en-US-Chirp3-HD-Puck",
            "gender": "Male",
            "type": "Chirp3-HD",
            "description": "Friendly male voice (streaming supported)"
        },
    }
    return voice_info.get(voice_name, {"name": voice_name, "type": "Chirp3-HD", "description": "Chirp 3 HD voice"})