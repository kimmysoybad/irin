"""Start Irin's API server (and its morning-brief scheduler).

    python -m irin

This is the backend container's entrypoint. It runs one uvicorn worker, so exactly one
scheduler runs. On the host, a `.env` file in the repository root is read first;
real environment variables win over it.
"""
from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

import uvicorn
from dotenv import load_dotenv

from .api import create_app
from .api.security import configure_logging
from .config import InfraConfig


def main() -> int:
    load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    configure_logging()
    infra = InfraConfig.from_env(os.environ)
    app = create_app(infra, os.environ)
    uvicorn.run(app, host=infra.api_host, port=infra.api_port, workers=1, log_config=None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
