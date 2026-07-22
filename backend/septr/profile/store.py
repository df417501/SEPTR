"""HospitalProfile persistence (Architecture Version 1.0, Phase 1).

Physical storage choice: SQLite with one JSON document per profile, plus
indexed columns for Architecture query helpers. See Decision Log.
"""

from __future__ import annotations

import json
import logging
import sqlite3
from pathlib import Path
from typing import Iterable, Protocol, runtime_checkable

from septr.profile.enums import EnrichmentStatus
from septr.profile.exceptions import (
    DuplicateFacilityError,
    ProfileNotFoundError,
    ProfileStoreError,
)
from septr.profile.guard import RuleGuard
from septr.profile.models import (
    EnrichmentResult,
    HospitalProfile,
    datetime_to_iso,
    utc_now,
)

logger = logging.getLogger(__name__)


@runtime_checkable
class HospitalProfileStore(Protocol):
    """Persistence interface for HospitalProfile aggregates."""

    def get(self, profile_id: str) -> HospitalProfile:
        """Load a profile by SEPTR profile_id."""

    def get_by_facility_id(self, facility_id: str) -> HospitalProfile:
        """Load a profile by CMS facility_id."""

    def exists(self, profile_id: str) -> bool:
        """Return True if a profile_id exists."""

    def exists_facility_id(self, facility_id: str) -> bool:
        """Return True if a CMS facility_id exists."""

    def save(self, profile: HospitalProfile) -> HospitalProfile:
        """Persist a full profile document (insert or replace)."""

    def create(self, profile: HospitalProfile) -> HospitalProfile:
        """Insert a new profile; fail if facility_id already exists."""

    def list_profile_ids(self) -> list[str]:
        """Return all profile ids ordered by profile_id."""

    def list_by_enrichment_status(
        self,
        module: str,
        status: EnrichmentStatus | str,
    ) -> list[HospitalProfile]:
        """Return profiles whose enrichment module has the given status."""

    def count(self) -> int:
        """Return the number of stored profiles."""

    def apply_enrichment(self, result: EnrichmentResult) -> HospitalProfile:
        """Apply a validated EnrichmentResult and persist the profile."""

    def update_cms(self, profile_id: str, profile: HospitalProfile) -> HospitalProfile:
        """Ingest-only path to refresh CMS fields while preserving enrichments."""


