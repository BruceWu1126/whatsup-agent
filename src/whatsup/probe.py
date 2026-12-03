"""Read-only system measurements, exposed to the model as one tool.

Every function returns a small JSON-serialisable dict, so the model sees
plain numbers it can quote, and the user can check them against
`free -h`, `df -h /`, `uptime` and `ps`.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from typing import Any

import psutil

GIB = 1024**3
MIB = 1024**2


def _round(value: float, digits: int = 2) -> float:
    return round(float(value), digits)


def probe_memory() -> dict[str, Any]:
    """RAM and swap usage."""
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
    """Load average (1/5/15 min) and how it compares to the number of CPUs."""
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
    """Usage of the file system that contains `path`."""
    usage = psutil.disk_usage(path)
    return {
        "path": path,
        "total_gib": _round(usage.total / GIB),
        "free_gib": _round(usage.free / GIB),
        "used_percent": _round(usage.percent, 1),
    }


def probe_processes(limit: int = 5) -> dict[str, Any]:
    """The `limit` processes using the most resident memory (RSS)."""
    rows = []
    for proc in psutil.process_iter(["pid", "name", "memory_info"]):
        info = proc.info
        mem = info.get("memory_info")
        if mem is None:  # access denied or process vanished
            continue
        rows.append({"pid": info["pid"], "name": info.get("name") or "?", "rss_mib": _round(mem.rss / MIB, 1)})
    rows.sort(key=lambda row: row["rss_mib"], reverse=True)
    return {"top_by_memory": rows[:limit]}


PROBES: dict[str, Callable[[], dict[str, Any]]] = {
    "memory": probe_memory,
    "cpu": probe_cpu,
    "disk": lambda: probe_disk(os.environ.get("WHATSUP_DISK_PATH", "/")),
    "processes": probe_processes,
}

ASPECTS = tuple(PROBES)


def system_probe(aspect: str) -> dict[str, Any]:
    """Measure one aspect of the machine: memory, cpu, disk or processes."""
    try:
        probe = PROBES[aspect]
    except KeyError:
        raise ValueError(f"unknown aspect {aspect!r}; expected one of {', '.join(ASPECTS)}") from None
    return {"aspect": aspect, **probe()}


# JSON schema of the tool, in the format the Ollama chat API expects.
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
