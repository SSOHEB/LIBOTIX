"""Fail-closed CLI entrypoint for LIBOTIX CT-02 Application API."""

from __future__ import annotations

import os
import sys

import uvicorn

from .app import create_app
from .config import APIConfig


def main() -> None:
    config = APIConfig.from_environment(os.environ)
    if config.mode == "disabled":
        print(
            "LIBOTIX CT-02 API is disabled (LIBOTIX_API_MODE=disabled); "
            "set local_control_plane configuration to serve HTTP routes.",
            file=sys.stderr,
        )
        return
    app = create_app(config)
    uvicorn.run(app, host=config.host, port=config.port, log_config=None)


if __name__ == "__main__":
    main()