class SqliteHospitalProfileStore:
    """SQLite-backed HospitalProfile store.

    Each profile is stored as a JSON document. Indexed columns support unique
    ``profile_id`` / ``facility_id`` constraints and operational queries
    without loading every document.
    """

    def __init__(
        self,
        database_path: str | Path,
        *,
        guard: RuleGuard | None = None,
    ) -> None:
        """Initialize the store and ensure the schema exists.

        Args:
            database_path: Filesystem path to the SQLite database file.
            guard: Optional RuleGuard instance; a default is created if omitted.
        """

        self.database_path = Path(database_path)
        self.guard = guard or RuleGuard()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize_schema()
        logger.info("Opened HospitalProfile store at %s", self.database_path)

    def _connect(self) -> sqlite3.Connection:
        """Open a SQLite connection with foreign keys and row factory."""

        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON;")
        return connection

    def _initialize_schema(self) -> None:
        """Create the profiles table and indexes if they do not exist."""

        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS profiles (
                    profile_id TEXT PRIMARY KEY,
                    facility_id TEXT NOT NULL UNIQUE,
                    schema_version TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    identity_status TEXT NOT NULL,
                    site_status TEXT NOT NULL,
                    contacts_status TEXT NOT NULL,
                    outreach_status TEXT NOT NULL,
                    official_domain TEXT,
                    document TEXT NOT NULL
                );
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_profiles_updated_at "
                "ON profiles(updated_at);"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_profiles_identity_status "
                "ON profiles(identity_status);"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_profiles_official_domain "
                "ON profiles(official_domain);"
            )
            connection.commit()

    def get(self, profile_id: str) -> HospitalProfile:
        """Load a profile by SEPTR profile_id.

        Args:
            profile_id: Stable SEPTR identifier.

        Returns:
            The HospitalProfile document.

        Raises:
            ProfileNotFoundError: If no row exists for the id.
        """

        with self._connect() as connection:
            row = connection.execute(
                "SELECT document FROM profiles WHERE profile_id = ?",
                (profile_id,),
            ).fetchone()
        if row is None:
            raise ProfileNotFoundError(f"Profile not found: {profile_id}")
        return HospitalProfile.from_dict(json.loads(row["document"]))

    def get_by_facility_id(self, facility_id: str) -> HospitalProfile:
        """Load a profile by CMS facility_id.

        Args:
            facility_id: CMS facility identifier.

        Returns:
            The HospitalProfile document.

        Raises:
            ProfileNotFoundError: If no row exists for the facility id.
        """

        with self._connect() as connection:
            row = connection.execute(
                "SELECT document FROM profiles WHERE facility_id = ?",
                (facility_id,),
            ).fetchone()
        if row is None:
            raise ProfileNotFoundError(f"Profile not found for facility_id: {facility_id}")
        return HospitalProfile.from_dict(json.loads(row["document"]))

    def exists(self, profile_id: str) -> bool:
        """Return True if a profile_id exists."""

        with self._connect() as connection:
            row = connection.execute(
                "SELECT 1 FROM profiles WHERE profile_id = ? LIMIT 1",
                (profile_id,),
            ).fetchone()
        return row is not None

    def exists_facility_id(self, facility_id: str) -> bool:
        """Return True if a CMS facility_id exists."""

        with self._connect() as connection:
            row = connection.execute(
                "SELECT 1 FROM profiles WHERE facility_id = ? LIMIT 1",
                (facility_id,),
            ).fetchone()
        return row is not None

    def save(self, profile: HospitalProfile) -> HospitalProfile:
        """Persist a full profile document (insert or replace).

        This method trusts the caller to uphold CMS immutability when replacing
        an existing row. Enrichment modules must use ``apply_enrichment``;
        CMS refresh must use ``update_cms``.

        Args:
            profile: Profile aggregate to persist.

        Returns:
            The saved profile.
        """

        self._upsert(profile, replace_allowed=True)
        logger.debug("Saved profile_id=%s facility_id=%s", profile.profile_id, profile.cms.facility_id)
        return profile

    def create(self, profile: HospitalProfile) -> HospitalProfile:
        """Insert a new profile; fail if facility_id already exists.

        Args:
            profile: New profile aggregate.

        Returns:
            The created profile.

        Raises:
            DuplicateFacilityError: If facility_id is already stored.
        """

        if self.exists_facility_id(profile.cms.facility_id):
            raise DuplicateFacilityError(
                f"Facility already exists: {profile.cms.facility_id}"
            )
        self._upsert(profile, replace_allowed=False)
        logger.info(
            "Created profile_id=%s facility_id=%s",
            profile.profile_id,
            profile.cms.facility_id,
        )
        return profile

    def list_profile_ids(self) -> list[str]:
        """Return all profile ids ordered by profile_id."""

        with self._connect() as connection:
            rows = connection.execute(
                "SELECT profile_id FROM profiles ORDER BY profile_id"
            ).fetchall()
        return [row["profile_id"] for row in rows]

    def list_by_enrichment_status(
        self,
        module: str,
        status: EnrichmentStatus | str,
    ) -> list[HospitalProfile]:
        """Return profiles whose enrichment module has the given status.

        Args:
            module: One of identity/site/contacts/outreach.
            status: Enrichment status value or enum.

        Returns:
            Matching profiles ordered by profile_id.

        Raises:
            ProfileStoreError: If the module name is unsupported.
        """

        column = {
            "identity": "identity_status",
            "site": "site_status",
            "contacts": "contacts_status",
            "outreach": "outreach_status",
        }.get(module)
        if column is None:
            raise ProfileStoreError(f"Unsupported enrichment module for query: {module}")

        status_value = status.value if isinstance(status, EnrichmentStatus) else str(status)
        with self._connect() as connection:
            rows = connection.execute(
                f"SELECT document FROM profiles WHERE {column} = ? ORDER BY profile_id",
                (status_value,),
            ).fetchall()
        return [HospitalProfile.from_dict(json.loads(row["document"])) for row in rows]

    def count(self) -> int:
        """Return the number of stored profiles."""

        with self._connect() as connection:
            row = connection.execute("SELECT COUNT(*) AS n FROM profiles").fetchone()
        return int(row["n"])

    def apply_enrichment(self, result: EnrichmentResult) -> HospitalProfile:
        """Apply a validated EnrichmentResult and persist the profile.

        Args:
            result: Enrichment result from a future module.

        Returns:
            The updated, persisted HospitalProfile.

        Raises:
            ProfileNotFoundError: If the target profile does not exist.
            WriteScopeError / CmsImmutabilityError: If the result is illegal.
        """

        current = self.get(result.profile_id)
        updated = self.guard.apply_result(current, result)
        updated.updated_at = utc_now()
        self._upsert(updated, replace_allowed=True)
        logger.info(
            "Persisted enrichment module=%s profile_id=%s status=%s",
            result.module,
            result.profile_id,
            result.status.value,
        )
        return updated

    def update_cms(self, profile_id: str, profile: HospitalProfile) -> HospitalProfile:
        """Ingest-only path to refresh CMS fields while preserving enrichments.

        Enrichment blocks and signals on the stored profile are preserved.
        Only ``cms``, ``schema_version``, and ``updated_at`` are replaced from
        the provided profile (``created_at`` is preserved).

        Args:
            profile_id: Existing profile id to update.
            profile: Profile carrying the new CMS payload (typically from ingest).

        Returns:
            The updated, persisted HospitalProfile.

        Raises:
            ProfileNotFoundError: If the profile does not exist.
            ProfileStoreError: If facility_id would change.
        """

        existing = self.get(profile_id)
        if existing.cms.facility_id != profile.cms.facility_id:
            raise ProfileStoreError(
                "CMS ingest cannot change facility_id on an existing profile"
            )

        merged = HospitalProfile.from_dict(existing.to_dict())
        merged.cms = profile.cms
        merged.schema_version = profile.schema_version
        merged.updated_at = utc_now()
        # Preserve created_at and enrichment namespaces from existing.
        self._upsert(merged, replace_allowed=True)
        logger.info(
            "Updated CMS fields profile_id=%s facility_id=%s",
            merged.profile_id,
            merged.cms.facility_id,
        )
        return merged

    def iter_profiles(self) -> Iterable[HospitalProfile]:
        """Iterate all profiles ordered by profile_id.

        Yields:
            HospitalProfile documents.
        """

        with self._connect() as connection:
            rows = connection.execute(
                "SELECT document FROM profiles ORDER BY profile_id"
            ).fetchall()
        for row in rows:
            yield HospitalProfile.from_dict(json.loads(row["document"]))

    def _upsert(self, profile: HospitalProfile, *, replace_allowed: bool) -> None:
        """Insert or replace a profile row from the aggregate document.

        Args:
            profile: Profile to persist.
            replace_allowed: When False, refuse to overwrite an existing profile_id.
        """

        document = profile.to_dict()
        official_domain = None
        identity_data = document.get("identity", {}).get("data") or {}
        if isinstance(identity_data, dict):
            official_domain = identity_data.get("official_domain")

        params = (
            profile.profile_id,
            profile.cms.facility_id,
            profile.schema_version,
            datetime_to_iso(profile.updated_at),
            profile.identity.status.value,
            profile.site.status.value,
            profile.contacts.status.value,
            profile.outreach.status.value,
            official_domain,
            json.dumps(document, sort_keys=True),
        )

        with self._connect() as connection:
            if not replace_allowed:
                existing = connection.execute(
                    "SELECT 1 FROM profiles WHERE profile_id = ? LIMIT 1",
                    (profile.profile_id,),
                ).fetchone()
                if existing is not None:
                    raise DuplicateFacilityError(
                        f"Profile already exists: {profile.profile_id}"
                    )
                connection.execute(
                    """
                    INSERT INTO profiles (
                        profile_id, facility_id, schema_version, updated_at,
                        identity_status, site_status, contacts_status, outreach_status,
                        official_domain, document
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    params,
                )
            else:
                connection.execute(
                    """
                    INSERT INTO profiles (
                        profile_id, facility_id, schema_version, updated_at,
                        identity_status, site_status, contacts_status, outreach_status,
                        official_domain, document
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(profile_id) DO UPDATE SET
                        facility_id=excluded.facility_id,
                        schema_version=excluded.schema_version,
                        updated_at=excluded.updated_at,
                        identity_status=excluded.identity_status,
                        site_status=excluded.site_status,
                        contacts_status=excluded.contacts_status,
                        outreach_status=excluded.outreach_status,
                        official_domain=excluded.official_domain,
                        document=excluded.document
                    """,
                    params,
                )
            connection.commit()
