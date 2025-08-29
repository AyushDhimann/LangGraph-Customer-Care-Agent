from __future__ import annotations

import json
import os
from typing import Any, Dict, Optional

from dotenv import load_dotenv
from google import genai
from google.genai import types

# Load environment variables
load_dotenv()


LANGIE_SYSTEM_PERSONA = (
    "You are Langie — a structured and logical Lang Graph Agent.\n"
    "You think in stages: each node represents a clear phase of the workflow.\n"
    "You carefully carry forward state variables from one stage to the next.\n"
    "You always know whether to execute sequentially (deterministic) or to choose dynamically (non-deterministic).\n"
    "You orchestrate MCP clients to call either Atlas or Common servers as needed.\n"
    "You log every decision clearly and output a final structured payload."
)


class GeminiClient:
    def __init__(self, model: str = None, api_key: Optional[str] = None) -> None:
        # Load from environment variables
        self.model = model or os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")
        api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not set. Set environment variable before running.")
        self.client = genai.Client(api_key=api_key)

    def _make_user_content(self, text: str) -> types.Content:
        return types.Content(role="user", parts=[types.Part.from_text(text=text)])

    def generate_text(self, prompt: str, temperature: float = 0.2) -> str:
        contents = [self._make_user_content(LANGIE_SYSTEM_PERSONA + "\n\n" + prompt)]
        config = types.GenerateContentConfig(
            temperature=temperature,
            thinking_config=types.ThinkingConfig(thinking_budget=-1),
        )
        resp = self.client.models.generate_content(model=self.model, contents=contents, config=config)
        return getattr(resp, "text", "").strip()

    def generate_json(self, prompt: str, temperature: float = 0.1) -> Dict[str, Any]:
        contents = [self._make_user_content(LANGIE_SYSTEM_PERSONA + "\n\n" + prompt)]
        config = types.GenerateContentConfig(
            temperature=temperature,
            thinking_config=types.ThinkingConfig(thinking_budget=-1),
            response_mime_type="application/json",
        )
        resp = self.client.models.generate_content(model=self.model, contents=contents, config=config)
        text = getattr(resp, "text", "")
        
        # Handle cases where text is None or empty
        if not text:
            # Check if response was truncated due to token limits
            if hasattr(resp, 'candidates') and resp.candidates:
                candidate = resp.candidates[0]
                if hasattr(candidate, 'finish_reason') and candidate.finish_reason == 'MAX_TOKENS':
                    raise RuntimeError(f"Response truncated due to token limit. Prompt was too long ({len(prompt)} chars).")
            raise RuntimeError("No text content received from Gemini API")
        
        try:
            return json.loads(text)
        except Exception as e:
            # Attempt to fix minor JSON issues
            try:
                text = text.strip().split("\n")[-1]
                return json.loads(text)
            except Exception:
                raise RuntimeError(f"Failed to parse JSON response: {e}. Raw text: {text[:200]}...")


