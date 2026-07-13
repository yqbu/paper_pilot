from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv


@dataclass(frozen=True)
class LLMConfig:
    base_url: str
    model: str
    api_key: str
    extra_body: dict[str, Any]


@dataclass(frozen=True)
class EmailConfig:
    imap_host: str
    imap_port: int
    username: str
    password: str
    mailbox: str
    arxiv_sender_hint: str


@dataclass(frozen=True)
class StorageConfig:
    data_dir: Path
    memory_dir: Path


@dataclass(frozen=True)
class FeatureConfig:
    web_search: bool


@dataclass(frozen=True)
class AutomationConfig:
    default_date: str | None
    date_strategy: str
    daily_steps: str


@dataclass(frozen=True)
class AppConfig:
    llm: LLMConfig
    email: EmailConfig
    storage: StorageConfig
    features: FeatureConfig
    llm_tasks: dict[str, LLMConfig] = field(default_factory=dict)
    automation: AutomationConfig = field(
        default_factory=lambda: AutomationConfig(
            default_date=None,
            date_strategy="required",
            daily_steps="recommend,status,index,report",
        )
    )

    def llm_for_task(self, task: str) -> LLMConfig:
        return self.llm_tasks.get(task.strip().lower(), self.llm)


def load_config(path: str | Path = "config.yaml") -> AppConfig:
    load_dotenv()
    raw = _read_yaml(Path(path))
    llm = raw.get("llm", {})
    email = raw.get("email", {})
    storage = raw.get("storage", {})
    features = raw.get("features", {})
    automation = raw.get("automation", {})
    default_date = _optional_string(automation.get("default_date"))
    api_key = os.getenv("PAPER_PILOT_API_KEY", "")
    llm_config = _build_llm_config(llm, api_key)

    return AppConfig(
        llm=llm_config,
        email=EmailConfig(
            imap_host=str(email.get("imap_host", "imap.qq.com")),
            imap_port=int(email.get("imap_port", 993)),
            username=str(email.get("username", "")),
            password=os.getenv("PAPER_PILOT_EMAIL_PASSWORD", ""),
            mailbox=str(email.get("mailbox", "INBOX")),
            arxiv_sender_hint=str(email.get("arxiv_sender_hint", "arxiv")),
        ),
        storage=StorageConfig(
            data_dir=Path(storage.get("data_dir", "data")),
            memory_dir=Path(storage.get("memory_dir", "memory")),
        ),
        features=FeatureConfig(web_search=bool(features.get("web_search", False))),
        llm_tasks=_llm_task_configs(raw.get("llm_tasks", {}), llm, api_key),
        automation=AutomationConfig(
            default_date=default_date,
            date_strategy=str(
                automation.get("date_strategy", "configured" if default_date else "required")
            ).strip()
            or "required",
            daily_steps=str(automation.get("daily_steps", "recommend,status,index,report")).strip()
            or "recommend,status,index,report",
        ),
    )


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    content = path.read_text(encoding="utf-8")
    loaded = yaml.safe_load(content) if content.strip() else {}
    if loaded is None:
        return {}
    if not isinstance(loaded, dict):
        raise ValueError(f"配置文件必须是 YAML 对象: {path}")
    return loaded


def _build_llm_config(llm: dict[str, Any], api_key: str) -> LLMConfig:
    return LLMConfig(
        base_url=str(llm.get("base_url", "https://api.openai.com/v1")).rstrip("/"),
        model=str(llm.get("model", "default-chat-model")),
        api_key=api_key,
        extra_body=_llm_extra_body(llm),
    )


def _llm_task_configs(raw_tasks: Any, base_llm: dict[str, Any], api_key: str) -> dict[str, LLMConfig]:
    if raw_tasks is None:
        return {}
    if not isinstance(raw_tasks, dict):
        raise ValueError("llm_tasks 必须是 YAML 对象")
    task_configs: dict[str, LLMConfig] = {}
    for raw_name, raw_task in raw_tasks.items():
        task_name = str(raw_name).strip().lower()
        if not task_name:
            continue
        if not isinstance(raw_task, dict):
            raise ValueError(f"llm_tasks.{task_name} 必须是 YAML 对象")
        task_configs[task_name] = _build_llm_config(_merge_llm_task(base_llm, raw_task), api_key)
    return task_configs


def _merge_llm_task(base_llm: dict[str, Any], task_llm: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base_llm)
    for key, value in task_llm.items():
        if key == "extra_body" and isinstance(value, dict) and isinstance(merged.get("extra_body"), dict):
            merged[key] = dict(merged["extra_body"]) | value
        else:
            merged[key] = value
    return merged


def _llm_extra_body(llm: dict[str, Any]) -> dict[str, Any]:
    extra: dict[str, Any] = {}
    if "reasoning_effort" in llm:
        extra["reasoning_effort"] = llm["reasoning_effort"]
    if "thinking" in llm:
        extra["thinking"] = _normalize_thinking(llm["thinking"])
    if isinstance(llm.get("extra_body"), dict):
        extra.update(llm["extra_body"])
    return extra


def _optional_string(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _normalize_thinking(value: Any) -> Any:
    if isinstance(value, bool):
        return {"type": "enabled" if value else "disabled"}
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"enabled", "disabled", "auto"}:
            return {"type": lowered}
    return value
