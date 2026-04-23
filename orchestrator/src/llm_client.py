from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass

import httpx


class ModelProviderError(Exception):
    pass


class ModelProviderConnectionError(ModelProviderError):
    pass


class ModelProviderResponseError(ModelProviderError):
    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


class ModelProviderPayloadError(ModelProviderError):
    pass


@dataclass
class LLMResponse:
    content: str
    reasoning: str
    model_used: str


class LLMClient:
    def __init__(
        self,
        http_client: httpx.AsyncClient,
        model_api_base: str,
        model_name: str,
        fallback_models: list[str] | None = None,
        max_retries: int = 2,
        retry_base_ms: int = 300,
    ) -> None:
        self.http = http_client
        self.model_api_base = model_api_base.rstrip("/")
        self.model_name = model_name
        self.fallback_models = [item.strip() for item in (fallback_models or []) if item.strip()]
        self.max_retries = max(0, max_retries)
        self.retry_base_ms = max(50, retry_base_ms)

    @property
    def chat_url(self) -> str:
        return f"{self.model_api_base}/chat/completions"

    async def chat(self, messages: list[dict[str, str]]) -> LLMResponse:
        candidates = [self.model_name, *self.fallback_models]
        last_error: Exception | None = None

        for candidate in candidates:
            try:
                return await self._chat_with_model(candidate, messages)
            except Exception as exc:
                last_error = exc
                if isinstance(exc, ModelProviderResponseError):
                    if exc.status_code is None or exc.status_code < 500:
                        raise

        if last_error:
            raise last_error

        raise ModelProviderError("No candidate models available")

    async def _chat_with_model(self, model: str, messages: list[dict[str, str]]) -> LLMResponse:
        payload = {
            "model": model,
            "messages": messages,
            "temperature": 0.2,
            "max_tokens": 4096,
            "stream": False,
        }

        attempts = self.max_retries + 1
        last_error: Exception | None = None

        for attempt in range(1, attempts + 1):
            try:
                response = await self.http.post(self.chat_url, json=payload)
            except Exception as exc:
                last_error = ModelProviderConnectionError(f"Unable to reach Model Provider: {exc}")
                if attempt < attempts:
                    await asyncio.sleep((self.retry_base_ms / 1000.0) * (2 ** (attempt - 1)))
                    continue
                raise last_error

            if response.status_code >= 400:
                detail = self._build_error_detail(response)
                last_error = ModelProviderResponseError(detail, status_code=response.status_code)
                should_retry = response.status_code >= 500 and attempt < attempts
                if should_retry:
                    await asyncio.sleep((self.retry_base_ms / 1000.0) * (2 ** (attempt - 1)))
                    continue
                raise last_error

            try:
                data = response.json()
            except Exception as exc:
                raise ModelProviderResponseError(
                    f"Model provider returned non-JSON payload: {self._response_excerpt(response)}"
                ) from exc

            choices = data.get("choices") if isinstance(data, dict) else None
            if not isinstance(choices, list) or not choices:
                raise ModelProviderPayloadError("Model returned no choices")

            message = choices[0].get("message") if isinstance(choices[0], dict) else None
            content = message.get("content") if isinstance(message, dict) else None
            reasoning = message.get("reasoning") if isinstance(message, dict) else None
            return LLMResponse(
                content=content if isinstance(content, str) else str(content or ""),
                reasoning=reasoning if isinstance(reasoning, str) else str(reasoning or ""),
                model_used=model,
            )

        if last_error:
            raise last_error
        raise ModelProviderError("Unknown model provider error")

    def _build_error_detail(self, response: httpx.Response) -> str:
        detail = f"Model request failed ({response.status_code})"
        try:
            error_data = response.json()
        except Exception:
            return f"{detail}: {self._response_excerpt(response)}"

        if isinstance(error_data, dict):
            err_field = error_data.get("error")
            if isinstance(err_field, str):
                return f"Ollama Error: {err_field}"
            if isinstance(err_field, dict) and "message" in err_field:
                return f"Model Provider Error: {err_field['message']}"
            if "detail" in error_data:
                return f"Model error: {error_data['detail']}"
            if err_field:
                return f"Model error: {json.dumps(err_field)}"
        return detail

    @staticmethod
    def _response_excerpt(response: httpx.Response) -> str:
        return response.text[:300] if getattr(response, "text", "") else ""
