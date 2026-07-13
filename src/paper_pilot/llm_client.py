from __future__ import annotations

from typing import Any, Protocol

import httpx


class HttpClient(Protocol):
    def post(self, url: str, headers: dict[str, str], json: dict[str, Any], timeout: float) -> Any:
        ...


class LLMClient:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        http_client: HttpClient | None = None,
        timeout: float = 120.0,
        extra_body: dict[str, Any] | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.http_client = http_client or httpx.Client()
        self.timeout = timeout
        self.extra_body = extra_body or {}

    def chat(self, system_prompt: str, user_prompt: str, temperature: float = 0.2) -> str:
        if not self.api_key:
            raise ValueError("缺少 PAPER_PILOT_API_KEY")
        response = self.http_client.post(
            f"{self.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": temperature,
            }
            | self.extra_body,
            timeout=self.timeout,
        )
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            body = exc.response.text.strip()
            raise RuntimeError(f"LLM 请求失败: {exc.response.status_code} {body}") from exc
        data = response.json()
        try:
            return str(data["choices"][0]["message"]["content"])
        except (KeyError, IndexError, TypeError) as exc:
            raise ValueError("LLM 响应格式不符合 OpenAI-compatible chat completions") from exc
