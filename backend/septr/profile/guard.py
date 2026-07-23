"""Write-rule enforcement for HospitalProfile mutations.

Architecture Version 1.0 hard rules:
- Enrichment modules may write only their own namespace (+ updated_at / signals).
- Enrichment modules must never mutate cms.*.
"""

from __future__ import annotations

import copy
import logging
from typing import Any

from septr.profile.constants import ENRICHMENT_MODULES
from septr.profile.exceptions import CmsImmutabilityError, WriteScopeError
from septr.profile.models import EnrichmentResult, HospitalProfile

logger = logging.getLogger(__name__)


class RuleGuard:
    """Validates enrichment writes against Architecture Version 1.0 allowlists.

    The guard is the authoritative enforcement point for CMS immutability and
    per-module write scope. The store must call it before applying results.
    """

    def validate_enrichment_result(self, result: EnrichmentResult) -> None:
        """Validate that an EnrichmentResult declares a legal write scope.

        Args:
            result: Proposed enrichment result from a module.

        Raises:
            WriteScopeError: If the module or declared writes are illegal.
            CmsImmutabilityError: If declared writes target CMS fields.
        """

        if result.module not in ENRICHMENT_MODULES:
            raise WriteScopeError(f"Unknown enrichment module: {result.module}")

        if not result.writes:
            raise WriteScopeError(
                f"EnrichmentResult for module '{result.module}' must declare writes"
            )

        for path in result.writes:
            self._validate_write_path(module=result.module, path=path)

        logger.debug(
            "Validated enrichment write scope module=%s writes=%s",
            result.module,
            result.writes,
        )

    def assert_cms_unchanged(
        self,
        before: HospitalProfile,
        after: HospitalProfile,
    ) -> None:
        """Assert that CMS data was not modified between two profile snapshots.

        Args:
            before: Profile snapshot before an enrichment apply.
            after: Profile snapshot after an enrichment apply.

        Raises:
            CmsImmutabilityError: If any CMS field differs.
        """

        before_cms = before.cms.to_dict()
        after_cms = after.cms.to_dict()
        if before_cms != after_cms:
            logger.error(
                "CMS immutability violation profile_id=%s",
                before.profile_id,
            )
            raise CmsImmutabilityError(
                f"Enrichment attempted to modify cms.* on profile {before.profile_id}"
            )

    def apply_result(
        self,
        profile: HospitalProfile,
        result: EnrichmentResult,
    ) -> HospitalProfile:
        """Return a copy of ``profile`` with a validated enrichment result applied.

        Args:
            profile: Existing profile to update.
            result: Enrichment result to apply.

        Returns:
            A new HospitalProfile with only the target module block (and optional
            signals / updated_at) changed.

        Raises:
            WriteScopeError: If write scope is invalid.
            CmsImmutabilityError: If CMS data would change.
            ValueError: If result.profile_id does not match the profile.
        """

        if result.profile_id != profile.profile_id:
            raise ValueError(
                f"EnrichmentResult profile_id '{result.profile_id}' does not match "
                f"HospitalProfile '{profile.profile_id}'"
            )

        self.validate_enrichment_result(result)

        updated = HospitalProfile.from_dict(copy.deepcopy(profile.to_dict()))
        updated.set_enrichment_block(result.module, result.to_enrichment_block())
        if result.signals:
            updated.signals.extend(result.signals)

        self.assert_cms_unchanged(profile, updated)

        logger.info(
            "Applied enrichment module=%s profile_id=%s status=%s confidence=%s",
            result.module,
            result.profile_id,
            result.status.value,
            result.confidence,
        )
        return updated

    def _validate_write_path(self, *, module: str, path: str) -> None:
        """Validate a single declared write path.

        Args:
            module: Enrichment module name.
            path: Declared write path such as ``identity.*``.

        Raises:
            WriteScopeError: If the path is outside the module namespace.
            CmsImmutabilityError: If the path targets CMS data.
        """

        normalized = path.strip().lstrip("/")
        if not normalized:
            raise WriteScopeError("Write path must not be empty")

        root = normalized.split(".", 1)[0]
        if root == "cms":
            raise CmsImmutabilityError(
                f"Module '{module}' attempted to write CMS path '{path}'"
            )

        if root in {"updated_at", "signals"}:
            return

        if root != module:
            raise WriteScopeError(
                f"Module '{module}' may not write path '{path}' "
                f"(only '{module}.*', 'signals', or 'updated_at' are allowed)"
            )

        # Disallow writing sibling enrichment roots via creative paths.
        for other in ENRICHMENT_MODULES:
            if other == module:
                continue
            if normalized == other or normalized.startswith(f"{other}."):
                raise WriteScopeError(
                    f"Module '{module}' may not write sibling namespace path '{path}'"
                )

    def detect_illegal_cms_mutation(
        self,
        *,
        original_cms: dict[str, Any],
        candidate_document: dict[str, Any],
    ) -> None:
        """Detect CMS mutation inside a raw document payload.

        Args:
            original_cms: Previously stored CMS dictionary.
            candidate_document: Full profile document proposed for save.

        Raises:
            CmsImmutabilityError: If candidate CMS differs from original.
        """

        candidate_cms = candidate_document.get("cms")
        if candidate_cms != original_cms:
            raise CmsImmutabilityError("Proposed document mutates cms.*")
