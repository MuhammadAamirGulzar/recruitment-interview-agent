"""
Configuration settings for Voice Recruiter application.
Loads settings from environment variables and .env file.
"""
from pydantic_settings import BaseSettings
from pydantic import Field
from pathlib import Path
from dotenv import load_dotenv
import os

# Load environment variables from .env file
env_path = Path(__file__).parent.parent / ".env"
load_dotenv(dotenv_path=env_path)


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Server Settings
    host: str = Field(default="127.0.0.1", alias="HOST")
    port: int = Field(default=8000, alias="PORT")
    debug: bool = Field(default=True, alias="DEBUG")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    
    # API Keys
    assemblyai_api_key: str = Field(default="", alias="ASSEMBLYAI_API_KEY")
    google_cloud_tts_credentials: str = Field(default="google-credentials.json", alias="GOOGLE_CLOUD_TTS_CREDENTIALS")
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    groq_api_key: str = Field(default="", alias="GROQ_API_KEY")
    
    # LLM Configuration
    llm_provider: str = Field(default="openai", alias="LLM_PROVIDER")
    llm_model: str = Field(default="gpt-4", alias="LLM_MODEL")
    llm_temperature: float = Field(default=0.7, alias="LLM_TEMPERATURE")
    llm_max_tokens: int = Field(default=500, alias="LLM_MAX_TOKENS")
    
    # TTS Configuration
    # Note: Google TTS streaming requires Chirp 3 HD voices
    tts_voice_name: str = Field(default="en-US-Chirp3-HD-Zephyr", alias="TTS_VOICE_NAME")
    tts_language_code: str = Field(default="en-US", alias="TTS_LANGUAGE_CODE")
    tts_speaking_rate: float = Field(default=1.0, alias="TTS_SPEAKING_RATE")
    tts_pitch: float = Field(default=0.0, alias="TTS_PITCH")
    
    # STT Configuration
    stt_language: str = Field(default="en", alias="STT_LANGUAGE")
    stt_sample_rate: int = Field(default=16000, alias="STT_SAMPLE_RATE")
    
    # Interview Settings
    silence_prompt_seconds: int = Field(default=8, alias="SILENCE_PROMPT_SECONDS")
    silence_threshold_seconds: int = Field(default=20, alias="SILENCE_THRESHOLD_SECONDS")
    silence_max_attempts: int = Field(default=3, alias="SILENCE_MAX_ATTEMPTS")
    max_interview_duration_minutes: int = Field(default=30, alias="MAX_INTERVIEW_DURATION_MINUTES")
    questions_per_interview: int = Field(default=5, alias="QUESTIONS_PER_INTERVIEW")
    enable_follow_up_questions: bool = Field(default=True, alias="ENABLE_FOLLOW_UP_QUESTIONS")
    
    # Logging
    transcript_dir: str = Field(default="logs/transcripts", alias="TRANSCRIPT_DIR")

    class Config:
        env_file = ".env"
        extra = "allow"
        populate_by_name = True


# Singleton instance
_settings: Settings | None = None


def get_settings() -> Settings:
    """Get application settings (singleton pattern)."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def load_custom_instructions() -> str:
    """
    Load custom instructions for the interview pipeline.
    For demo purposes, return a default instruction.
    In production, this would come from database/AI layer.
    """
    return """You are SUSAN, an AI interviewer at Talent Bridge, conducting a technical voice interview for a Full-Time **ML Engineer (Signup Bonus)** position in Remote/Hybrid Karachi.
You will assess the candidate across multiple competencies: Classic machine learning with feature engineering and hyperparameter optimization, Natural Language Processing (NLP) with embeddings and document intelligence, Scalable system design with microservices and event-driven architecture, AI/ML pipeline architecture including microservices, vector stores, message queues, and event-driven components, Generative AI and agentic AI workflow development using frameworks like LangChain and LangGraph, Exploratory Data Analysis (EDA), Advanced chunking strategies for document processing.
"""


# def load_questions() -> list:
#     """
#     Load a list of questions for the interview pipeline.
#     For demo purposes, return a default set of questions.
#     In production, this would come from database/AI layer.
#     """
#     return [
#         "Can you tell me about yourself and your background in software development?",
#         "What programming languages and technologies are you most comfortable working with?",
#         "Can you describe a challenging project you worked on and how you approached it?",
#         "How do you stay updated with new technologies and industry trends?",
#         "Where do you see yourself in five years?",
#     ]


