"""Outreach enrichment module with hospital pipeline tracking."""

from __future__ import annotations

import logging
import uuid
from typing import Any

from septr.config import load_yaml
from septr.enrichment import Eligibility, EnrichmentModule, ModuleContext
from septr.profile.enums import EnrichmentStatus
from septr.profile.models import EnrichmentResult, HospitalProfile, utc_now

logger = logging.getLogger(__name__)


class OutreachModule(EnrichmentModule):
    """Initialize and manage outreach/pipeline state for a hospital profile.

    Architecture Version 1.0 places outreach under ``outreach.*``. Hospital-level
    pipeline stages are stored additively in ``outreach.data.pipeline`` (Decision Log).
    """

    name = "outreach"
    version = "1.0.0"

    def __init__(self, config: dict[str, Any] | None = None, *, config_path: str | None = None) -> None:
        if config is None and config_path:
            config = load_yaml(config_path)
        self.config = config or {}

    def input_requirements(self) -> dict[str, list[str]]:
        return {"required": ["cms"], "optional": ["contacts"]}

    def eligibility(self, profile: HospitalProfile) -> Eligibility:
        pipeline = (profile.outreach.data or {}).get("pipeline")
        if pipeline and pipeline.get("stage"):
            return Eligibility.SKIP
        return Eligibility.ELIGIBLE

    def run(self, profile: HospitalProfile, context: ModuleContext) -> EnrichmentResult:
        cfg = {**self.config, **(context.config or {})}
        default_stage = str(cfg.get("pipeline", {}).get("default_stage", "New"))
        stages = list(cfg.get("pipeline", {}).get("stages", [default_stage]))
        existing = dict(profile.outreach.data or {})
        pipeline = dict(existing.get("pipeline") or {})
        if not pipeline.get("stage"):
            pipeline = {
                "stage": default_stage if default_stage in stages else stages[0],
                "emails": [],
                "calls": [],
                "notes": [],
                "meetings": [],
                "next_action": None,
                "next_action_at": None,
                "updated_at": utc_now().isoformat(),
            }
        data = {
            "sequences": existing.get("sequences") or [],
            "suppressions": existing.get("suppressions") or [],
            "pipeline": pipeline,
        }
        return EnrichmentResult(
            module=self.name,
            profile_id=profile.profile_id,
            status=EnrichmentStatus.VERIFIED,
            confidence=100,
            reason=f"Outreach pipeline initialized at stage={pipeline['stage']}",
            decision_log={"stages": stages, "initialized": True},
            data=data,
            writes=["outreach.*"],
        )


def set_pipeline_stage(data: dict[str, Any], stage: str, *, stages: list[str]) -> dict[str, Any]:
    """Return outreach data with updated pipeline stage."""

    if stage not in stages:
        raise ValueError(f"Invalid pipeline stage: {stage}")
    updated = dict(data or {})
    pipeline = dict(updated.get("pipeline") or {})
    pipeline["stage"] = stage
    pipeline["updated_at"] = utc_now().isoformat()
    updated["pipeline"] = pipeline
    updated.setdefault("sequences", [])
    updated.setdefault("suppressions", [])
    return updated


def add_pipeline_note(data: dict[str, Any], note: str, *, author: str = "system") -> dict[str, Any]:
    """Append a note to outreach.pipeline.notes."""

    updated = dict(data or {})
    pipeline = dict(updated.get("pipeline") or {})
    notes = list(pipeline.get("notes") or [])
    notes.append(
        {
            "id": f"n_{uuid.uuid4().hex[:10]}",
            "text": note,
            "author": author,
            "at": utc_now().isoformat(),
        }
    )
    pipeline["notes"] = notes
    pipeline["updated_at"] = utc_now().isoformat()
    updated["pipeline"] = pipeline
    updated.setdefault("sequences", [])
    updated.setdefault("suppressions", [])
    return updated


def add_pipeline_event(
    data: dict[str, Any],
    *,
    event_type: str,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Append email/call/meeting event to pipeline collections."""

    updated = dict(data or {})
    pipeline = dict(updated.get("pipeline") or {})
    key = {
        "email": "emails",
        "call": "calls",
        "meeting": "meetings",
    }.get(event_type)
    if not key:
        raise ValueError(f"Unsupported event_type: {event_type}")
    items = list(pipeline.get(key) or [])
    items.append({"id": f"e_{uuid.uuid4().hex[:10]}", "at": utc_now().isoformat(), **(payload or {})})
    pipeline[key] = items
    pipeline["updated_at"] = utc_now().isoformat()
    updated["pipeline"] = pipeline
    updated.setdefault("sequences", [])
    updated.setdefault("suppressions", [])
    return updated
