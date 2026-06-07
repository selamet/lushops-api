"""Reads real container state from the Docker daemon and runs lifecycle actions.

Maps Docker's `inspect`/`stats` output onto the API's container + metric schema
(camelCase payloads, ready to PATCH/POST as-is).
"""

import re
from datetime import UTC, datetime

import docker
from docker.errors import NotFound
from docker.models.containers import Container as DockerContainer

# Docker status -> ContainerStatus enum value on the API.
_STATUS_MAP = {
    "running": "running",
    "restarting": "restarting",
    "paused": "paused",
    "exited": "exited",
    "dead": "exited",
    "created": "exited",
}

_LIVE = ("running", "restarting")
_MB = 1024 * 1024
_TIMESTAMP = re.compile(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})")


class DockerSource:
    def __init__(self) -> None:
        self._client = docker.from_env()

    def get(self, name: str) -> DockerContainer | None:
        try:
            return self._client.containers.get(name)
        except NotFound:
            return None

    def snapshot(self, container: DockerContainer) -> dict:
        """A ContainerUpdate-shaped payload built from inspect (+ stats when live)."""
        container.reload()
        state = container.attrs.get("State", {})
        status = _STATUS_MAP.get(state.get("Status", ""), "exited")
        update = {
            "status": status,
            "health": _health(state),
            "restarts": container.attrs.get("RestartCount", 0),
            "uptime": _uptime(state.get("StartedAt")),
            "exitCode": state.get("ExitCode") if status == "exited" else None,
        }
        if status in _LIVE:
            update.update(_metrics(container))
        else:
            update.update({"cpu": 0, "mem": 0, "memPct": 0, "net": 0})
        return update

    @staticmethod
    def is_live(update: dict) -> bool:
        return update["status"] in _LIVE

    @staticmethod
    def metric_sample(update: dict) -> dict:
        return {"cpu": update["cpu"], "memPct": update["memPct"], "net": update["net"]}

    @staticmethod
    def run_action(container: DockerContainer, action: str) -> None:
        if action == "restart":
            container.restart()
        elif action == "stop":
            container.stop()
        elif action == "start":
            container.start()
        else:
            raise ValueError(f"Unknown action: {action}")


def _metrics(container: DockerContainer) -> dict:
    stats = container.stats(stream=False)
    usage, limit = _memory(stats)
    return {
        "cpu": round(_cpu_percent(stats), 1),
        "mem": round(usage / _MB),
        "memLimit": round(limit / _MB),
        "memPct": round(usage / limit * 100, 1) if limit else 0,
        "net": round(_network_mb(stats), 1),
    }


def _cpu_percent(stats: dict) -> float:
    cpu = stats.get("cpu_stats", {})
    pre = stats.get("precpu_stats", {})
    cpu_delta = cpu.get("cpu_usage", {}).get("total_usage", 0) - pre.get("cpu_usage", {}).get("total_usage", 0)
    system_delta = cpu.get("system_cpu_usage", 0) - pre.get("system_cpu_usage", 0)
    online = cpu.get("online_cpus") or len(cpu.get("cpu_usage", {}).get("percpu_usage") or [1])
    if cpu_delta > 0 and system_delta > 0:
        return (cpu_delta / system_delta) * online * 100
    return 0.0


def _memory(stats: dict) -> tuple[int, int]:
    mem = stats.get("memory_stats", {})
    usage = mem.get("usage", 0)
    # subtract page cache like `docker stats` does, when the counter is present
    cache = mem.get("stats", {}).get("inactive_file") or mem.get("stats", {}).get("cache") or 0
    return max(usage - cache, 0), mem.get("limit", 0)


def _network_mb(stats: dict) -> float:
    networks = stats.get("networks") or {}
    total = sum(net.get("rx_bytes", 0) + net.get("tx_bytes", 0) for net in networks.values())
    return total / _MB


def _health(state: dict) -> str:
    return "unhealthy" if (state.get("Health") or {}).get("Status") == "unhealthy" else "healthy"


def _uptime(started_at: str | None) -> str:
    if not started_at or started_at.startswith("0001-01-01"):
        return "—"
    match = _TIMESTAMP.match(started_at)
    if not match:
        return "—"
    started = datetime.strptime(match.group(1), "%Y-%m-%dT%H:%M:%S").replace(tzinfo=UTC)
    delta = datetime.now(UTC) - started
    return f"{delta.days}d {delta.seconds // 3600}h"
