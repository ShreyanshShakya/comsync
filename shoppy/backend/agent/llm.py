"""NVIDIA NIM client for intent extraction."""

import json
import logging

import httpx
from pydantic import ValidationError

from backend.agent.schemas import ExtractedIntent
from backend.config import settings

logger = logging.getLogger(__name__)


class LLMExtractor:
    """NVIDIA NIM API client for structured intent extraction."""

    def __init__(self):
        self.api_key = settings.nvidia_api_key
        self.model = settings.nvidia_model
        self.timeout = settings.nvidia_timeout
        self.base_url = settings.nvidia_base_url.rstrip("/")

    def is_configured(self) -> bool:
        """Check whether NVIDIA NIM credentials and model are configured."""
        return bool(self.api_key and self.model and self.base_url)

    async def extract(self, text: str) -> ExtractedIntent | None:
        """
        Extract intent using NVIDIA NIM.

        Returns None on any transport, provider, parsing, or validation failure
        so the caller can safely fall back to the deterministic rule extractor.
        """
        if not self.is_configured():
            logger.debug("NVIDIA NIM not configured (missing API key or model)")
            return None

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                        "Accept": "application/json",
                    },
                    json={
                        "model": self.model,
                        "messages": [
                            {"role": "system", "content": self._get_system_prompt()},
                            {"role": "user", "content": text},
                        ],
                        "temperature": 0.1,
                        "max_tokens": 500,
                        "reasoning_effort": "none",
                        "stream": False,
                    },
                )

                if resp.status_code == 429:
                    logger.warning("NVIDIA NIM rate limit (429)")
                    return None

                resp.raise_for_status()
                try:
                    data = resp.json()
                except (json.JSONDecodeError, ValueError) as exc:
                    logger.warning(
                        "Invalid JSON response envelope from NVIDIA NIM: %s", exc
                    )
                    return None

                if not isinstance(data, dict):
                    logger.warning("Unexpected NVIDIA NIM response format")
                    return None

                choices = data.get("choices")
                if (
                    not isinstance(choices, list)
                    or not choices
                    or not isinstance(choices[0], dict)
                ):
                    logger.warning("NVIDIA NIM response did not contain a valid choice")
                    return None

                message = choices[0].get("message")
                if not isinstance(message, dict):
                    logger.warning(
                        "NVIDIA NIM response did not contain a valid message"
                    )
                    return None

                content = message.get("content")
                if not isinstance(content, str) or not content.strip():
                    logger.warning("NVIDIA NIM returned empty assistant content")
                    return None

                parsed = self._parse_json_content(content)
                if parsed is None:
                    logger.warning(
                        "NVIDIA NIM returned content that was not valid JSON"
                    )
                    return None

                try:
                    intent = ExtractedIntent.model_validate(parsed)
                except ValidationError as exc:
                    logger.warning("Invalid intent schema from NVIDIA NIM: %s", exc)
                    return None

                intent.extraction_method = "llm"
                return intent

        except httpx.TimeoutException:
            logger.warning("NVIDIA NIM request timed out")
            return None
        except httpx.HTTPStatusError as exc:
            logger.warning("NVIDIA NIM HTTP error: %s", exc.response.status_code)
            return None
        except httpx.RequestError as exc:
            logger.warning("NVIDIA NIM network error: %s", exc)
            return None

    @staticmethod
    def _parse_json_content(content: str) -> dict | None:
        """Parse a JSON object, tolerating a surrounding Markdown code fence."""
        candidate = content.strip()
        if candidate.startswith("```"):
            lines = candidate.splitlines()
            if len(lines) >= 3 and lines[-1].strip() == "```":
                candidate = "\n".join(lines[1:-1]).strip()

        try:
            parsed = json.loads(candidate)
        except json.JSONDecodeError:
            # Some reasoning-enabled model gateways may prepend text. Only
            # accept a single complete JSON object; never infer missing fields.
            start = candidate.find("{")
            end = candidate.rfind("}")
            if start < 0 or end <= start:
                return None
            try:
                parsed = json.loads(candidate[start : end + 1])
            except json.JSONDecodeError:
                return None

        return parsed if isinstance(parsed, dict) else None

    def _get_system_prompt(self) -> str:
        """Get the system prompt for structured extraction."""
        from backend.agent.prompts import SYSTEM_PROMPT

        return SYSTEM_PROMPT
