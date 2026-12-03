# SPDX-FileCopyrightText: 2026 Bingda WU
# SPDX-License-Identifier: MIT

"""A scripted stand-in for the Ollama client: the agent is tested without a model or a server."""

from ollama import ChatResponse, Message


def tool_call(name, **arguments):
    """A tool call as the Ollama client returns it."""
    return Message.ToolCall(function=Message.ToolCall.Function(name=name, arguments=arguments))


def calls(*tool_calls):
    """An assistant message that requests tools."""
    return Message(role="assistant", content="", tool_calls=list(tool_calls))


def answer(text, thinking=None):
    """An assistant message with a final answer (and, for thinking models, its reasoning)."""
    return Message(role="assistant", content=text, thinking=thinking)


class FakeClient:
    """Replays scripted replies instead of calling a model, and records what it was sent."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []  # the messages of each call
        self.options = []  # the keyword arguments of each call (tools, think)

    def chat(self, model, messages, **kwargs):
        self.calls.append(list(messages))
        self.options.append(kwargs)
        return ChatResponse(model=model, message=self.replies.pop(0))

    def tool_results(self, call_index):
        """The tool messages appended before model call number `call_index` (0-based)."""
        return [m for m in self.calls[call_index] if isinstance(m, dict) and m["role"] == "tool"]
