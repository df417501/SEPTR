"""Configurable CMS hospital selection filters (SEP-1 and related rules)."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from septr.config import load_yaml
from septr.profile.models import HospitalProfile

logger = logging.getLogger(__name__)


@dataclass
class FilterDecision:
    """Outcome of evaluating a hospital against selection filters."""

    selected: bool
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"selected": self.selected, "reasons": list(self.reasons)}


class HospitalFilterService:
    """Apply YAML-configured selection rules to HospitalProfiles."""

    def __init__(self, config: dict[str, Any] | None = None, *, config_path: str | None = None) -> None:
        """Create a filter service.

        Args:
            config: filters.yaml contents.
            config_path: Optional path to filters.yaml.
        """

        if config is None and config_path:
            config = load_yaml(config_path)
        self.config = config or {}

    def evaluate(self, profile: HospitalProfile) -> FilterDecision:
        """Return whether a hospital should be included for enrichment."""

        if not self.config.get("enabled", True):
            return FilterDecision(selected=True, reasons=["filters_disabled"])

        rules = self.config.get("rules", {})
        reasons: list[str] = []

        if not self._sep1_ok(profile, rules.get("sep1", {}), reasons):
            return FilterDecision(selected=False, reasons=reasons)
        if not self._states_ok(profile, rules.get("states", {}), reasons):
            return FilterDecision(selected=False, reasons=reasons)
        if not self._hospital_types_ok(profile, rules.get("hospital_types", {}), reasons):
            return FilterDecision(selected=False, reasons=reasons)
        if not self._rating_ok(profile, rules.get("overall_rating", {}), reasons):
            return FilterDecision(selected=False, reasons=reasons)
        if not self._facility_ids_ok(profile, rules.get("facility_ids", {}), reasons):
            return FilterDecision(selected=False, reasons=reasons)

        if not reasons:
            reasons.append("matched_all_enabled_rules")
        return FilterDecision(selected=True, reasons=reasons)

    def select(self, profiles: list[HospitalProfile]) -> list[HospitalProfile]:
        """Filter a list of profiles down to selected hospitals."""

        selected = []
        for profile in profiles:
            decision = self.evaluate(profile)
            if decision.selected:
                selected.append(profile)
            else:
                logger.info(
                    "Hospital filtered out facility_id=%s reasons=%s",
                    profile.cms.facility_id,
                    decision.reasons,
                )
        return selected

    def _sep1_ok(self, profile: HospitalProfile, rule: dict[str, Any], reasons: list[str]) -> bool:
        if not rule.get("enabled", False):
            return True
        raw = profile.cms.raw or {}
        value = None
        for column in rule.get("column_names", []):
            if column in raw and str(raw[column]).strip() != "":
                try:
                    value = float(str(raw[column]).replace("%", "").strip())
                except ValueError:
                    value = None
                break
        if value is None:
            include_missing = bool(rule.get("include_when_missing", True))
            reasons.append("sep1_missing_included" if include_missing else "sep1_missing_excluded")
            return include_missing
        max_score = rule.get("max_score")
        min_score = rule.get("min_score")
        if max_score is not None and value > float(max_score):
            reasons.append(f"sep1_above_max:{value}>{max_score}")
            return False
        if min_score is not None and value < float(min_score):
            reasons.append(f"sep1_below_min:{value}<{min_score}")
            return False
        reasons.append(f"sep1_ok:{value}")
        return True

    def _states_ok(self, profile: HospitalProfile, rule: dict[str, Any], reasons: list[str]) -> bool:
        if not rule.get("enabled", False):
            return True
        include = {str(item).upper() for item in rule.get("include") or []}
        state = (profile.cms.address.state or "").upper()
        if include and state not in include:
            reasons.append(f"state_excluded:{state}")
            return False
        reasons.append(f"state_ok:{state}")
        return True

    def _hospital_types_ok(self, profile: HospitalProfile, rule: dict[str, Any], reasons: list[str]) -> bool:
        if not rule.get("enabled", False):
            return True
        include = {str(item).lower() for item in rule.get("include") or []}
        hospital_type = (profile.cms.hospital_type or "").lower()
        if include and hospital_type not in include:
            reasons.append(f"hospital_type_excluded:{hospital_type}")
            return False
        reasons.append("hospital_type_ok")
        return True

    def _rating_ok(self, profile: HospitalProfile, rule: dict[str, Any], reasons: list[str]) -> bool:
        if not rule.get("enabled", False):
            return True
        rating = profile.cms.overall_rating
        if rating is None:
            reasons.append("rating_missing_included")
            return True
        max_rating = rule.get("max_rating")
        min_rating = rule.get("min_rating")
        if max_rating is not None and rating > float(max_rating):
            reasons.append(f"rating_above_max:{rating}")
            return False
        if min_rating is not None and rating < float(min_rating):
            reasons.append(f"rating_below_min:{rating}")
            return False
        reasons.append(f"rating_ok:{rating}")
        return True

    def _facility_ids_ok(self, profile: HospitalProfile, rule: dict[str, Any], reasons: list[str]) -> bool:
        if not rule.get("enabled", False):
            return True
        include = {str(item) for item in rule.get("include") or []}
        if include and profile.cms.facility_id not in include:
            reasons.append("facility_id_not_in_allowlist")
            return False
        reasons.append("facility_id_ok")
        return True
