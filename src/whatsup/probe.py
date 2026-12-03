# SPDX-FileCopyrightText: 2026 Bingda WU
# SPDX-License-Identifier: MIT

"""Read-only system measurements, exposed to the model as one tool.

Every probe returns a small JSON-serialisable dict, so the model sees plain
numbers it can quote, and the user can check them against `free -h`,
`df -h /`, `uptime` and `ps`. The model reaches them through one entry
point, `system_probe`, described to it by `TOOL_SCHEMA`.

Example:
    ```python
    from whatsup.probe import system_probe

    system_probe("memory")
    # {'aspect': 'memory', 'total_gib': 15.43, 'used_percent': 13.8, ...}
    ```
"""

from __future__ import annotations

import logging
import os
import time
from collections.abc import Callable
from typing import Any

import psutil

log = logging.getLogger(__name__)

GIB = 1024**3
"""Bytes in a gibibyte: sizes are reported in GiB, like `free -h`."""
MIB = 1024**2
"""Bytes in a mebibyte: process memory is reported in MiB."""


class ProbeError(RuntimeError):
    """A measurement failed: missing path, permission denied, ...

    The original exception (an `OSError` or a `psutil.Error`) is kept as
    `__cause__`.
    """


def _round(value: float, digits: int = 2) -> float:
    return round(float(value), digits)


def probe_memory() -> dict[str, Any]:
    """Measure RAM and swap usage.

    Returns:
        `total_gib` and `available_gib` (RAM, in GiB), `used_percent`,
        `swap_total_gib` and `swap_used_percent`.
    """
    vm = psutil.virtual_memory()
    swap = psutil.swap_memory()
    return {
        "total_gib": _round(vm.total / GIB),
        "available_gib": _round(vm.available / GIB),
        "used_percent": _round(vm.percent, 1),
        "swap_total_gib": _round(swap.total / GIB),
        "swap_used_percent": _round(swap.percent, 1),
    }


def probe_cpu() -> dict[str, Any]:
    """Measure the load average and compare it to the number of CPUs.

    Returns:
        `logical_cpus`, `load_1m`, `load_5m` and `load_15m` (runnable tasks,
        averaged over 1, 5 and 15 minutes), `load_per_cpu_1m` (above 1.0 the
        machine is CPU-bound) and `cpu_percent` (sampled over 0.3 s).
    """
    load1, load5, load15 = psutil.getloadavg()
    cpus = psutil.cpu_count(logical=True) or 1
    return {
        "logical_cpus": cpus,
        "load_1m": _round(load1),
        "load_5m": _round(load5),
        "load_15m": _round(load15),
        # > 1.0 means more runnable tasks than CPUs: the machine is CPU-bound.
        "load_per_cpu_1m": _round(load1 / cpus),
        "cpu_percent": _round(psutil.cpu_percent(interval=0.3), 1),
    }


def probe_disk(path: str = "/") -> dict[str, Any]:
    """Measure the file system that contains `path`.

    Args:
        path: any path on the file system to measure.

    Returns:
        `path`, `total_gib`, `free_gib` and `used_percent`.

    Raises:
        FileNotFoundError: `path` does not exist.
    """
    usage = psutil.disk_usage(path)
    return {
        "path": path,
        "total_gib": _round(usage.total / GIB),
        "free_gib": _round(usage.free / GIB),
        "used_percent": _round(usage.percent, 1),
    }


def probe_processes(limit: int = 5) -> dict[str, Any]:
    """Find the processes that use the most memory.

    Processes that cannot be read (access denied, or exited during the scan)
    are skipped, and their number is logged at DEBUG level.

    Args:
        limit: how many processes to return.

    Returns:
        `top_by_memory`: up to `limit` dicts with `pid`, `name` and
        `rss_mib` (resident memory, in MiB), largest first.
    """
    rows = []
    skipped = 0
    for proc in psutil.process_iter(["pid", "name", "memory_info"]):
        info = proc.info
        mem = info.get("memory_info")
        if mem is None:  # access denied or process vanished
            skipped += 1
            continue
        rows.append({"pid": info["pid"], "name": info.get("name") or "?", "rss_mib": _round(mem.rss / MIB, 1)})
    if skipped:
        log.debug("skipped %d of %d processes (access denied or already exited)", skipped, skipped + len(rows))
    rows.sort(key=lambda row: row["rss_mib"], reverse=True)
    return {"top_by_memory": rows[:limit]}


def _probe_configured_disk() -> dict[str, Any]:
    path = os.environ.get("WHATSUP_DISK_PATH", "/")
    if path != "/":
        log.debug("measuring the file system of %s (from $WHATSUP_DISK_PATH)", path)
    return probe_disk(path)


PROBES: dict[str, Callable[[], dict[str, Any]]] = {
    "memory": probe_memory,
    "cpu": probe_cpu,
    "disk": _probe_configured_disk,
    "processes": probe_processes,
}
"""The probe that measures each aspect. The disk probe measures `/`, or the
path in the `WHATSUP_DISK_PATH` environment variable."""

ASPECTS = tuple(PROBES)
"""The aspects `system_probe` accepts: `memory`, `cpu`, `disk`, `processes`."""


def system_probe(aspect: str) -> dict[str, Any]:
    """Measure one aspect of the machine: the tool the model calls.

    Args:
        aspect: one of `ASPECTS`. Models do not always respect the schema,
            so the case and the surrounding spaces are ignored.

    Returns:
        `{"aspect": name}`, with the normalised name, followed by the values
        of the matching probe (`probe_memory`, `probe_cpu`, `probe_disk` or
        `probe_processes`).

    Raises:
        ValueError: unknown `aspect`: the caller's mistake, which the model
            can correct.
        ProbeError: the measurement itself failed.

    Example:
        >>> system_probe(" Disk ")["aspect"]
        'disk'
    """
    name = aspect.strip().lower()
    try:
        probe = PROBES[name]
    except KeyError:
        raise ValueError(f"unknown aspect {aspect!r}; expected one of {', '.join(ASPECTS)}") from None
    if name != aspect:
        log.debug("aspect %r read as %r", aspect, name)
    started = time.perf_counter()
    try:
        values = probe()
    except (OSError, psutil.Error) as exc:
        raise ProbeError(f"{name} measurement failed: {exc}") from exc
    log.debug("measured %s in %.1f ms: %s", name, (time.perf_counter() - started) * 1000, values)
    return {"aspect": name, **values}


TOOL_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "system_probe",
        "description": (
            "Measure the current state of this Linux machine. Call it once per aspect you need; "
            "never guess numbers. memory = RAM and swap, cpu = load average vs CPU count, "
            "disk = root file system usage, processes = top memory consumers."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "aspect": {"type": "string", "enum": list(ASPECTS), "description": "What to measure."},
            },
            "required": ["aspect"],
        },
    },
}
"""How the model sees `system_probe`: a JSON schema in the format of the
Ollama chat API (`tools=[TOOL_SCHEMA]`). Its `enum` is `ASPECTS`."""
