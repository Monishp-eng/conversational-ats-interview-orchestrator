"""
Production-grade async HTTP client for the remote Linux GPU model server.
Supports OpenAI-compatible /v1/chat/completions API format.
Features: connection pooling, exponential backoff retries, timeout, health check.
"""
from __future__ import annotations

import asyncio
import json
import structlog
from typing import Any, Optional

import httpx

from resume_ingestion.config.settings import ModelServerSettings

logger = structlog.get_logger()


class ModelServerError(Exception):
    """Raised when the remote model server returns an error."""
    def __init__(self, message: str, status_code: Optional[int] = None):
        super().__init__(message)
        self.status_code = status_code


class ModelServerTimeoutError(ModelServerError):
    """Raised when the model server does not respond within the timeout."""


class ModelClient:
    """
    Async client for communicating with the remote Linux GPU model server.
    Thread-safe; intended to be used as a singleton via app lifespan.
    """

    def __init__(self, settings: ModelServerSettings) -> None:
        self.settings = settings
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            headers = {"Content-Type": "application/json"}
            if self.settings.api_key:
                headers["Authorization"] = f"Bearer {self.settings.api_key}"

            self._client = httpx.AsyncClient(
                base_url=self.settings.url,
                headers=headers,
                timeout=httpx.Timeout(
                    connect=10.0,
                    read=self.settings.timeout_seconds,
                    write=30.0,
                    pool=5.0,
                ),
                limits=httpx.Limits(
                    max_connections=20,
                    max_keepalive_connections=10,
                    keepalive_expiry=30,
                ),
            )
        return self._client

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            logger.info("llm_client_closed")

    async def health_check(self) -> bool:
        """Returns True if the model server is reachable."""
        try:
            client = await self._get_client()
            response = await client.get(self.settings.health_path)
            return response.status_code < 400
        except Exception as exc:
            logger.warning("model_server_health_check_failed", error=str(exc))
            return False

    async def chat_completion(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        max_tokens: int = 2048,
        request_id: str = None,
    ) -> str:
        """
        Call the /v1/chat/completions endpoint on the remote model server.
        Returns the raw text content of the first choice.
        Raises ModelServerError or ModelServerTimeoutError on failure.
        """
        payload: dict[str, Any] = {
            "model": self.settings.model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }

        last_exc: Optional[Exception] = None
        for attempt in range(1, self.settings.max_retries + 1):
            try:
                client = await self._get_client()
                logger.info(
                    "llm_request_attempt",
                    attempt=attempt,
                    model=self.settings.model_name,
                    path=self.settings.inference_path,
                )
                headers = {}
                if request_id:
                    headers["X-Request-ID"] = request_id
                response = await client.post(
                    self.settings.inference_path,
                    json=payload,
                    headers=headers,
                )

                if response.status_code != 200:
                    raise ModelServerError(
                        f"Model server returned HTTP {response.status_code}: {response.text[:200]}",
                        status_code=response.status_code,
                    )

                data = response.json()
                content = data["choices"][0]["message"]["content"]
                logger.info("llm_request_success", attempt=attempt, tokens=data.get("usage"))
                return content

            except httpx.TimeoutException as exc:
                last_exc = ModelServerTimeoutError(
                    f"Model server timed out after {self.settings.timeout_seconds}s (attempt {attempt})"
                )
                logger.warning("llm_request_timeout", attempt=attempt, error=str(exc))

            except ModelServerError:
                raise

            except Exception as exc:
                last_exc = exc
                logger.warning("llm_request_failed", attempt=attempt, error=str(exc))

            # Exponential backoff before retry
            if attempt < self.settings.max_retries:
                wait = self.settings.retry_backoff_seconds * (2 ** (attempt - 1))
                logger.info("llm_retry_backoff", wait_seconds=wait, next_attempt=attempt + 1)
                await asyncio.sleep(wait)

        raise last_exc or ModelServerError("Model server request failed after all retries")
