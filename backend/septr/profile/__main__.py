"""Command-line entrypoint for CMS CSV ingest (Phase 1).

Usage examples are documented in backend/README.md.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from septr.profile.ingest import CmsIngestService, configure_logging
from septr.profile.store import SqliteHospitalProfileStore

logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser."""

    parser = argparse.ArgumentParser(
        prog="python -m septr.profile",
        description="SEPTR HospitalProfile Store — CMS ingest (Phase 1)",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    ingest_parser = subparsers.add_parser("ingest-cms", help="Import hospitals from a CMS CSV")
    ingest_parser.add_argument(
        "--csv",
        required=True,
        type=Path,
        help="Path to CMS hospitals CSV",
    )
    ingest_parser.add_argument(
        "--db",
        required=True,
        type=Path,
        help="Path to SQLite HospitalProfile database",
    )
    ingest_parser.add_argument(
        "--source",
        default=None,
        help="Optional cms.source label (defaults to CSV file name)",
    )
    ingest_parser.add_argument(
        "--skip-existing",
        action="store_true",
        help="Skip facility ids that already exist instead of updating CMS fields",
    )
    ingest_parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable DEBUG logging",
    )

    count_parser = subparsers.add_parser("count", help="Count stored HospitalProfiles")
    count_parser.add_argument("--db", required=True, type=Path, help="Path to SQLite database")

    get_parser = subparsers.add_parser("get", help="Print one HospitalProfile as JSON")
    get_parser.add_argument("--db", required=True, type=Path, help="Path to SQLite database")
    get_parser.add_argument("--profile-id", default=None, help="SEPTR profile_id")
    get_parser.add_argument("--facility-id", default=None, help="CMS facility_id")

    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the HospitalProfile store CLI.

    Args:
        argv: Optional argument list (defaults to sys.argv[1:]).

    Returns:
        Process exit code (0 on success).
    """

    parser = build_parser()
    args = parser.parse_args(argv)

    if getattr(args, "verbose", False):
        configure_logging(logging.DEBUG)
    else:
        configure_logging(logging.INFO)

    if args.command == "ingest-cms":
        store = SqliteHospitalProfileStore(args.db)
        service = CmsIngestService(store)
        report = service.ingest_csv(
            args.csv,
            source=args.source,
            update_existing=not args.skip_existing,
        )
        print(json.dumps(report.to_dict(), indent=2))
        return 1 if report.errors else 0

    if args.command == "count":
        store = SqliteHospitalProfileStore(args.db)
        print(store.count())
        return 0

    if args.command == "get":
        if not args.profile_id and not args.facility_id:
            parser.error("get requires --profile-id or --facility-id")
        store = SqliteHospitalProfileStore(args.db)
        if args.profile_id:
            profile = store.get(args.profile_id)
        else:
            profile = store.get_by_facility_id(args.facility_id)
        print(json.dumps(profile.to_dict(), indent=2))
        return 0

    parser.error(f"Unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
