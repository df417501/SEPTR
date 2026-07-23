"""Exceptions raised by the HospitalProfile store and ingest paths."""

from __future__ import annotations


class ProfileStoreError(Exception):
    """Base error for HospitalProfile store failures."""


class ProfileNotFoundError(ProfileStoreError):
    """Raised when a requested HospitalProfile does not exist."""


class DuplicateFacilityError(ProfileStoreError):
    """Raised when creating a profile for an existing CMS facility_id."""


class WriteScopeError(ProfileStoreError):
    """Raised when an enrichment write targets a disallowed path."""


class CmsImmutabilityError(WriteScopeError):
    """Raised when an enrichment attempt would mutate verified CMS data."""


class IngestError(ProfileStoreError):
    """Raised when CMS CSV ingest fails validation or I/O."""
