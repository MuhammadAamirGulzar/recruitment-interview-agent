"""
STT Service - AssemblyAI Speech-to-Text configuration for Pipecat
This module provides configuration and utilities for AssemblyAI STT.
The actual STT service is created directly in the pipeline using Pipecat's AssemblyAISTTService.
"""
from loguru import logger
from typing import Optional


class STTConfig:
    """
    Configuration for AssemblyAI STT service.
    Used to configure the STT parameters for the interview pipeline.
    """
    
    def __init__(
        self,
        api_key: str,
        sample_rate: int = 16000,
        language: str = "en",
    ):
        self.api_key = api_key
        self.sample_rate = sample_rate
        self.language = language
        
        logger.info(
            f"STTConfig initialized (sample_rate: {sample_rate}, language: {language})"
        )
    
    def to_dict(self) -> dict:
        """Convert config to dictionary for service initialization."""
        return {
            "api_key": self.api_key,
            "sample_rate": self.sample_rate,
        }


def create_stt_config(
    api_key: str,
    language: str = "en",
    sample_rate: int = 16000
) -> STTConfig:
    """
    Factory function to create STT configuration.
    
    Args:
        api_key: AssemblyAI API key
        language: Language code (e.g., "en" for English)
        sample_rate: Audio sample rate in Hz
    
    Returns:
        STTConfig instance
    """
    return STTConfig(
        api_key=api_key,
        language=language,
        sample_rate=sample_rate
    )


def get_assemblyai_stt_service(config: STTConfig):
    """
    Get AssemblyAI STT service instance for Pipecat pipeline.
    
    Args:
        config: STT configuration
    
    Returns:
        Pipecat AssemblyAISTTService instance
    """
    try:
        from pipecat.services.assemblyai import AssemblyAISTTService
        
        return AssemblyAISTTService(
            api_key=config.api_key,
            sample_rate=config.sample_rate,
        )
    except ImportError as e:
        logger.error(f"Failed to import AssemblyAI service: {e}")
        logger.error("Install with: pip install 'pipecat-ai[assemblyai]'")
        raise


# Supported languages for AssemblyAI
SUPPORTED_LANGUAGES = {
    "en": "English",
    "es": "Spanish",
    "fr": "French",
    "de": "German",
    "it": "Italian",
    "pt": "Portuguese",
    "nl": "Dutch",
    "ja": "Japanese",
    "ko": "Korean",
    "zh": "Chinese",
}


def list_supported_languages() -> dict:
    """Get list of supported languages for AssemblyAI."""
    return SUPPORTED_LANGUAGES.copy()