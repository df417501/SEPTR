"""CMS CSV ingest into HospitalProfile records.

This is the only sanctioned writer of ``cms.*`` fields. Re-ingest updates CMS
data while preserving existing enrichment namespaces.
"""

from __future__ import annotations

import csv
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

from septr.profile.exceptions import IngestError, ProfileNotFoundError
from septr.profile.models import CmsAddress, CmsData, HospitalProfile, utc_now
from septr.profile.store import HospitalProfileStore

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CmsColumnMap:
    """Explicit mapping from CMS CSV column names to HospitalProfile CMS fields.

    Architecture requires verified CMS fields; column names vary by extract.
    This map makes the binding explicit rather than guessed at runtime.
    """

    facility_id: str = "facility_id"
    name: str = "name"
    street: str = "address"
    city: str = "city"
    state: str = "state"
    zip: str = "zip"
    phone: str = "phone"
    ownership_type: str = "ownership_type"
    hospital_type: str = "hospital_type"
    overall_rating: str = "overall_rating"

    def required_columns(self) -> tuple[str, ...]:
        """Return CSV columns that must be present for ingest."""

        return (self.facility_id, self.name)


@dataclass
class IngestReport:
    """Summary of a CMS CSV ingest run."""

    source: str
    created: int = 0
    updated: int = 0
    skipped: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def processed(self) -> int:
        """Return created + updated + skipped counts."""

        return self.created + self.updated + self.skipped

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable summary."""

        return {
            "source": self.source,
            "created": self.created,
            "updated": self.updated,
            "skipped": self.skipped,
            "processed": self.processed,
            "errors": list(self.errors),
        }


class CmsIngestService:
    """Import hospitals from a CMS CSV into the HospitalProfile store.

    Responsibilities:
    - Read CSV rows using an explicit column map
    - Create HospitalProfile records with empty enrichment namespaces
    - On re-ingest, refresh ``cms.*`` only and preserve enrichments
    """

    def __init__(
        self,
        store: HospitalProfileStore,
        *,
        column_map: CmsColumnMap | None = None,
    ) -> None:
        """Create an ingest service.

        Args:
            store: HospitalProfile store used for create/update.
            column_map: Optional CSV column mapping; defaults to Architecture
                field names used by mock-data fixtures.
        """

        self.store = store
        self.column_map = column_map or CmsColumnMap()

    def ingest_csv(
        self,
        csv_path: str | Path,
        *,
        source: str | None = None,
        update_existing: bool = True,
    ) -> IngestReport:
        """Ingest hospitals from a CMS CSV file.

        Args:
            csv_path: Path to the CMS CSV.
            source: Source label stored on ``cms.source`` (defaults to file name).
            update_existing: When True, refresh CMS fields for existing profiles.
                When False, skip existing facility ids.

        Returns:
            An IngestReport summarizing the run.

        Raises:
            IngestError: If the file is missing or required columns are absent.
        """

        path = Path(csv_path)
        if not path.is_file():
            raise IngestError(f"CMS CSV not found: {path}")

        source_label = source or path.name
        report = IngestReport(source=source_label)
        logger.info("Starting CMS ingest path=%s source=%s", path, source_label)

        with path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames is None:
                raise IngestError(f"CMS CSV has no header row: {path}")
            self._validate_headers(reader.fieldnames)

            for index, row in enumerate(reader, start=2):
                try:
                    action = self._ingest_row(row, source_label=source_label, update_existing=update_existing)
                except Exception as exc:  # noqa: BLE001 - collect row errors into report
                    message = f"row {index}: {exc}"
                    report.errors.append(message)
                    report.skipped += 1
                    logger.exception("CMS ingest row failed index=%s", index)
                    continue

                if action == "created":
                    report.created += 1
                elif action == "updated":
                    report.updated += 1
                else:
                    report.skipped += 1

        logger.info(
            "Finished CMS ingest source=%s created=%s updated=%s skipped=%s errors=%s",
            source_label,
            report.created,
            report.updated,
            report.skipped,
            len(report.errors),
        )
        return report

    def build_cms_data(self, row: Mapping[str, str | None], *, source: str) -> CmsData:
        """Map a CSV row into verified CmsData.

        Args:
            row: CSV row mapping.
            source: Source label for ``cms.source``.

        Returns:
            CmsData ready for profile creation/update.

        Raises:
            IngestError: If required fields are missing.
        """

        facility_id = self._cell(row, self.column_map.facility_id)
        name = self._cell(row, self.column_map.name)
        if not facility_id:
            raise IngestError("Missing required facility_id")
        if not name:
            raise IngestError("Missing required name")

        rating_raw = self._cell(row, self.column_map.overall_rating)
        overall_rating: float | None
        if rating_raw is None or rating_raw == "":
            overall_rating = None
        else:
            try:
                overall_rating = float(rating_raw)
            except ValueError as exc:
                raise IngestError(f"Invalid overall_rating: {rating_raw}") from exc

        raw = {key: (value if value is not None else "") for key, value in row.items()}
        return CmsData(
            facility_id=facility_id,
            name=name,
            address=CmsAddress(
                street=self._cell(row, self.column_map.street),
                city=self._cell(row, self.column_map.city),
                state=self._cell(row, self.column_map.state),
                zip=self._cell(row, self.column_map.zip),
            ),
            phone=self._cell(row, self.column_map.phone) or None,
            ownership_type=self._cell(row, self.column_map.ownership_type) or None,
            hospital_type=self._cell(row, self.column_map.hospital_type) or None,
            overall_rating=overall_rating,
            raw=raw,
            ingested_at=utc_now(),
            source=source,
        )

    def _ingest_row(
        self,
        row: Mapping[str, str | None],
        *,
        source_label: str,
        update_existing: bool,
    ) -> str:
        """Ingest a single CSV row.

        Returns:
            One of ``created``, ``updated``, or ``skipped``.
        """

        cms = self.build_cms_data(row, source=source_label)
        if self.store.exists_facility_id(cms.facility_id):
            if not update_existing:
                logger.debug("Skipping existing facility_id=%s", cms.facility_id)
                return "skipped"
            existing = self.store.get_by_facility_id(cms.facility_id)
            carrier = HospitalProfile.create_from_cms(cms)
            # Preserve profile_id identity; create_from_cms is deterministic.
            if carrier.profile_id != existing.profile_id:
                raise IngestError(
                    f"Derived profile_id mismatch for facility_id={cms.facility_id}"
                )
            self.store.update_cms(existing.profile_id, carrier)
            return "updated"

        profile = HospitalProfile.create_from_cms(cms)
        self.store.create(profile)
        return "created"

    def _validate_headers(self, fieldnames: list[str]) -> None:
        """Ensure required columns exist in the CSV header."""

        present = {name.strip() for name in fieldnames if name is not None}
        missing = [column for column in self.column_map.required_columns() if column not in present]
        if missing:
            raise IngestError(f"CMS CSV missing required columns: {', '.join(missing)}")

    @staticmethod
    def _cell(row: Mapping[str, str | None], column: str) -> str | None:
        """Read a CSV cell and normalize blank strings to None/stripped text."""

        if column not in row:
            return None
        value = row.get(column)
        if value is None:
            return None
        stripped = str(value).strip()
        return stripped if stripped != "" else None


def configure_logging(level: int = logging.INFO) -> None:
    """Configure basic logging for CLI ingest runs.

    Args:
        level: Logging level (default INFO).
    """

    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
