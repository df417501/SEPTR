"""HospitalProfile store package (Architecture Version 1.0, Phase 1).

This package provides:
- Typed HospitalProfile models matching docs/03_DATABASE_SCHEMA.md
- RuleGuard enforcing CMS immutability and module write scopes
- SQLite-backed HospitalProfileStore for load/save/query
- CmsIngestService for CMS CSV → HospitalProfile creation

Enrichment modules (identity, site, contacts, outreach) are intentionally
not implemented here. The store exposes ``apply_enrichment`` so future
modules can write without modifying the store.
"""

from septr.profile.constants import ENRICHMENT_MODULES, SCHEMA_VERSION
from septr.profile.enums import (
    ContactPersonStatus,
    EnrichmentStatus,
    OwnershipType,
    OutreachChannel,
    OutreachSequenceStatus,
    RoleCategory,
)
from septr.profile.exceptions import (
    CmsImmutabilityError,
    DuplicateFacilityError,
    IngestError,
    ProfileNotFoundError,
    ProfileStoreError,
    WriteScopeError,
)
from septr.profile.guard import RuleGuard
from septr.profile.ingest import CmsColumnMap, CmsIngestService, IngestReport
from septr.profile.models import (
    CmsAddress,
    CmsData,
    ContactsData,
    EnrichmentBlock,
    EnrichmentResult,
    HospitalProfile,
    IdentityData,
    OutreachData,
    OutreachSequence,
    PersonContact,
    Signal,
    SiteData,
    SiteSubdomain,
    empty_enrichment_block,
)
from septr.profile.store import HospitalProfileStore, SqliteHospitalProfileStore

__all__ = [
    "SCHEMA_VERSION",
    "ENRICHMENT_MODULES",
    "EnrichmentStatus",
    "OwnershipType",
    "RoleCategory",
    "ContactPersonStatus",
    "OutreachChannel",
    "OutreachSequenceStatus",
    "CmsImmutabilityError",
    "WriteScopeError",
    "ProfileNotFoundError",
    "DuplicateFacilityError",
    "ProfileStoreError",
    "IngestError",
    "CmsAddress",
    "CmsData",
    "IdentityData",
    "SiteSubdomain",
    "SiteData",
    "PersonContact",
    "ContactsData",
    "OutreachSequence",
    "OutreachData",
    "EnrichmentBlock",
    "Signal",
    "HospitalProfile",
    "EnrichmentResult",
    "empty_enrichment_block",
    "RuleGuard",
    "HospitalProfileStore",
    "SqliteHospitalProfileStore",
    "CmsColumnMap",
    "CmsIngestService",
    "IngestReport",
]
