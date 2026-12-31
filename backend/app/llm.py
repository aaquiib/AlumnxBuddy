"""One place for all chat-model calls: picks the provider, falls back, and records tokens."""

import logging
import time
from functools import lru_cache
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq
from pydantic import BaseModel

from app import usage
from app.config import get_settings

log = logging.getLogger(__name__)
TIMEOUT_SECONDS = 30


class ModelUnavailableError(Exception):
    """Every configured model failed or is rate-limited."""


@lru_cache
def _model(name: str) -> BaseChatModel:
    settings = get_settings()
    if name.startswith("gemini"):
        return ChatGoogleGenerativeAI(
            model=name,
            google_api_key=settings.gemini_api_key,
            temperature=0.2,
            timeout=TIMEOUT_SECONDS,
            max_retries=1,
        )
    return ChatGroq(
        model=name,
        api_key=settings.groq_api_key,
        temperature=0.2,
        reasoning_effort="low",
        timeout=TIMEOUT_SECONDS,
        max_retries=0,
    )


async def _first_working(stage: str, names: str, build: Any, messages: list[BaseMessage]) -> Any:
    for name in names.split(","):
        started = time.perf_counter()
        try:
            result = await build(_model(name)).ainvoke(messages)
        except Exception as error:  # noqa: BLE001 - any provider error means "try the next model"
            log.warning("%s failed on %s: %s", stage, name, type(error).__name__)
            continue
        message: AIMessage = result["raw"] if isinstance(result, dict) else result
        tokens = message.usage_metadata or {}
        usage.record(
            usage.Call(
                stage=stage,
                model=name,
                input_tokens=tokens.get("input_tokens", 0),
                output_tokens=tokens.get("output_tokens", 0),
                duration_ms=round((time.perf_counter() - started) * 1000),
            )
        )
        if isinstance(result, dict):
            if result["parsed"] is None:
                log.warning("%s returned invalid data on %s", stage, name)
                continue
            return result["parsed"]
        return message
    raise ModelUnavailableError(stage)


def _structured(model: BaseChatModel, schema: type[BaseModel]) -> Any:
    # Without strict mode, Groq's models sometimes repeat the schema instead of filling it in.
    strict = {"strict": True} if isinstance(model, ChatGroq) else {}
    return model.with_structured_output(schema, method="json_schema", include_raw=True, **strict)


async def chat(messages: list[BaseMessage], tools: list | None = None) -> AIMessage:
    """The agent's own turn. It may answer or ask for a tool."""
    return await _first_working(
        "agent",
        get_settings().agent_models,
        lambda model: model.bind_tools(tools) if tools else model,
        messages,
    )


async def extract[T: BaseModel](
    stage: str, schema: type[T], messages: list[BaseMessage], strong: bool = False
) -> T:
    """Returns data in the given shape. Uses the cheaper model unless `strong` is set."""
    settings = get_settings()
    return await _first_working(
        stage,
        settings.agent_models if strong else settings.light_models,
        lambda model: _structured(model, schema),
        messages,
    )
