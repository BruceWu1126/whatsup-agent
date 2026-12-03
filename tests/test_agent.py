"""Test the tool loop with a scripted fake client: no Ollama server needed."""

import json
import logging

from ollama import ChatResponse, Message

from whatsup.agent import ask
from whatsup.cli import main


def tool_call(name, **arguments):
    return Message.ToolCall(function=Message.ToolCall.Function(name=name, arguments=arguments))


class FakeClient:
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def chat(self, model, messages, **kwargs):
        self.calls.append(list(messages))
        return ChatResponse(model=model, message=self.replies.pop(0))


def test_loop_runs_requested_tool_and_returns_final_answer(caplog):
    caplog.set_level(logging.INFO, logger="whatsup")
    client = FakeClient(
        [
            Message(role="assistant", content="", tool_calls=[tool_call("system_probe", aspect="memory")]),
            Message(role="assistant", content="Memory is fine."),
        ]
    )
    answer = ask("why slow?", model="fake", client=client)

    assert answer == "Memory is fine."
    assert len(client.calls) == 2
    tool_message = client.calls[1][-1]
    assert tool_message["role"] == "tool"
    assert json.loads(tool_message["content"])["aspect"] == "memory"
    assert "[step 1] system_probe(aspect='memory') -> " in caplog.messages[0]


def test_bad_tool_arguments_are_reported_to_the_model():
    client = FakeClient(
        [
            Message(role="assistant", content="", tool_calls=[tool_call("system_probe", aspect="gpu")]),
            Message(role="assistant", content="ok"),
        ]
    )
    ask(model="fake", client=client)
    assert "error" in json.loads(client.calls[1][-1]["content"])


def test_loop_stops_after_max_steps():
    looping = Message(role="assistant", content="", tool_calls=[tool_call("system_probe", aspect="cpu")])
    client = FakeClient([looping] * 3)
    answer = ask(model="fake", client=client, max_steps=3)
    assert "No final answer" in answer


def test_cli_probe_prints_json(capsys):
    assert main(["--probe", "disk"]) == 0
    assert json.loads(capsys.readouterr().out)["aspect"] == "disk"
