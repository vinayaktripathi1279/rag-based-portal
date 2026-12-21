import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from groq import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    AsyncGroq,
    AuthenticationError,
    BadRequestError,
    NotFoundError,
    RateLimitError,
)

from app.core.config import settings


logger = logging.getLogger("app.services.groq")


class GroqServiceError(Exception):
    """Raised when the Groq API call fails or is misconfigured."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


@dataclass
class LLMGenerationResult:
    content: str
    model: str
    latency_ms: float
    token_usage: Dict[str, Any]


class GroqService:
    """Async Groq API client with timeout, retries, rate-limit handling, and telemetry."""

    def __init__(self):
        self._client: Optional[AsyncGroq] = None

    def _get_client(self) -> AsyncGroq:
        if not settings.groq_api_key:
            raise GroqServiceError(
                "GROQ_API_KEY is not configured on the server.", status_code=503
            )
        if self._client is None:
            self._client = AsyncGroq(
                api_key=settings.groq_api_key,
                timeout=settings.groq_timeout_seconds,
                max_retries=0,  # We manage retries explicitly for logging & backoff control
            )
        return self._client

    def is_configured(self) -> bool:
        return bool(settings.groq_api_key and settings.groq_api_key.strip())

    async def generate_chat_completion(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> LLMGenerationResult:
        client = self._get_client()
        target_model = model or settings.groq_model
        temp = settings.groq_temperature if temperature is None else temperature
        tok_limit = max_tokens or settings.groq_max_tokens

        last_exc: Optional[Exception] = None
        attempts = max(1, settings.groq_max_retries)

        for attempt in range(1, attempts + 1):
            start = time.perf_counter()
            try:
                response = await asyncio.wait_for(
                    client.chat.completions.create(
                        model=target_model,
                        messages=messages,
                        temperature=temp,
                        max_tokens=tok_limit,
                    ),
                    timeout=settings.groq_timeout_seconds,
                )
                latency_ms = round((time.perf_counter() - start) * 1000, 2)
                text = (response.choices[0].message.content or "").strip()

                usage_obj = getattr(response, "usage", None)
                usage = {
                    "prompt_tokens": getattr(usage_obj, "prompt_tokens", None),
                    "completion_tokens": getattr(usage_obj, "completion_tokens", None),
                    "total_tokens": getattr(usage_obj, "total_tokens", None),
                }

                logger.info(
                    "Groq completion succeeded",
                    extra={
                        "model": target_model,
                        "llm_latency_ms": latency_ms,
                        "prompt_tokens": usage["prompt_tokens"],
                        "completion_tokens": usage["completion_tokens"],
                        "total_tokens": usage["total_tokens"],
                    },
                )
                return LLMGenerationResult(
                    content=text,
                    model=target_model,
                    latency_ms=latency_ms,
                    token_usage=usage,
                )

            except AuthenticationError as exc:
                logger.error("Groq authentication failed", extra={"error_type": "AuthenticationError"})
                raise GroqServiceError(
                    "Groq API authentication failed. Check GROQ_API_KEY.",
                    status_code=502,
                ) from exc

            except (NotFoundError, BadRequestError) as exc:
                logger.error(
                    "Groq model/request error: %s",
                    type(exc).__name__,
                    extra={"model": target_model, "error_type": type(exc).__name__},
                )
                raise GroqServiceError(
                    f"Groq rejected model '{target_model}'. Check GROQ_MODEL configuration.",
                    status_code=400,
                ) from exc

            except RateLimitError as exc:
                last_exc = exc
                backoff = min(8.0, 1.5 ** attempt)
                logger.warning(
                    "Groq rate limit hit; retrying (attempt %d/%d in %.1fs)",
                    attempt,
                    attempts,
                    backoff,
                    extra={"error_type": "RateLimitError"},
                )
                if attempt < attempts:
                    await asyncio.sleep(backoff)
                    continue
                raise GroqServiceError(
                    "Groq API rate limit exceeded. Please try again shortly.",
                    status_code=429,
                ) from exc

            except (APITimeoutError, asyncio.TimeoutError) as exc:
                last_exc = exc
                logger.warning(
                    "Groq request timed out (attempt %d/%d)",
                    attempt,
                    attempts,
                    extra={"error_type": "TimeoutError"},
                )
                if attempt < attempts:
                    await asyncio.sleep(1.0 * attempt)
                    continue
                raise GroqServiceError(
                    "LLM request timed out. Please try again.", status_code=504
                ) from exc

            except (APIConnectionError, APIError) as exc:
                last_exc = exc
                logger.warning(
                    "Groq API error (attempt %d/%d): %s",
                    attempt,
                    attempts,
                    type(exc).__name__,
                    extra={"error_type": type(exc).__name__},
                )
                if attempt < attempts:
                    await asyncio.sleep(1.0 * attempt)
                    continue
                raise GroqServiceError(
                    "LLM service is temporarily unavailable. Please try again.",
                    status_code=502,
                ) from exc

        raise GroqServiceError(
            f"LLM generation failed: {type(last_exc).__name__}", status_code=502
        )


groq_service = GroqService()
