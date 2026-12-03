# SPDX-FileCopyrightText: 2026 Bingda WU
# SPDX-License-Identifier: MIT

"""The command line: exit codes, what goes to stdout and stderr, and the logging options."""

import functools
import json
import logging
import re

import pytest
from fakes import FakeClient, answer, calls, tool_call
from ollama import ResponseError

from whatsup import __version__, agent, cli


def scripted_ask(*replies):
    """cli.ask, but talking to a fake client that plays `replies`."""
    return functools.partial(agent.ask, client=FakeClient(replies))


def raising(exception):
    def fail(*args, **kwargs):
        raise exception

    return fail


def test_probe_prints_json_on_stdout(capsys):
    assert cli.main(["--probe", "disk"]) == 0
    assert json.loads(capsys.readouterr().out)["aspect"] == "disk"


def test_failed_probe_is_an_error_with_exit_code_1(capsys, monkeypatch, tmp_path):
    monkeypatch.setenv("WHATSUP_DISK_PATH", str(tmp_path / "missing"))
    assert cli.main(["--probe", "disk"]) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert err.startswith("ERROR    whatsup.cli: disk measurement failed")


def test_answer_goes_to_stdout_and_tool_calls_to_stderr(capsys, monkeypatch):
    monkeypatch.setattr(
        cli, "ask", scripted_ask(calls(tool_call("system_probe", aspect="cpu")), answer("CPU is fine."))
    )
    assert cli.main(["is it slow?"]) == 0
    out, err = capsys.readouterr()
    assert out == "CPU is fine.\n"
    assert "INFO     whatsup.agent: [step 1] system_probe(aspect='cpu') -> " in err


def test_quiet_hides_the_tool_calls_but_not_the_warnings(capsys, monkeypatch):
    monkeypatch.setattr(cli, "ask", scripted_ask(answer("Probably Chrome.")))
    assert cli.main(["-q"]) == 0
    out, err = capsys.readouterr()
    assert out == "Probably Chrome.\n"
    assert "INFO" not in err
    assert "WARNING  whatsup.agent: the model answered without calling system_probe" in err


def test_unreachable_ollama_is_critical_with_exit_code_2(capsys, monkeypatch):
    monkeypatch.setattr(cli, "ask", raising(ConnectionError("Failed to connect to Ollama")))
    assert cli.main([]) == 2
    assert "CRITICAL whatsup.cli: cannot reach Ollama (Failed to connect to Ollama)" in capsys.readouterr().err


def test_model_refused_by_ollama_is_an_error_with_exit_code_1(capsys, monkeypatch):
    monkeypatch.setattr(cli, "ask", raising(ResponseError("model 'nope' not found", 404)))
    assert cli.main(["-m", "nope"]) == 1
    err = capsys.readouterr().err
    assert "ERROR    whatsup.cli: Ollama refused the request for model 'nope': model 'nope' not found" in err


def test_unexpected_exception_is_logged_with_its_traceback(capsys, monkeypatch):
    monkeypatch.setattr(cli, "ask", raising(KeyError("boom")))
    assert cli.main([]) == 1
    err = capsys.readouterr().err
    assert "ERROR    whatsup.cli: unexpected error" in err
    assert "Traceback (most recent call last)" in err
    assert "KeyError: 'boom'" in err


@pytest.mark.parametrize(("flags", "level"), [(["-q"], logging.WARNING), ([], logging.INFO), (["-v"], logging.DEBUG)])
def test_verbosity_flags_set_the_console_threshold(flags, level):
    cli.main([*flags, "--probe", "memory"])
    [console] = logging.getLogger("whatsup").handlers
    assert console.level == level


def test_quiet_and_verbose_cannot_be_combined(capsys):
    with pytest.raises(SystemExit) as exit_info:
        cli.main(["-q", "-v"])
    assert exit_info.value.code == 2
    assert "not allowed with argument" in capsys.readouterr().err


def test_log_file_keeps_debug_records_with_timestamps_and_line_numbers(capsys, tmp_path):
    log_file = tmp_path / "whatsup.log"
    cli.main(["--probe", "memory", "--log-file", str(log_file)])
    assert "DEBUG" not in capsys.readouterr().err  # the console stays at INFO
    text = log_file.read_text(encoding="utf-8")
    assert re.search(
        r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d{3} DEBUG +whatsup\.probe \(probe\.py:\d+\) measured memory in ", text, re.M
    )


def test_configuring_logging_twice_does_not_duplicate_lines(capsys):
    cli.configure_logging()
    cli.configure_logging()
    logging.getLogger("whatsup.test").warning("only once")
    assert capsys.readouterr().err.count("only once") == 1


def test_version(capsys):
    with pytest.raises(SystemExit):
        cli.main(["--version"])
    assert capsys.readouterr().out.strip() == f"whatsup {__version__}"
