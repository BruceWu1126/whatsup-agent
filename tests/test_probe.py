# SPDX-FileCopyrightText: 2026 Bingda WU
# SPDX-License-Identifier: MIT

"""system_probe and the measurements behind it.

The first tests read the real machine and only check shapes and ranges; the
others replace psutil functions with fakes, so the exact numbers are known.
"""

import json
import logging
from types import SimpleNamespace

import psutil
import pytest

from whatsup import probe
from whatsup.probe import ASPECTS, TOOL_SCHEMA, ProbeError, system_probe


@pytest.mark.parametrize("aspect", ASPECTS)
def test_every_aspect_returns_json_serialisable_dict(aspect):
    result = system_probe(aspect)
    assert result["aspect"] == aspect
    json.dumps(result)  # must be sendable to the model


def test_memory_percentages_are_in_range():
    result = system_probe("memory")
    assert 0 <= result["used_percent"] <= 100
    assert result["available_gib"] <= result["total_gib"]


@pytest.mark.parametrize("aspect", ["CPU", " cpu", "Cpu\n"])
def test_aspect_case_and_surrounding_spaces_are_ignored(aspect, caplog):
    caplog.set_level(logging.DEBUG, logger="whatsup")
    assert system_probe(aspect)["aspect"] == "cpu"
    assert f"aspect {aspect!r} read as 'cpu'" in caplog.text


def test_unknown_aspect_is_rejected():
    with pytest.raises(ValueError, match="unknown aspect"):
        system_probe("gpu")


def test_tool_schema_lists_the_same_aspects():
    enum = TOOL_SCHEMA["function"]["parameters"]["properties"]["aspect"]["enum"]
    assert enum == list(ASPECTS)


def test_cpu_load_is_divided_by_the_number_of_cpus(monkeypatch):
    monkeypatch.setattr(psutil, "getloadavg", lambda: (6.0, 3.0, 1.5))
    monkeypatch.setattr(psutil, "cpu_count", lambda logical=True: 4)
    monkeypatch.setattr(psutil, "cpu_percent", lambda interval=None: 87.5)
    assert probe.probe_cpu() == {
        "logical_cpus": 4,
        "load_1m": 6.0,
        "load_5m": 3.0,
        "load_15m": 1.5,
        "load_per_cpu_1m": 1.5,  # > 1: more runnable tasks than CPUs
        "cpu_percent": 87.5,
    }


def test_unknown_cpu_count_counts_as_one_cpu(monkeypatch):
    monkeypatch.setattr(psutil, "getloadavg", lambda: (2.0, 1.0, 0.5))
    monkeypatch.setattr(psutil, "cpu_count", lambda logical=True: None)  # psutil's answer when it cannot tell
    monkeypatch.setattr(psutil, "cpu_percent", lambda interval=None: 0.0)
    assert probe.probe_cpu()["load_per_cpu_1m"] == 2.0


def fake_process(pid, name, rss_mib):
    memory_info = None if rss_mib is None else SimpleNamespace(rss=rss_mib * probe.MIB)
    return SimpleNamespace(info={"pid": pid, "name": name, "memory_info": memory_info})


def test_processes_are_sorted_by_memory_and_limited(monkeypatch, caplog):
    caplog.set_level(logging.DEBUG, logger="whatsup")
    processes = [
        fake_process(1, "init", 10),
        fake_process(2, "chrome", 900),
        fake_process(3, "secret", None),  # access denied: psutil gives no memory_info
        fake_process(4, "ollama", 300),
        fake_process(5, None, 50),  # no name
    ]
    monkeypatch.setattr(psutil, "process_iter", lambda attrs: iter(processes))

    result = probe.probe_processes(limit=3)

    assert result["top_by_memory"] == [
        {"pid": 2, "name": "chrome", "rss_mib": 900.0},
        {"pid": 4, "name": "ollama", "rss_mib": 300.0},
        {"pid": 5, "name": "?", "rss_mib": 50.0},
    ]
    assert "skipped 1 of 5 processes" in caplog.text


def test_disk_path_can_be_chosen_with_an_environment_variable(monkeypatch, tmp_path):
    monkeypatch.setenv("WHATSUP_DISK_PATH", str(tmp_path))
    assert system_probe("disk")["path"] == str(tmp_path)


def test_missing_disk_path_raises_probe_error(monkeypatch, tmp_path):
    monkeypatch.setenv("WHATSUP_DISK_PATH", str(tmp_path / "missing"))
    with pytest.raises(ProbeError, match="disk measurement failed") as error:
        system_probe("disk")
    assert isinstance(error.value.__cause__, FileNotFoundError)  # the original error is kept


def test_access_denied_raises_probe_error(monkeypatch):
    def denied():
        raise psutil.AccessDenied(pid=1)

    monkeypatch.setitem(probe.PROBES, "memory", denied)
    with pytest.raises(ProbeError, match="memory measurement failed"):
        system_probe("memory")


def test_each_measurement_is_logged_at_debug_level_with_its_duration(caplog):
    caplog.set_level(logging.DEBUG, logger="whatsup")
    system_probe("memory")
    [record] = [r for r in caplog.records if r.getMessage().startswith("measured memory in ")]
    assert record.levelno == logging.DEBUG
