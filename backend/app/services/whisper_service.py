"""Whisper Large v3 via DeepInfra — voice-annotation transcription for DrawMark.

Adapted from the audit-pipeline recipe (project_13_claimiq_ai). Lowercase
settings to match this project's convention.
"""
from __future__ import annotations

import os
from typing import Any, Dict, Optional

import openai

from app.config import settings


class WhisperService:
    def __init__(self) -> None:
        env_mock = os.environ.get("MOCK_WHISPER", "").lower() in {"1", "true", "yes"}
        self.mock_mode = env_mock or bool(settings.mock_whisper)

        if self.mock_mode:
            self.client: Optional[openai.AsyncOpenAI] = None
            self.model = "mock-whisper"
            self.provider = "mock"
        elif settings.deepinfra_api_key:
            self.client = openai.AsyncOpenAI(
                api_key=settings.deepinfra_api_key,
                base_url=settings.deepinfra_base_url,
            )
            self.model = settings.whisper_model or "openai/whisper-large-v3"
            self.provider = "deepinfra"
        elif settings.openai_api_key:
            self.client = openai.AsyncOpenAI(api_key=settings.openai_api_key)
            self.model = settings.whisper_model or "whisper-1"
            self.provider = "openai"
        else:
            self.client = None
            self.model = "mock-whisper"
            self.provider = "mock"
            self.mock_mode = True

    async def transcribe_audio(self, audio_file_path: str) -> Dict[str, Any]:
        if self.mock_mode or self.client is None:
            return _mock_transcript(audio_file_path)
        try:
            with open(audio_file_path, "rb") as f:
                resp = await self.client.audio.transcriptions.create(
                    model=self.model,
                    file=f,
                    language="en",
                    temperature=0.0,
                )
        except FileNotFoundError:
            return {"error": f"Audio file not found: {audio_file_path}"}
        except Exception as e:
            return {"error": f"Transcription failed ({self.provider}): {e}"}
        return {
            "transcript": getattr(resp, "text", "") or "",
            "language": "en",
            "status": "completed",
            "provider": self.provider,
            "model": self.model,
        }


def _mock_transcript(audio_file_path: str) -> Dict[str, Any]:
    """Deterministic AEC-flavoured mock used in dev/CI without credentials."""
    name = os.path.basename(audio_file_path) or "annotation.wav"
    transcript = (
        "Egress corridor on Level 3 is 36 inches wide. "
        "ADA section 403.5.1 requires 44 inches minimum. "
        "Flagging for revision."
    )
    return {
        "transcript": transcript,
        "language": "en",
        "status": "completed",
        "provider": "mock",
        "model": "mock-whisper",
        "source_file": name,
    }
