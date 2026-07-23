"""CLI entrypoints for API server and worker."""

from __future__ import annotations

import argparse
import logging
import sys

import uvicorn

from septr.config import DEFAULT_CONFIG_DIR, load_yaml
from septr.jobs import JobQueue, Worker
from septr.profile.ingest import configure_logging
from septr.profile.store import SqliteHospitalProfileStore
from septr.runner import ModuleRunner


def _resolve(path_value: str):
    from pathlib import Path

    path = Path(path_value)
    if path.is_absolute():
        return path
    return (DEFAULT_CONFIG_DIR.parent / path).resolve()


def main(argv: list[str] | None = None) -> int:
    """Run SEPTR API or worker processes."""

    parser = argparse.ArgumentParser(prog="septr")
    sub = parser.add_subparsers(dest="command", required=True)

    serve = sub.add_parser("serve", help="Start FastAPI server")
    serve.add_argument("--host", default=None)
    serve.add_argument("--port", type=int, default=None)

    worker = sub.add_parser("worker", help="Start background job worker")
    worker.add_argument("--once", action="store_true", help="Process one job and exit")

    args = parser.parse_args(argv)
    configure_logging(logging.INFO)
    cfg = load_yaml(DEFAULT_CONFIG_DIR / "app.yaml")

    if args.command == "serve":
        host = args.host or cfg.get("api", {}).get("host", "0.0.0.0")
        port = args.port or int(cfg.get("api", {}).get("port", 8000))
        uvicorn.run("septr.api:app", host=host, port=port, reload=False)
        return 0

    if args.command == "worker":
        store = SqliteHospitalProfileStore(_resolve(cfg.get("database", {}).get("path", "../data/hospital_profiles.sqlite")))
        queue = JobQueue(_resolve(cfg.get("jobs", {}).get("database_path", "../data/jobs.sqlite")))
        runner = ModuleRunner(store)
        worker_obj = Worker(
            queue,
            runner,
            rate_limit_per_minute=int(cfg.get("jobs", {}).get("rate_limit_per_minute", 30)),
            poll_interval_seconds=float(cfg.get("jobs", {}).get("poll_interval_seconds", 2)),
        )
        if args.once:
            worker_obj.process_one()
            return 0
        worker_obj.run_forever()
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