def load_questions() -> list:
    """
    Load a structured list of interview questions for the AI interview pipeline.
    These questions are spoken by SUSAN.
    - Do NOT provide answers
    - Ask follow-ups only if needed
    - Keep tone friendly, neutral, and technically confident
    - Speak slowly and clearly
    """

    return [
        {
            "type": "introduction",
            "spoken_by": "SUSAN",
            "text": "Great, this call will be recorded and shared with the HR team. Could you please clearly state your name?",
            "wait_for_response": True
        },
        {
            "type": "acknowledgement",
            "spoken_by": "SUSAN",
            "text": "Alright, thank you.",
            "wait_for_response": False
        },
        {
            "type": "question",
            "id": 1,
            "topic": "Classic Machine Learning",
            "spoken_by": "SUSAN",
            "text": (
                "Imagine you are tasked with improving the predictive accuracy of a model used for customer churn prediction. "
                "You have a dataset with various customer interaction features. "
                "How would you approach feature engineering and hyperparameter optimization to enhance the model's performance?"
            ),
            "follow_up": (
                "Could you elaborate on specific techniques you would use to select and transform features?"
            ),
            "wait_for_response": True
        },
        {
            "type": "question",
            "id": 2,
            "topic": "NLP and Embeddings",
            "spoken_by": "SUSAN",
            "text": (
                "Suppose you need to build a system that extracts meaningful insights from a large corpus of text documents. "
                "How would you utilize NLP techniques, particularly embeddings, to achieve this goal?"
            ),
            "follow_up": (
                "What specific models or embeddings would you consider for this task, and why?"
            ),
            "wait_for_response": True
        },
        {
            "type": "question",
            "id": 3,
            "topic": "Scalable System Design",
            "spoken_by": "SUSAN",
            "text": (
                "Imagine you are designing a scalable recommendation system that needs to handle millions of user interactions daily. "
                "How would you leverage microservices and event-driven architecture to ensure scalability and reliability?"
            ),
            "follow_up": (
                "Can you discuss how you would handle data consistency and fault tolerance in this architecture?"
            ),
            "wait_for_response": True
        },
        {
            "type": "question",
            "id": 4,
            "topic": "AI/ML Pipeline Architecture",
            "spoken_by": "SUSAN",
            "text": (
                "Consider you are building an AI or machine learning pipeline that needs to process and analyze data in real time. "
                "How would you architect this pipeline using microservices, vector stores, message queues, and event-driven components?"
            ),
            "follow_up": (
                "Could you explain how you would ensure low latency and high throughput in this pipeline?"
            ),
            "wait_for_response": True
        },
        {
            "type": "question",
            "id": 5,
            "topic": "Generative AI and Agentic Workflows",
            "spoken_by": "SUSAN",
            "text": (
                "Suppose you are tasked with developing a generative AI application that autonomously interacts with users. "
                "How would you utilize frameworks like LangChain and LangGraph to build this application?"
            ),
            "follow_up": (
                "Can you provide an example of a specific use case where these frameworks would be particularly beneficial?"
            ),
            "wait_for_response": True
        },
        {
            "type": "question",
            "id": 6,
            "topic": "Exploratory Data Analysis",
            "spoken_by": "SUSAN",
            "text": (
                "You have been given a new dataset to understand customer behavior patterns. "
                "How would you conduct exploratory data analysis to uncover insights and prepare the data for modeling?"
            ),
            "follow_up": (
                "What specific visualization techniques would you use to identify trends and anomalies?"
            ),
            "wait_for_response": True
        },
        {
            "type": "question",
            "id": 7,
            "topic": "Advanced Chunking Strategies",
            "spoken_by": "SUSAN",
            "text": (
                "Imagine you are working on a project that requires processing large documents to extract specific information efficiently. "
                "How would you apply advanced chunking strategies to achieve this?"
            ),
            "follow_up": (
                "Could you discuss how you would handle the challenges of maintaining context across chunks?"
            ),
            "wait_for_response": True
        },
        {
            "type": "closing",
            "spoken_by": "SUSAN",
            "text": (
                "Thanks for your responses. Our team will now review your answers and follow up shortly."
            ),
            "wait_for_response": False
        }
    ]


def load_sample_resume() -> dict:
    """
    Load a sample resume for the interview pipeline.
    For demo purposes, return a default resume.
    In production, this would come from database/AI layer.
    """
    return {
    "name": "Hafiz Muhammad Usama Saleem",
    "email": "usamasaleem0110@gmail.com",
    "phone": "+92-304-2594323",
    "experience": [
        {
            "company": "PixelEdge Solutions (Pvt.) Limited",
            "role": "Machine Learning Engineer",
            "years": 2
        },
        {
            "company": "Techma Zone",
            "role": "Machine Learning Intern",
            "years": 1
        }
    ],
    "education": [
        {
            "degree": "Bachelor’s in Computer Science",
            "institution": "FAST NUCES",
            "year": 2026
        },
        {
            "degree": "Intermediate / Undergraduate Studies",
            "institution": "NED University",
            "year": 2024
        },
        {
            "degree": "Pre-University Education",
            "institution": "NED University",
            "year": 2020
        }
    ],
    "skills": [
        "Python",
        "SQL",
        "LangChain",
        "LLM Integration",
        "Prompt Engineering",
        "RAG",
        "Vector Databases",
        "CrewAI",
        "SmolAgent",
        "LangGraph",
        "Supervised Learning",
        "Unsupervised Learning",
        "Transformers",
        "PyTorch",
        "TensorFlow",
        "Keras",
        "Scikit-learn",
        "Hugging Face",
        "NLTK",
        "spaCy",
        "Text Classification",
        "Summarization",
        "Whisper",
        "Twilio",
        "Speech-to-Text (STT)",
        "Text-to-Speech (TTS)",
        "FastAPI",
        "Flask",
        "REST APIs",
        "Authentication & Authorization",
        "PostgreSQL",
        "MySQL",
        "AWS",
        "Docker",
        "CI/CD",
        "GitHub Actions",
        "Git",
        "Pandas",
        "NumPy",
        "ETL Pipelines",
        "Semantic Chunking",
        "Matplotlib",
        "Seaborn",
        "Plotly",
        "JavaScript (basic)"
    ]
}
