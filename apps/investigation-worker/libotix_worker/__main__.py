"""Run the inert worker foundation until interrupted."""

import os

from .config import WorkerConfig
from .lifecycle import WorkerLifecycle


def main() -> None:
    WorkerConfig.from_environment(os.environ)
    worker = WorkerLifecycle()
    try:
        worker.run()
    except KeyboardInterrupt:
        worker.stop()


if __name__ == "__main__":
    main()
