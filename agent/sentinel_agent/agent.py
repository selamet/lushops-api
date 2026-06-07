"""Main loop: run pending actions, then push real metrics and state.

Replaces the API's built-in simulator. Disable the simulator on the API
(`SIMULATOR_ENABLED=false`) so the two don't fight over the same containers.
"""

import logging
import time

from sentinel_agent.client import ApiClient
from sentinel_agent.config import Config
from sentinel_agent.docker_source import DockerSource

logger = logging.getLogger("sentinel.agent")


class Agent:
    def __init__(self, config: Config, api: ApiClient, docker_source: DockerSource) -> None:
        self._config = config
        self._api = api
        self._docker = docker_source

    def run_forever(self) -> None:
        logger.info("agent started — app=%s interval=%ss", self._config.app_id, self._config.interval)
        while True:
            try:
                self._cycle()
            except Exception:
                logger.exception("cycle failed")
            time.sleep(self._config.interval)

    def _cycle(self) -> None:
        for container in self._api.list_containers(self._config.app_id):
            self._execute_actions(container)
            self._push_state(container)

    def _execute_actions(self, container: dict) -> None:
        actions = self._api.list_pending_actions(container["id"])
        if not actions:
            return
        local = self._docker.get(container["name"])
        for action in actions:
            if local is None:
                logger.warning("action %s skipped: no docker container named %s", action["id"], container["name"])
                self._api.report_action(container["id"], action["id"], "failed")
                continue
            try:
                self._docker.run_action(local, action["action"])
                self._api.report_action(container["id"], action["id"], "success")
                logger.info("ran %s on %s", action["action"], container["name"])
            except Exception:
                logger.exception("action %s (%s) failed on %s", action["id"], action["action"], container["name"])
                self._api.report_action(container["id"], action["id"], "failed")

    def _push_state(self, container: dict) -> None:
        local = self._docker.get(container["name"])
        if local is None:
            logger.debug("no docker container named %s; skipping", container["name"])
            return
        update = self._docker.snapshot(local)
        self._api.update_container(container["id"], update)
        if self._docker.is_live(update):
            self._api.ingest_metric(container["id"], self._docker.metric_sample(update))
