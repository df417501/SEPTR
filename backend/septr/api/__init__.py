"""FastAPI application for SEPTR Outreach Manager."""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field

from septr.analytics import AnalyticsService
from septr.config import DEFAULT_CONFIG_DIR, load_yaml
from septr.enrichment.contacts import group_contacts_by_role
from septr.enrichment.outreach import (
    OutreachModule,
    add_pipeline_event,
    add_pipeline_note,
    set_pipeline_stage,
)
from septr.export import export_csv, export_xlsx
from septr.filters import HospitalFilterService
from septr.jobs import JobQueue, Worker
from septr.profile.enums import EnrichmentStatus
from septr.profile.exceptions import ProfileNotFoundError
from septr.profile.ingest import CmsIngestService
from septr.profile.models import EnrichmentResult, HospitalProfile, PersonContact
from septr.profile.store import SqliteHospitalProfileStore
from septr.runner import ModuleRunner
from septr.workflow import ContactListWorkflow

logger = logging.getLogger(__name__)


class PipelineUpdate(BaseModel):
    """Request body for pipeline stage updates."""

    stage: str
    next_action: str | None = None
    next_action_at: str | None = None


class NoteCreate(BaseModel):
    """Request body for adding a pipeline note."""

    text: str
    author: str = "operator"


class EventCreate(BaseModel):
    """Request body for email/call/meeting events."""

    event_type: str = Field(description="email | call | meeting")
    payload: dict[str, Any] = Field(default_factory=dict)


class JobEnqueue(BaseModel):
    """Request body for enqueueing a background job."""

    job_type: str
    profile_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    max_attempts: int = 3


class IngestRequest(BaseModel):
    """CMS ingest request."""

    csv_path: str
    source: str | None = None
    update_existing: bool = True


@lru_cache
def get_app_config() -> dict[str, Any]:
    """Load application YAML config."""

    return load_yaml(DEFAULT_CONFIG_DIR / "app.yaml")


def _resolve_path(path_value: str) -> Path:
    path = Path(path_value)
    if path.is_absolute():
        return path
    return (DEFAULT_CONFIG_DIR.parent / path).resolve()


@lru_cache
def get_store() -> SqliteHospitalProfileStore:
    """Shared HospitalProfile store instance."""

    cfg = get_app_config()
    db_path = _resolve_path(cfg.get("database", {}).get("path", "../data/hospital_profiles.sqlite"))
    return SqliteHospitalProfileStore(db_path)


@lru_cache
def get_queue() -> JobQueue:
    """Shared job queue instance."""

    cfg = get_app_config()
    db_path = _resolve_path(cfg.get("jobs", {}).get("database_path", "../data/jobs.sqlite"))
    return JobQueue(db_path)


@lru_cache
def get_runner() -> ModuleRunner:
    """Shared module runner."""

    return ModuleRunner(get_store())


@lru_cache
def get_analytics() -> AnalyticsService:
    """Shared analytics service."""

    return AnalyticsService(get_store())


class WorkflowRequest(BaseModel):
    """Run contact-list workflow for one or many hospitals."""

    profile_id: str | None = None
    limit: int | None = None
    force: bool = False


@lru_cache
def get_filters() -> HospitalFilterService:
    """Shared hospital filter service."""

    return HospitalFilterService(load_yaml(DEFAULT_CONFIG_DIR / "filters.yaml"))


