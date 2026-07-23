"""Constants for the HospitalProfile store."""

from __future__ import annotations

# Architecture Version 1.0 schema version stamped on every profile.
SCHEMA_VERSION: str = "1.0"

# Enrichment module namespaces defined by Architecture Version 1.0.
ENRICHMENT_MODULES: tuple[str, ...] = (
    "identity",
    "site",
    "contacts",
    "outreach",
)

# Prefix used to derive a deterministic SEPTR profile_id from CMS facility_id.
PROFILE_ID_PREFIX: str = "hp_"
