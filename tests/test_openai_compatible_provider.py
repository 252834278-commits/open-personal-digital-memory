import json
from urllib.error import URLError

import pytest

from opdm.thinking_partner.openai_compatible import OpenAICompatibleProvider


class FakeResponse:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps({
            "choices": [{"message": {"content": "A grounded answer [SYN-MEM-001]."}}]
        }).encode()


def test_provider_requires_explicit_model_processing_consent():
    with pytest.raises(PermissionError, match="allow_model_processing"):
        OpenAICompatibleProvider(
            base_url="https://api.example.test/v1",
            model="synthetic-model",
            api_key="synthetic-key",
        )


def test_provider_rejects_insecure_non_local_endpoint():
    with pytest.raises(ValueError, match="HTTPS"):
        OpenAICompatibleProvider(
            base_url="http://api.example.test/v1",
            model="synthetic-model",
            allow_model_processing=True,
        )


def test_provider_posts_chat_completion_and_returns_text(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["body"] = json.loads(request.data.decode())
        captured["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr("opdm.thinking_partner.openai_compatible.urlopen", fake_urlopen)
    provider = OpenAICompatibleProvider(
        base_url="https://api.example.test/v1/",
        model="synthetic-model",
        api_key="synthetic-key",
        allow_model_processing=True,
    )
    answer = provider.complete([
        {"role": "system", "content": "Synthetic system"},
        {"role": "user", "content": "Synthetic question"},
    ])
    assert answer == "A grounded answer [SYN-MEM-001]."
    assert captured["url"] == "https://api.example.test/v1/chat/completions"
    assert captured["body"]["model"] == "synthetic-model"
    assert captured["body"]["messages"][1]["content"] == "Synthetic question"
    assert captured["timeout"] > 0


def test_provider_rejects_missing_remote_api_key():
    with pytest.raises(ValueError, match="API key"):
        OpenAICompatibleProvider(
            base_url="https://api.example.test/v1",
            model="synthetic-model",
            allow_model_processing=True,
        )


def test_provider_rejects_malformed_provider_response(monkeypatch):
    class BadResponse(FakeResponse):
        def read(self):
            return b'{"choices": []}'

    monkeypatch.setattr("opdm.thinking_partner.openai_compatible.urlopen", lambda request, timeout: BadResponse())
    provider = OpenAICompatibleProvider(
        base_url="http://127.0.0.1:1234/v1",
        model="synthetic-model",
        allow_model_processing=True,
    )
    with pytest.raises(ValueError, match="no message content"):
        provider.complete([{"role": "user", "content": "Synthetic"}])
