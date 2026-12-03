"""Model transport adapters with consistent response and usage fields."""

import re
import time
from collections.abc import Callable
from typing import Any, Protocol

import httpx

from livebench.contracts import ModelSettings, Response, Usage


class Provider(Protocol):
    def complete(self, item_id: str, prompt: str) -> Response: ...


def parse_response(settings: ModelSettings, data: dict[str, Any]) -> tuple[str, str | None, Usage]:
    if settings.backend == "openai":
        choice = data["choices"][0]
        raw_usage = data.get("usage") or {}
        return (
            choice["message"].get("content") or "",
            choice.get("finish_reason"),
            Usage(
                prompt_tokens=raw_usage.get("prompt_tokens"),
                completion_tokens=raw_usage.get("completion_tokens"),
                total_tokens=raw_usage.get("total_tokens"),
            ),
        )
    if settings.backend == "anthropic":
        answer = "\n".join(block["text"] for block in data["content"] if block["type"] == "text")
        raw_usage = data.get("usage") or {}
        count = raw_usage.get("input_tokens")
        if count is not None:
            count += raw_usage.get("cache_read_input_tokens") or 0
            count += raw_usage.get("cache_creation_input_tokens") or 0
        output = raw_usage.get("output_tokens")
        reason = data.get("stop_reason")
    else:
        answer = data["message"].get("content") or ""
        reason = data.get("done_reason")
        count = data.get("prompt_eval_count")
        output = data.get("eval_count")
    total = count + output if count is not None and output is not None else None
    return answer, reason, Usage(prompt_tokens=count, completion_tokens=output, total_tokens=total)


class ChatProvider:
    def __init__(
        self,
        settings: ModelSettings,
        client: httpx.Client,
        *,
        key: str | None = None,
        workspace: str | None = None,
        response_time_precision: int | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.settings = settings
        self.client = client
        self.sleep = sleep
        self.response_time_precision = response_time_precision
        self.headers = {"Authorization": f"Bearer {key}"} if key else {}
        if settings.backend == "anthropic":
            self.headers = {"anthropic-version": "2023-06-01"}
            if key:
                self.headers["x-api-key"] = key
            if workspace:
                self.headers["anthropic-workspace-id"] = workspace

    def request(self, prompt: str) -> tuple[str, dict[str, Any]]:
        settings = self.settings
        body: dict[str, Any] = {
            "model": settings.model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
        }
        effort = settings.reasoning_effort
        if settings.backend == "openai":
            body["max_completion_tokens"] = settings.max_output_tokens
            if effort:
                body["reasoning_effort"] = effort
            return "chat/completions", body
        if settings.backend == "anthropic":
            body["max_tokens"] = settings.max_output_tokens
            if settings.adaptive_thinking:
                body["thinking"] = {"type": "adaptive"}
            if effort:
                body["output_config"] = {"effort": effort}
            return "messages", body
        body["options"] = {"num_ctx": settings.num_ctx, "num_predict": settings.max_output_tokens}
        if effort:
            body["think"] = {"true": True, "false": False}.get(effort, effort)
        return "api/chat", body

    def complete(self, item_id: str, prompt: str) -> Response:
        suffix, body = self.request(prompt)
        url = f"{str(self.settings.endpoint).rstrip('/')}/{suffix}"
        started = time.monotonic()
        for attempt in range(4):
            try:
                result = self.client.post(url, json=body, headers=self.headers)
            except httpx.TransportError as exc:
                if attempt == 3:
                    raise ValueError(f"Provider connection failed ({type(exc).__name__})") from None
            else:
                if result.is_success:
                    try:
                        answer, reason, usage = parse_response(self.settings, result.json())
                        seconds = time.monotonic() - started
                        if self.response_time_precision is not None:
                            seconds = round(seconds, self.response_time_precision)
                        return Response(
                            id=item_id,
                            answer=re.sub(r"<think>.*?</think>", "", answer, flags=re.S).strip(),
                            finish_reason=reason,
                            usage=usage,
                            seconds=seconds,
                        )
                    except (ValueError, KeyError, TypeError, IndexError, AttributeError):
                        raise ValueError("Provider returned an invalid response") from None
                if attempt == 3 or (result.status_code != 429 and result.status_code < 500):
                    raise ValueError(f"Provider returned HTTP {result.status_code}")
            self.sleep(2**attempt)
        raise AssertionError("Provider retry loop exhausted")
