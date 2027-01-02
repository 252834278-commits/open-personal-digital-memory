"""Explicitly opt-in OpenAI-compatible chat-completions provider."""
from __future__ import annotations

import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen


class OpenAICompatibleProvider:
    """Minimal stdlib HTTP adapter; no request is made during construction."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        api_key: str | None = None,
        allow_model_processing: bool = False,
        timeout: float = 60.0,
    ) -> None:
        if not allow_model_processing:
            raise PermissionError(
                "Explicit consent required: set allow_model_processing=True before sending personal context to a model"
            )
        if not model or not model.strip():
            raise ValueError("A model name is required")
        parsed = urlparse(base_url)
        local_host = parsed.hostname in {"localhost", "127.0.0.1", "::1"}
        if parsed.scheme != "https" and not (parsed.scheme == "http" and local_host):
            raise ValueError("Model endpoint must use HTTPS (HTTP is allowed only for localhost)")
        if not parsed.netloc:
            raise ValueError("Invalid model endpoint URL")
        if timeout <= 0 or timeout > 300:
            raise ValueError("timeout must be greater than 0 and at most 300 seconds")
        key = api_key or os.environ.get("ATHENA_LLM_API_KEY")
        if not local_host and not key:
            raise ValueError("API key is required for a remote model endpoint")
        self.endpoint = base_url.rstrip("/") + "/chat/completions"
        self.model = model.strip()
        self.api_key = key
        self.timeout = timeout

    def complete(self, messages: list[dict[str, str]]) -> str:
        payload = json.dumps(
            {"model": self.model, "messages": messages, "temperature": 0.2},
            ensure_ascii=False,
        ).encode("utf-8")
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key
        request = Request(self.endpoint, data=payload, headers=headers, method="POST")
        try:
            with urlopen(request, timeout=self.timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            raise RuntimeError(f"Model provider returned HTTP {exc.code}") from exc
        except URLError as exc:
            raise RuntimeError(f"Unable to reach model provider: {exc.reason}") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("Model provider returned invalid JSON") from exc

        try:
            answer = result["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ValueError("Model provider response has no message content") from exc
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("Model provider returned empty message content")
        return answer.strip()
