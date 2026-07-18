"""
Transcript Logger - Saves interview conversations and metadata to JSON
This is a utility module for logging interview transcripts.
"""
from loguru import logger
from pathlib import Path
import json
from datetime import datetime
from typing import Dict, List, Optional


class TranscriptLogger:
    """
    Logs interview conversations to structured JSON files.
    Includes metadata, timing, and full transcript.
    """
    
    def __init__(self, session_id: str, output_dir: str = "logs/transcripts"):
        self.session_id = session_id
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize transcript structure
        self.transcript = {
            "session_id": session_id,
            "start_time": datetime.now().isoformat(),
            "end_time": None,
            "metadata": {
                "candidate_name": None,
                "position": "Software Engineer",
                "interviewer": "AI Recruiter",
                "total_duration_seconds": 0,
                "questions_count": 0,
                "exchanges_count": 0
            },
            "conversation": [],
            "questions_asked": [],
            "technical_notes": [],
            "summary": None
        }
        
        self.start_time = datetime.now()
        
        logger.info(f"TranscriptLogger initialized for session: {session_id}")
    
    def add_message(self, speaker: str, text: str):
        """Add a message to the transcript."""
        if not text.strip():
            return
        
        entry = {
            "timestamp": datetime.now().isoformat(),
            "speaker": speaker,
            "text": text.strip(),
            "elapsed_seconds": (datetime.now() - self.start_time).total_seconds()
        }
        
        self.transcript["conversation"].append(entry)
        self.transcript["metadata"]["exchanges_count"] += 1
        
        logger.debug(f"Logged {speaker}: {text[:50]}...")
    
    def add_question(self, question: str, category: str = "general"):
        """Log a question that was asked."""
        question_entry = {
            "timestamp": datetime.now().isoformat(),
            "question_text": question,
            "category": category
        }
        
        self.transcript["questions_asked"].append(question_entry)
        self.transcript["metadata"]["questions_count"] += 1
    
    def add_technical_note(self, note: str, category: str = "general"):
        """Add technical observation or note."""
        note_entry = {
            "timestamp": datetime.now().isoformat(),
            "category": category,
            "note": note
        }
        
        self.transcript["technical_notes"].append(note_entry)
    
    def set_candidate_name(self, name: str):
        """Set the candidate name in metadata."""
        self.transcript["metadata"]["candidate_name"] = name
    
    def set_position(self, position: str):
        """Set the position in metadata."""
        self.transcript["metadata"]["position"] = position
    
    def finalize(self, summary: Optional[str] = None):
        """Finalize transcript and write to file."""
        # Update metadata
        end_time = datetime.now()
        self.transcript["end_time"] = end_time.isoformat()
        self.transcript["metadata"]["total_duration_seconds"] = (
            end_time - self.start_time
        ).total_seconds()
        
        if summary:
            self.transcript["summary"] = summary
        
        # Write to file
        self._write_to_file()
        
        logger.info(
            f"Transcript finalized: {self.transcript['metadata']['exchanges_count']} exchanges, "
            f"{self.transcript['metadata']['total_duration_seconds']:.1f}s duration"
        )
    
    def _write_to_file(self):
        """Write transcript to JSON file."""
        try:
            filename = f"interview_{self.session_id}.json"
            filepath = self.output_dir / filename
            
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(self.transcript, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Transcript saved to {filepath}")
        
        except Exception as e:
            logger.error(f"Failed to write transcript: {e}")
    
    def get_transcript(self) -> Dict:
        """Get current transcript data."""
        return self.transcript.copy()
    
    def get_summary_stats(self) -> Dict:
        """Get summary statistics."""
        return {
            "session_id": self.session_id,
            "duration_minutes": self.transcript["metadata"]["total_duration_seconds"] / 60,
            "exchanges_count": self.transcript["metadata"]["exchanges_count"],
            "questions_asked": self.transcript["metadata"]["questions_count"],
            "has_summary": self.transcript["summary"] is not None
        }


def create_transcript_logger(
    session_id: str,
    output_dir: str = "logs/transcripts"
) -> TranscriptLogger:
    """
    Factory function to create transcript logger.
    
    Args:
        session_id: Unique session identifier
        output_dir: Directory to save transcripts
    
    Returns:
        TranscriptLogger instance
    """
    return TranscriptLogger(
        session_id=session_id,
        output_dir=output_dir
    )


def load_transcript(session_id: str, transcripts_dir: str = "logs/transcripts") -> Optional[Dict]:
    """
    Load a transcript from file.
    
    Args:
        session_id: Session identifier
        transcripts_dir: Directory containing transcripts
    
    Returns:
        Transcript dictionary or None if not found
    """
    try:
        filepath = Path(transcripts_dir) / f"interview_{session_id}.json"
        
        if not filepath.exists():
            logger.warning(f"Transcript not found: {filepath}")
            return None
        
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    except Exception as e:
        logger.error(f"Failed to load transcript: {e}")
        return None


def list_transcripts(transcripts_dir: str = "logs/transcripts") -> List[Dict]:
    """
    List all available transcripts.
    
    Args:
        transcripts_dir: Directory containing transcripts
    
    Returns:
        List of transcript metadata dictionaries
    """
    try:
        transcripts_path = Path(transcripts_dir)
        if not transcripts_path.exists():
            return []
        
        transcripts = []
        for file in transcripts_path.glob("interview_*.json"):
            try:
                with open(file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    transcripts.append({
                        "filename": file.name,
                        "session_id": data.get("session_id"),
                        "start_time": data.get("start_time"),
                        "duration_seconds": data.get("metadata", {}).get("total_duration_seconds", 0),
                        "exchanges_count": data.get("metadata", {}).get("exchanges_count", 0),
                    })
            except Exception as e:
                logger.warning(f"Error reading transcript {file}: {e}")
        
        return transcripts
    
    except Exception as e:
        logger.error(f"Failed to list transcripts: {e}")
        return []