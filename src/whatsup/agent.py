# SPDX-FileCopyrightText: 2026 Bingda WU
# SPDX-License-Identifier: MIT

"""The tool-calling loop: the model asks for measurements, we run them, the model answers.

`ask` sends the question to an Ollama model together with the description of
one tool, `whatsup.probe.system_probe`. While the model replies with tool
calls, the loop runs them and sends the results back; the first reply without
tool calls is the answer.

Logging (logger `whatsup.agent`): INFO for each tool call and the final
summary, WARNING when the answer should not be trusted, ERROR when a
measurement fails, DEBUG for what is sent to the model.
"""

from __future__ import annotations

import json
import logging
import os
import time
from collections.abc import Mapping, Sequence
from typing import Any, Protocol

from whatsup.probe import TOOL_SCHEMA, ProbeError, system_probe

log = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You diagnose why a Linux machine feels slow. You MUST call the system_probe tool "
    "to measure memory, cpu, disk and processes before answering. In your final answer, "
    "quote the exact numbers the tool returned, name the most likely bottleneck, and "
    "suggest one concrete action. Answer in at most four sentences."
)

"""First message of every conversation: forces the model to measure before it answers."""

DEFAULT_QUESTION = "Why is my machine slow right now?"
"""Question asked when the user gives none."""


class ChatClient(Protocol):
    """What `ask` needs from a client: the `chat` method of `ollama.Client`.

    Any object with this method works, which is how the tests replace the
    model with a scripted fake.
    """

    def chat(
        self,
        model: str = "",
        messages: Sequence[Any] | None = None,
        *,
        tools: Sequence[Any] | None = None,
        think: bool | None = None,
    ) -> Any:
        """Send the conversation to `model`; return a response with a `message`."""
        ...


def format_call(name: str, arguments: Mapping[str, Any]) -> str:
    """Write a tool call the way a Python call looks, for the logs.

    Args:
        name: name of the tool.
        arguments: arguments the model gave, by name.

    Returns:
        The call as text.

    Example:
        >>> format_call("system_probe", {"aspect": "memory"})
        "system_probe(aspect='memory')"
    """
    return f"{name}({', '.join(f'{key}={value!r}' for key, value in arguments.items())})"


def _call_tool(name: str, arguments: Mapping[str, Any]) -> dict[str, Any]:
    """Run one tool call; every failure becomes an error message for the model."""
    if name != "system_probe":
        log.warning("the model requested an unknown tool %r; reporting the error to the model", name)
        return {"error": f"unknown tool {name!r}"}
    try:
        return system_probe(str(arguments.get("aspect", "")))
    except ValueError as exc:  # bad arguments: the model can correct them and call again
        log.warning("the model called %s with invalid arguments: %s", format_call(name, arguments), exc)
        return {"error": str(exc)}
    except ProbeError as exc:  # the machine could not be measured: report it, keep going
        log.error("%s failed: %s", format_call(name, arguments), exc)
        return {"error": str(exc)}


def ask(
    question: str = DEFAULT_QUESTION,
    *,
    model: str,
    client: ChatClient | None = None,
    max_steps: int = 6,
    think: bool | None = None,
) -> str:
    """Ask the model a question and let it measure the machine before it answers.

    Each step sends the whole conversation to the model. If it requests
    tools, they run, their results are appended as `tool` messages, and the
    loop goes on; otherwise the model's text is the answer. A tool that fails
    does not stop the loop: the error is sent to the model as the result.

    Args:
        question: what the user wants to know.
        model: name of an Ollama model that supports tool calling.
        client: the client to talk to; by default an `ollama.Client`, which
            reads the server address from `OLLAMA_HOST`.
        max_steps: maximum number of model calls.
        think: force the model's thinking mode on or off; `None` lets the
            model choose.

    Returns:
        The model's final answer, stripped; or a message saying that there
        was no answer after `max_steps` model calls.

    Raises:
        ConnectionError: the Ollama server cannot be reached.
        ollama.ResponseError: the server refused the request (unknown
            model, model without tool support, ...).

    Example:
        ```python
        from whatsup.agent import ask

        print(ask("Is the disk full?", model="qwen3.5:4b"))
        ```
    """
    if client is None:
        from ollama import Client  # imported lazily so tests need no server

        log.debug("connecting to Ollama at %s", os.environ.get("OLLAMA_HOST", "http://localhost:11434"))
        client = Client()  # honours the OLLAMA_HOST environment variable

    messages: list[Any] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]
    extra: dict[str, Any] = {} if think is None else {"think": think}
    tool_calls = 0
    started = time.perf_counter()

    for step in range(1, max_steps + 1):
        log.debug("step %d: sending %d messages to model %s (think=%s)", step, len(messages), model, think)
        response = client.chat(model=model, messages=messages, tools=[TOOL_SCHEMA], **extra)
        message = response.message
        messages.append(message)
        if message.thinking:
            log.debug("step %d: model thinking: %s", step, message.thinking)

        if not message.tool_calls:
            answer = (message.content or "").strip()
            if tool_calls == 0:
                log.warning("the model answered without calling system_probe: its numbers are not measured")
            if not answer:
                log.warning("the model returned an empty answer")
            log.info(
                "answer after %d model call(s) and %d tool call(s) in %.1f s",
                step,
                tool_calls,
                time.perf_counter() - started,
            )
            return answer

        for call in message.tool_calls:
            name = call.function.name
            arguments = dict(call.function.arguments or {})
            content = json.dumps(_call_tool(name, arguments))
            tool_calls += 1
            log.info("[step %d] %s -> %s", step, format_call(name, arguments), content)
            messages.append({"role": "tool", "tool_name": name, "content": content})

    log.warning("no final answer after %d model calls: the model kept requesting tools", max_steps)
    return f"No final answer after {max_steps} model calls (the model kept requesting tools)."
