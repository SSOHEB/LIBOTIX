"""Run an inert supervisor foundation; target execution is unavailable."""

import os

from .config import SupervisorConfig
from .foundation import SupervisorFoundation


def main() -> None:
    SupervisorConfig.from_environment(os.environ)
    supervisor = SupervisorFoundation()
    try:
        supervisor.run()
    except KeyboardInterrupt:
        supervisor.stop()


if __name__ == "__main__":
    main()
