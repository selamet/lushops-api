"""Entrypoint: `python -m sentinel_agent`."""

import logging

from sentinel_agent.agent import Agent
from sentinel_agent.client import ApiClient
from sentinel_agent.config import Config
from sentinel_agent.docker_source import DockerSource


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    config = Config.from_env()
    api = ApiClient(config.api_url, config.email, config.password, config.timeout)
    try:
        Agent(config, api, DockerSource()).run_forever()
    except KeyboardInterrupt:
        pass
    finally:
        api.close()


if __name__ == "__main__":
    main()
