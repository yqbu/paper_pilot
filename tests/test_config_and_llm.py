import json
from pathlib import Path

import httpx
import pytest

from paper_pilot.config import load_config
from paper_pilot.llm_client import LLMClient


class FakeResponse:
    def __init__(self, payload: dict) -> None:
        self.payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self.payload


class FakeErrorResponse:
    text = '{"error":{"message":"thinking must be object"}}'

    def raise_for_status(self) -> None:
        request = httpx.Request("POST", "https://example.test/v1/chat/completions")
        response = httpx.Response(400, request=request, text=self.text)
        raise httpx.HTTPStatusError("400 Bad Request", request=request, response=response)


class FakeHttpClient:
    def __init__(self) -> None:
        self.last_url = ""
        self.last_headers: dict[str, str] = {}
        self.last_json: dict = {}

    def post(self, url: str, headers: dict[str, str], json: dict, timeout: float) -> FakeResponse:
        self.last_url = url
        self.last_headers = headers
        self.last_json = json
        return FakeResponse({"choices": [{"message": {"content": "推荐结果"}}]})


class FakeErrorHttpClient(FakeHttpClient):
    def post(self, url: str, headers: dict[str, str], json: dict, timeout: float) -> FakeErrorResponse:
        self.last_url = url
        self.last_headers = headers
        self.last_json = json
        return FakeErrorResponse()


def test_load_config_merges_yaml_and_environment(tmp_path: Path, monkeypatch) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        """
llm:
  base_url: "https://example.test/v1"
  model: "test-model"
email:
  username: "reader@example.com"
storage:
  data_dir: "custom-data"
  memory_dir: "custom-memory"
""",
        encoding="utf-8",
    )
    monkeypatch.setenv("PAPER_PILOT_API_KEY", "secret")
    monkeypatch.setenv("PAPER_PILOT_EMAIL_PASSWORD", "email-secret")

    config = load_config(config_path)

    assert config.llm.base_url == "https://example.test/v1"
    assert config.llm.api_key == "secret"
    assert config.email.password == "email-secret"
    assert config.storage.data_dir == Path("custom-data")


def test_load_config_reads_llm_extra_options(tmp_path: Path, monkeypatch) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        """
llm:
  base_url: "https://api.deepseek.com"
  model: "deepseek-v4-pro"
  reasoning_effort: "high"
  thinking: true
""",
        encoding="utf-8",
    )
    monkeypatch.setenv("PAPER_PILOT_API_KEY", "secret")

    config = load_config(config_path)

    assert config.llm.base_url == "https://api.deepseek.com"
    assert config.llm.model == "deepseek-v4-pro"
    assert config.llm.extra_body == {"reasoning_effort": "high", "thinking": {"type": "enabled"}}


def test_load_config_reads_stage_llm_overrides_with_fallback(tmp_path: Path, monkeypatch) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        """
llm:
  base_url: "https://example.test/v1"
  model: "default-model"
  reasoning_effort: "high"
  thinking: false
llm_tasks:
  recommend:
    model: "fast-model"
    reasoning_effort: "low"
  summarize:
    model: "pro-model"
    thinking: true
""",
        encoding="utf-8",
    )
    monkeypatch.setenv("PAPER_PILOT_API_KEY", "secret")

    config = load_config(config_path)

    assert config.llm_for_task("recommend").base_url == "https://example.test/v1"
    assert config.llm_for_task("recommend").model == "fast-model"
    assert config.llm_for_task("recommend").extra_body == {
        "reasoning_effort": "low",
        "thinking": {"type": "disabled"},
    }
    assert config.llm_for_task("summarize").model == "pro-model"
    assert config.llm_for_task("summarize").extra_body == {
        "reasoning_effort": "high",
        "thinking": {"type": "enabled"},
    }
    assert config.llm_for_task("ask").model == "default-model"
    assert config.llm_for_task("feedback").model == "default-model"


def test_llm_client_sends_openai_compatible_request() -> None:
    fake = FakeHttpClient()
    client = LLMClient(
        base_url="https://example.test/v1",
        api_key="secret",
        model="paper-model",
        http_client=fake,
        extra_body={"reasoning_effort": "high"},
    )

    content = client.chat("system prompt", "user prompt")

    assert content == "推荐结果"
    assert fake.last_url == "https://example.test/v1/chat/completions"
    assert fake.last_headers["Authorization"] == "Bearer secret"
    assert fake.last_json["model"] == "paper-model"
    assert fake.last_json["reasoning_effort"] == "high"
    assert fake.last_json["messages"][0]["role"] == "system"
    assert json.dumps(fake.last_json, ensure_ascii=False)


def test_llm_client_includes_response_body_on_http_error() -> None:
    fake = FakeErrorHttpClient()
    client = LLMClient(base_url="https://example.test/v1", api_key="secret", model="paper-model", http_client=fake)

    with pytest.raises(RuntimeError, match="thinking must be object"):
        client.chat("system prompt", "user prompt")


def test_config_example_exists_without_secrets() -> None:
    example_path = Path("config.example.yaml")

    assert example_path.exists()
    content = example_path.read_text(encoding="utf-8")
    lowered = content.lower()

    assert "llm:" in content
    assert "llm_tasks:" in content
    assert "recommend:" in content
    assert "summarize:" in content
    assert "ask:" in content
    assert "feedback:" in content
    assert "api_key" not in lowered
    assert "password" not in lowered
    assert "secret" not in lowered
    assert "sk-" not in lowered
