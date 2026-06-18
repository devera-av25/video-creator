from __future__ import annotations

import json
from typing import Any
from urllib import error, request

from agentic_video_generator.config import AppConfig


class OpenRouterError(RuntimeError):
    """Raised when OpenRouter request or response handling fails."""


class OpenRouterClient:
    def __init__(self, config: AppConfig) -> None:
        if not config.openrouter_api_key:
            raise OpenRouterError("OPENROUTER_API_KEY must be set for queue-based reel generation.")
        if not config.openrouter_model:
            raise OpenRouterError("OPENROUTER_MODEL must be set for queue-based reel generation.")
        self.config = config

    def generate_reel_json(self, prompt: str) -> str:
        payload = {
            "model": self.config.openrouter_model,
            "messages": [{"role": "user", "content": prompt}],
            "response_format": {"type": "json_object"},
        }
        request_headers = {
            "Authorization": f"Bearer {self.config.openrouter_api_key}",
            "Content-Type": "application/json",
        }
        if self.config.openrouter_http_referer:
            request_headers["HTTP-Referer"] = self.config.openrouter_http_referer
        if self.config.openrouter_app_name:
            request_headers["X-Title"] = self.config.openrouter_app_name

        http_request = request.Request(
            self.config.openrouter_base_url,
            data=json.dumps(payload).encode("utf-8"),
            headers=request_headers,
            method="POST",
        )
        try:
            with request.urlopen(http_request, timeout=self.config.openrouter_timeout_seconds) as response:
                response_body = response.read().decode("utf-8")
        except error.HTTPError as http_error:  # pragma: no cover - network path
            body = http_error.read().decode("utf-8", errors="replace")
            raise OpenRouterError(f"OpenRouter request failed with HTTP {http_error.code}: {body}") from http_error
        except error.URLError as url_error:  # pragma: no cover - network path
            raise OpenRouterError(f"OpenRouter request failed: {url_error.reason}") from url_error

        return self._extract_content(response_body)

    def _extract_content(self, response_body: str) -> str:
        try:
            payload = json.loads(response_body)
        except json.JSONDecodeError as error:
            raise OpenRouterError(f"OpenRouter returned invalid JSON: {error}") from error

        choices = payload.get("choices")
        if not isinstance(choices, list) or not choices:
            raise OpenRouterError("OpenRouter response did not contain any choices.")

        message = choices[0].get("message")
        if not isinstance(message, dict):
            raise OpenRouterError("OpenRouter response is missing a message payload.")

        content = message.get("content")
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts: list[str] = []
            for item in content:
                if isinstance(item, dict) and item.get("type") == "text" and isinstance(item.get("text"), str):
                    parts.append(item["text"])
            if parts:
                return "\n".join(parts)
        raise OpenRouterError("OpenRouter response did not include textual message content.")
