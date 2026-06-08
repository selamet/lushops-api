"""Entrypoint: `python -m lushops_agent`."""

import logging

from lushops_agent.agent import Agent
from lushops_agent.client import ApiClient
from lushops_agent.config import Config
from lushops_agent.docker_source import DockerSource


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
