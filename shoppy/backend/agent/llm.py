"""OpenRouter LLM client for intent extraction."""

import logging
import httpx
from typing import Optional

from backend.config import settings
from backend.agent.schemas import ExtractedIntent

logger = logging.getLogger(__name__)


class LLMExtractor:
    """OpenRouter API client for structured intent extraction."""
    
    def __init__(self):
        self.api_key = settings.openrouter_api_key
        self.model = settings.openrouter_model
        self.timeout = settings.openrouter_timeout
        self.base_url = "https://openrouter.ai/api/v1"
    
    def is_configured(self) -> bool:
        """Check if LLM is configured."""
        return bool(self.api_key and self.model)
    
    async def extract(self, text: str) -> Optional[ExtractedIntent]:
        """
        Extract intent using LLM.
        
        Returns None on any failure (triggers rule fallback).
        """
        if not self.is_configured():
            logger.debug("LLM not configured (missing API key or model)")
            return None
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": self.model,
                        "messages": [
                            {"role": "system", "content": self._get_system_prompt()},
                            {"role": "user", "content": text}
                        ],
                        "response_format": {"type": "json_object"},
                        "temperature": 0.1,
                        "max_tokens": 500,
                    }
                )
                
                # Handle HTTP errors
                if resp.status_code == 429:
                    logger.warning("OpenRouter rate limit (429)")
                    return None
                
                resp.raise_for_status()
                data = resp.json()
                
                # Parse response
                content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
                if not content:
                    logger.warning("Empty response from LLM")
                    return None
                
                # Parse JSON
                import json
                try:
                    parsed = json.loads(content)
                except json.JSONDecodeError as e:
                    logger.warning(f"Invalid JSON from LLM: {e}")
                    return None
                
                # Validate with Pydantic
                try:
                    intent = ExtractedIntent.model_validate(parsed)
                    intent.extraction_method = "llm"
                    return intent
                except Exception as e:
                    logger.warning(f"Invalid intent schema from LLM: {e}")
                    return None
                    
        except httpx.TimeoutException:
            logger.warning("OpenRouter request timeout")
            return None
        except httpx.HTTPStatusError as e:
            logger.warning(f"OpenRouter HTTP error: {e.response.status_code}")
            return None
        except httpx.RequestError as e:
            logger.warning(f"OpenRouter network error: {e}")
            return None
        except Exception as e:
            logger.warning(f"Unexpected LLM error: {type(e).__name__}")
            return None
    
    def _get_system_prompt(self) -> str:
        """Get the system prompt for structured extraction."""
        from backend.agent.prompts import SYSTEM_PROMPT
        return SYSTEM_PROMPT