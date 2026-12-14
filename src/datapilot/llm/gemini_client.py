"""Thin wrapper around the Gemini API with rate limiting and retry."""
from __future__ import annotations

import time
import warnings

warnings.filterwarnings("ignore", category=FutureWarning)

import google.generativeai as genai

from datapilot.config.settings import GEMINI_API_KEY, GEMINI_MODEL, GEMINI_RPM
from datapilot.utils.rate_limiter import get_limiter


class GeminiClient:
    def __init__(self, model: str = GEMINI_MODEL, api_key: str = GEMINI_API_KEY, rpm: int = GEMINI_RPM):
        if not api_key:
            raise ValueError("GEMINI_API_KEY is not set. Copy .env.example to .env and add your key.")
        genai.configure(api_key=api_key)
        self.model_name = model
        self.model = genai.GenerativeModel(model)
        self.limiter = get_limiter(rpm)

    def generate(self, prompt: str, temperature: float = 0.2, max_tokens: int = 1024) -> str:
        """Generate text with retry/backoff on rate-limit errors."""
        self.limiter.acquire()
        last_err = None
        for attempt in range(4):
            try:
                resp = self.model.generate_content(
                    prompt,
                    generation_config={
                        "temperature": temperature,
                        "max_output_tokens": max_tokens,
                    },
                )
                text = getattr(resp, "text", None)
                if text:
                    return text.strip()
                # fallback
                return str(resp).strip()
            except Exception as e:  # noqa: BLE001
                last_err = e
                msg = str(e).lower()
                if "429" in msg or "quota" in msg or "rate" in msg:
                    time.sleep((2 ** attempt) * 2 + 1)
                    self.limiter.acquire()
                    continue
                raise
        raise RuntimeError(f"Gemini call failed after retries: {last_err}")

    def generate_json(self, prompt: str, **kw) -> str:
        """Generate and return raw text expected to be JSON."""
        return self.generate(prompt, temperature=0.0, **kw)