def create_app() -> FastAPI:
    """Build the FastAPI application."""

    cfg = get_app_config()
    api_cfg = cfg.get("api", {})
    app = FastAPI(title="SEPTR Outreach Manager", version="1.0.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(api_cfg.get("cors_origins", ["*"])),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        """Liveness/health check."""

        store = get_store()
        return {
            "status": "ok",
            "version": "1.0.0",
            "architecture": "1.0",
            "hospital_count": store.count(),
        }

    @app.get("/api/hospitals")
    def list_hospitals(
        q: str | None = None,
        page: int = Query(1, ge=1),
        page_size: int = Query(25, ge=1, le=200),
        identity_status: str | None = None,
        pipeline_stage: str | None = None,
        store: SqliteHospitalProfileStore = Depends(get_store),
    ) -> dict[str, Any]:
        """Search/list hospital profiles with pagination and filters."""

        profiles = list(store.iter_profiles())
        if q:
            needle = q.lower()
            profiles = [
                p
                for p in profiles
                if needle in p.cms.name.lower()
                or needle in p.cms.facility_id.lower()
                or needle in (p.cms.address.city or "").lower()
                or needle in (p.cms.address.state or "").lower()
                or needle in ((p.identity.data or {}).get("official_domain") or "").lower()
            ]
        if identity_status:
            profiles = [p for p in profiles if p.identity.status.value == identity_status]
        if pipeline_stage:
            profiles = [
                p
                for p in profiles
                if ((p.outreach.data or {}).get("pipeline") or {}).get("stage") == pipeline_stage
            ]
        total = len(profiles)
        start = (page - 1) * page_size
        end = start + page_size
        items = [_hospital_summary(p) for p in profiles[start:end]]
        return {
            "items": items,
            "page": page,
            "page_size": page_size,
            "total": total,
            "pages": (total + page_size - 1) // page_size if page_size else 0,
        }

    @app.get("/api/hospitals/{profile_id}")
    def get_hospital(profile_id: str, store: SqliteHospitalProfileStore = Depends(get_store)) -> dict[str, Any]:
        """Return full hospital profile detail."""

        try:
            return store.get(profile_id).to_dict()
        except ProfileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/hospitals/{profile_id}/identity")
    def get_identity(profile_id: str, store: SqliteHospitalProfileStore = Depends(get_store)) -> dict[str, Any]:
        profile = _get_or_404(store, profile_id)
        return {
            "profile_id": profile.profile_id,
            "identity": profile.identity.to_dict(),
        }

    @app.get("/api/hospitals/{profile_id}/contacts")
    def get_contacts(profile_id: str, store: SqliteHospitalProfileStore = Depends(get_store)) -> dict[str, Any]:
        profile = _get_or_404(store, profile_id)
        people = [
            PersonContact.from_dict(item) if isinstance(item, dict) else item
            for item in (profile.contacts.data or {}).get("people") or []
        ]
        grouped = (profile.contacts.data or {}).get("grouped_by_role") or group_contacts_by_role(people)
        return {
            "profile_id": profile.profile_id,
            "facility_id": profile.cms.facility_id,
            "hospital_name": profile.cms.name,
            "official_website": (profile.identity.data or {}).get("homepage_url")
            or (profile.identity.data or {}).get("official_domain"),
            "status": profile.contacts.status.value,
            "confidence": profile.contacts.confidence,
            "people": [person.to_dict() for person in people],
            "grouped_by_role": grouped,
            "contacts": profile.contacts.to_dict(),
        }

    @app.get("/api/contacts")
    def list_all_contacts(
        q: str | None = None,
        store: SqliteHospitalProfileStore = Depends(get_store),
    ) -> dict[str, Any]:
        """Searchable contact directory grouped by hospital then role."""

        hospitals = []
        needle = (q or "").lower().strip()
        for profile in store.iter_profiles():
            people = [
                PersonContact.from_dict(item) if isinstance(item, dict) else item
                for item in (profile.contacts.data or {}).get("people") or []
            ]
            if needle:
                hospital_match = needle in profile.cms.name.lower() or needle in profile.cms.facility_id.lower()
                people = [
                    person
                    for person in people
                    if hospital_match
                    or needle in (person.full_name or "").lower()
                    or needle in (person.title or "").lower()
                    or any(needle in email for email in person.all_emails())
                ]
                if not people and not hospital_match:
                    continue
            if not people and needle:
                continue
            hospitals.append(
                {
                    "profile_id": profile.profile_id,
                    "facility_id": profile.cms.facility_id,
                    "hospital_name": profile.cms.name,
                    "city": profile.cms.address.city,
                    "state": profile.cms.address.state,
                    "official_website": (profile.identity.data or {}).get("homepage_url")
                    or (profile.identity.data or {}).get("official_domain"),
                    "contact_count": len(people),
                    "grouped_by_role": group_contacts_by_role(people),
                    "people": [person.to_dict() for person in people],
                }
            )
        return {"items": hospitals, "total": len(hospitals)}

    @app.get("/api/export/contacts.csv")
    def export_contacts_csv(store: SqliteHospitalProfileStore = Depends(get_store)) -> Response:
        payload = export_csv(store.iter_profiles())
        return Response(
            content=payload,
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=hospital_contacts.csv"},
        )

    @app.get("/api/export/contacts.xlsx")
    def export_contacts_xlsx(store: SqliteHospitalProfileStore = Depends(get_store)) -> Response:
        payload = export_xlsx(store.iter_profiles())
        return Response(
            content=payload,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=hospital_contacts.xlsx"},
        )

    @app.get("/api/filters/preview")
    def filters_preview(
        store: SqliteHospitalProfileStore = Depends(get_store),
        filters: HospitalFilterService = Depends(get_filters),
    ) -> dict[str, Any]:
        selected = []
        rejected = []
        for profile in store.iter_profiles():
            decision = filters.evaluate(profile)
            item = {
                "profile_id": profile.profile_id,
                "facility_id": profile.cms.facility_id,
                "name": profile.cms.name,
                "reasons": decision.reasons,
            }
            if decision.selected:
                selected.append(item)
            else:
                rejected.append(item)
        return {"selected_count": len(selected), "rejected_count": len(rejected), "selected": selected, "rejected": rejected}

    @app.post("/api/workflow/run")
    def run_workflow(
        body: WorkflowRequest,
        store: SqliteHospitalProfileStore = Depends(get_store),
        runner: ModuleRunner = Depends(get_runner),
        filters: HospitalFilterService = Depends(get_filters),
    ) -> dict[str, Any]:
        workflow = ContactListWorkflow(store, runner=runner, filters=filters)
        if body.profile_id:
            return {"results": [workflow.run_hospital(body.profile_id, force=body.force).to_dict()]}
        results = workflow.run_selected(limit=body.limit, force=body.force)
        return {"results": [item.to_dict() for item in results], "count": len(results)}

    @app.get("/api/hospitals/{profile_id}/pipeline")
    def get_pipeline(profile_id: str, store: SqliteHospitalProfileStore = Depends(get_store)) -> dict[str, Any]:
        profile = _get_or_404(store, profile_id)
        return {
            "profile_id": profile.profile_id,
            "pipeline": (profile.outreach.data or {}).get("pipeline") or {},
            "outreach": profile.outreach.to_dict(),
        }

    @app.patch("/api/hospitals/{profile_id}/pipeline")
    def patch_pipeline(
        profile_id: str,
        body: PipelineUpdate,
        store: SqliteHospitalProfileStore = Depends(get_store),
    ) -> dict[str, Any]:
        profile = _get_or_404(store, profile_id)
        stages = list(load_yaml(DEFAULT_CONFIG_DIR / "outreach.yaml").get("pipeline", {}).get("stages", []))
        try:
            data = set_pipeline_stage(profile.outreach.data, body.stage, stages=stages)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if body.next_action is not None:
            data["pipeline"]["next_action"] = body.next_action
        if body.next_action_at is not None:
            data["pipeline"]["next_action_at"] = body.next_action_at
        result = EnrichmentResult(
            module="outreach",
            profile_id=profile_id,
            status=EnrichmentStatus.VERIFIED,
            confidence=100,
            reason=f"Pipeline stage set to {body.stage}",
            decision_log={"source": "api.patch_pipeline"},
            data=data,
            writes=["outreach.*"],
        )
        updated = store.apply_enrichment(result)
        return {"profile_id": profile_id, "pipeline": updated.outreach.data.get("pipeline")}

    @app.post("/api/hospitals/{profile_id}/notes")
    def add_note(
        profile_id: str,
        body: NoteCreate,
        store: SqliteHospitalProfileStore = Depends(get_store),
    ) -> dict[str, Any]:
        from septr.enrichment import ModuleContext

        profile = _get_or_404(store, profile_id)
        if not (profile.outreach.data or {}).get("pipeline"):
            init = OutreachModule(load_yaml(DEFAULT_CONFIG_DIR / "outreach.yaml"))
            store.apply_enrichment(init.run(profile, ModuleContext()))
            profile = store.get(profile_id)
        data = add_pipeline_note(profile.outreach.data, body.text, author=body.author)
        result = EnrichmentResult(
            module="outreach",
            profile_id=profile_id,
            status=EnrichmentStatus.VERIFIED,
            confidence=100,
            reason="Note added",
            decision_log={"source": "api.add_note"},
            data=data,
            writes=["outreach.*"],
        )
        updated = store.apply_enrichment(result)
        return {"profile_id": profile_id, "pipeline": updated.outreach.data.get("pipeline")}

    @app.post("/api/hospitals/{profile_id}/events")
    def add_event(
        profile_id: str,
        body: EventCreate,
        store: SqliteHospitalProfileStore = Depends(get_store),
    ) -> dict[str, Any]:
        profile = _get_or_404(store, profile_id)
        try:
            data = add_pipeline_event(profile.outreach.data, event_type=body.event_type, payload=body.payload)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        result = EnrichmentResult(
            module="outreach",
            profile_id=profile_id,
            status=EnrichmentStatus.VERIFIED,
            confidence=100,
            reason=f"Event recorded: {body.event_type}",
            decision_log={"source": "api.add_event"},
            data=data,
            writes=["outreach.*"],
        )
        updated = store.apply_enrichment(result)
        return {"profile_id": profile_id, "pipeline": updated.outreach.data.get("pipeline")}

    @app.get("/api/identity/review")
    def identity_review(store: SqliteHospitalProfileStore = Depends(get_store)) -> dict[str, Any]:
        needs_review = store.list_by_enrichment_status("identity", EnrichmentStatus.NEEDS_REVIEW)
        needs_enrichment = store.list_by_enrichment_status("identity", EnrichmentStatus.NEEDS_ENRICHMENT)
        return {
            "needs_review": [_hospital_summary(p) for p in needs_review],
            "needs_enrichment": [_hospital_summary(p) for p in needs_enrichment],
        }

    @app.get("/api/analytics/summary")
    def analytics_summary(analytics: AnalyticsService = Depends(get_analytics)) -> dict[str, Any]:
        return analytics.summary()

    @app.get("/api/analytics/funnel")
    def analytics_funnel(analytics: AnalyticsService = Depends(get_analytics)) -> dict[str, Any]:
        return analytics.funnel()

    @app.get("/api/stats/dashboard")
    def stats_dashboard(analytics: AnalyticsService = Depends(get_analytics)) -> dict[str, Any]:
        return analytics.dashboard()

    @app.post("/api/jobs/enqueue")
    def enqueue_job(body: JobEnqueue, queue: JobQueue = Depends(get_queue)) -> dict[str, Any]:
        job = queue.enqueue(
            body.job_type,
            profile_id=body.profile_id,
            payload=body.payload,
            max_attempts=body.max_attempts,
        )
        return job.to_dict()

    @app.get("/api/jobs")
    def list_jobs(
        status: str | None = None,
        queue: JobQueue = Depends(get_queue),
    ) -> dict[str, Any]:
        return {"items": [j.to_dict() for j in queue.list_jobs(status=status)]}

    @app.post("/api/jobs/process-one")
    def process_one_job(
        queue: JobQueue = Depends(get_queue),
        runner: ModuleRunner = Depends(get_runner),
    ) -> dict[str, Any]:
        """Synchronously process one queued job (useful for MVP/dev)."""

        cfg = get_app_config().get("jobs", {})
        worker = Worker(
            queue,
            runner,
            rate_limit_per_minute=int(cfg.get("rate_limit_per_minute", 30)),
        )
        ran = worker.process_one()
        return {"processed": ran}

    @app.post("/api/ingest/cms")
    def ingest_cms(body: IngestRequest, store: SqliteHospitalProfileStore = Depends(get_store)) -> dict[str, Any]:
        service = CmsIngestService(store)
        report = service.ingest_csv(body.csv_path, source=body.source, update_existing=body.update_existing)
        return report.to_dict()

    @app.post("/api/hospitals/{profile_id}/run/{module_name}")
    def run_module(
        profile_id: str,
        module_name: str,
        runner: ModuleRunner = Depends(get_runner),
    ) -> dict[str, Any]:
        try:
            updated = runner.run_module(profile_id, module_name)
        except ProfileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except KeyError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return updated.to_dict()

    return app


def _get_or_404(store: SqliteHospitalProfileStore, profile_id: str) -> HospitalProfile:
    try:
        return store.get(profile_id)
    except ProfileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


def _hospital_summary(profile: HospitalProfile) -> dict[str, Any]:
    pipeline = (profile.outreach.data or {}).get("pipeline") or {}
    return {
        "profile_id": profile.profile_id,
        "facility_id": profile.cms.facility_id,
        "name": profile.cms.name,
        "city": profile.cms.address.city,
        "state": profile.cms.address.state,
        "identity_status": profile.identity.status.value,
        "identity_confidence": profile.identity.confidence,
        "official_domain": (profile.identity.data or {}).get("official_domain"),
        "contact_count": len((profile.contacts.data or {}).get("people") or []),
        "pipeline_stage": pipeline.get("stage"),
        "updated_at": profile.updated_at.isoformat() if profile.updated_at else None,
    }


app = create_app()
