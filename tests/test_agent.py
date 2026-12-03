# SPDX-FileCopyrightText: 2026 Bingda WU
# SPDX-License-Identifier: MIT

"""The tool-calling loop, driven by a scripted fake client: no model, no Ollama server."""

import json
import logging

import pytest
from fakes import FakeClient, answer, calls, tool_call

from whatsup.agent import SYSTEM_PROMPT, ask
from whatsup.probe import TOOL_SCHEMA


def test_loop_runs_requested_tool_and_returns_final_answer(caplog):
    caplog.set_level(logging.INFO, logger="whatsup")
    client = FakeClient([calls(tool_call("system_probe", aspect="memory")), answer("Memory is fine.")])

    result = ask("why slow?", model="fake", client=client)

    assert result == "Memory is fine."
    assert len(client.calls) == 2
    [tool_message] = client.tool_results(1)
    assert json.loads(tool_message["content"])["aspect"] == "memory"
    assert caplog.messages[0].startswith("[step 1] system_probe(aspect='memory') -> {")
    assert "answer after 2 model call(s) and 1 tool call(s)" in caplog.messages[-1]


def test_conversation_starts_with_the_system_prompt_and_the_question():
    client = FakeClient([calls(tool_call("system_probe", aspect="cpu")), answer("ok")])
    ask("is it the CPU?", model="fake", client=client)
    first_call = client.calls[0]
    assert first_call == [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": "is it the CPU?"}]
    assert client.options[0]["tools"] == [TOOL_SCHEMA]


def test_every_tool_call_of_a_step_gets_its_result():
    client = FakeClient(
        [calls(tool_call("system_probe", aspect="memory"), tool_call("system_probe", aspect="disk")), answer("ok")]
    )
    ask(model="fake", client=client)
    assert [json.loads(m["content"])["aspect"] for m in client.tool_results(1)] == ["memory", "disk"]


@pytest.mark.parametrize(("think", "sent"), [(None, False), (True, True), (False, True)])
def test_think_is_sent_only_when_forced(think, sent):
    client = FakeClient([answer("ok")])
    ask(model="fake", client=client, think=think)
    assert ("think" in client.options[0]) is sent


def test_bad_tool_arguments_are_reported_to_the_model_and_logged_as_warning(caplog):
    client = FakeClient([calls(tool_call("system_probe", aspect="gpu")), answer("ok")])
    ask(model="fake", client=client)
    [tool_message] = client.tool_results(1)
    assert "unknown aspect 'gpu'" in json.loads(tool_message["content"])["error"]
    [warning] = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert warning.name == "whatsup.agent"
    assert "system_probe(aspect='gpu') with invalid arguments" in warning.getMessage()


def test_unknown_tool_is_reported_to_the_model(caplog):
    client = FakeClient([calls(tool_call("rm_rf", path="/")), answer("ok")])
    ask(model="fake", client=client)
    assert json.loads(client.tool_results(1)[0]["content"]) == {"error": "unknown tool 'rm_rf'"}
    assert "unknown tool 'rm_rf'" in caplog.text


def test_failed_measurement_is_reported_to_the_model_and_logged_as_error(caplog, monkeypatch, tmp_path):
    monkeypatch.setenv("WHATSUP_DISK_PATH", str(tmp_path / "missing"))
    client = FakeClient([calls(tool_call("system_probe", aspect="disk")), answer("ok")])

    assert ask(model="fake", client=client) == "ok"  # the run goes on

    assert "disk measurement failed" in json.loads(client.tool_results(1)[0]["content"])["error"]
    [error] = [r for r in caplog.records if r.levelno == logging.ERROR]
    assert error.getMessage().startswith("system_probe(aspect='disk') failed: ")


def test_answer_without_any_measurement_is_logged_as_warning(caplog):
    client = FakeClient([answer("Probably Chrome.")])
    assert ask(model="fake", client=client) == "Probably Chrome."
    assert "without calling system_probe" in caplog.text


def test_empty_answer_is_logged_as_warning(caplog):
    client = FakeClient([calls(tool_call("system_probe", aspect="cpu")), answer("  ")])
    assert ask(model="fake", client=client) == ""
    assert "the model returned an empty answer" in caplog.text


def test_model_thinking_is_logged_at_debug_level_only(caplog):
    caplog.set_level(logging.DEBUG, logger="whatsup")
    client = FakeClient([answer("ok", thinking="The user wants numbers, I should call the tool.")])
    ask(model="fake", client=client)
    [record] = [r for r in caplog.records if "model thinking" in r.getMessage()]
    assert record.levelno == logging.DEBUG
    assert record.getMessage().endswith("The user wants numbers, I should call the tool.")


def test_loop_stops_after_max_steps_with_a_warning(caplog):
    looping = calls(tool_call("system_probe", aspect="cpu"))
    client = FakeClient([looping] * 3)
    result = ask(model="fake", client=client, max_steps=3)
    assert result.startswith("No final answer after 3 model calls")
    assert len(client.calls) == 3
    assert "no final answer after 3 model calls" in caplog.text


@pytest.mark.xfail(reason="known bug: aspect names are case-sensitive, a model may send ' CPU'")
def test_aspect_names_from_the_model_are_case_insensitive():
    client = FakeClient(
        [
            calls(tool_call("system_probe", aspect="memory"), tool_call("system_probe", aspect=" CPU")),
            answer("ok"),
        ]
    )
    ask(model="fake", client=client)
    results = [json.loads(m["content"]) for m in client.tool_results(1)]
    assert [result.get("aspect") for result in results] == ["memory", "cpu"]
