"""The tool-calling loop: model asks for measurements, we run them, model answers."""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from typing import Any, Protocol

from whatsup.probe import TOOL_SCHEMA, system_probe

SYSTEM_PROMPT = (
    "You diagnose why a Linux machine feels slow. You MUST call the system_probe tool "
    "to measure memory, cpu, disk and processes before answering. In your final answer, "
    "quote the exact numbers the tool returned, name the most likely bottleneck, and "
    "suggest one concrete action. Answer in at most four sentences."
)

DEFAULT_QUESTION = "Why is my machine slow right now?"


class ChatClient(Protocol):
    """The subset of ollama.Client this module needs (makes testing easy)."""

    def chat(
        self,
        model: str = "",
        messages: Sequence[Any] | None = None,
        *,
        tools: Sequence[Any] | None = None,
        think: bool | None = None,
    ) -> Any: ...


def _call_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name != "system_probe":
        return {"error": f"unknown tool {name!r}"}
    try:
        return system_probe(str(arguments.get("aspect", "")))
    except ValueError as exc:  # report bad arguments back to the model
        return {"error": str(exc)}


def ask(
    question: str = DEFAULT_QUESTION,
    *,
    model: str,
    client: ChatClient | None = None,
    max_steps: int = 6,
    think: bool | None = None,
    log: Callable[[str], None] = lambda _line: None,
) -> str:
    """Run the loop and return the model's final answer.

    Each step sends the conversation to the model. If it requests tools, we run
    them, append the results as `tool` messages and loop; otherwise its text is
    the answer. `max_steps` bounds the number of model calls.
    """
    if client is None:
        from ollama import Client  # imported lazily so tests need no server

        client = Client()  # honours the OLLAMA_HOST environment variable

    messages: list[Any] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]
    extra: dict[str, Any] = {} if think is None else {"think": think}

    for step in range(1, max_steps + 1):
        response = client.chat(model=model, messages=messages, tools=[TOOL_SCHEMA], **extra)
        message = response.message
        messages.append(message)

        if not message.tool_calls:
            return (message.content or "").strip()

        for call in message.tool_calls:
            name = call.function.name
            arguments = dict(call.function.arguments or {})
            result = _call_tool(name, arguments)
            log(
                f"[step {step}] {name}({', '.join(f'{k}={v!r}' for k, v in arguments.items())}) -> {json.dumps(result)}"
            )
            messages.append({"role": "tool", "tool_name": name, "content": json.dumps(result)})

    return f"No final answer after {max_steps} model calls (the model kept requesting tools)."
