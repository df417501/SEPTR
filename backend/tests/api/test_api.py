"""Outreach/pipeline and analytics/API tests."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from septr.analytics import AnalyticsService
from septr.api import create_app
from septr.enrichment import ModuleContext
from septr.enrichment.outreach import OutreachModule
from septr.jobs import JobQueue, Worker
from septr.profile.models import CmsAddress, CmsData, HospitalProfile
from septr.profile.store import SqliteHospitalProfileStore
from septr.runner import ModuleRunner


def test_outreach_initializes_pipeline(tmp_path) -> None:
    store = SqliteHospitalProfileStore(tmp_path / "p.sqlite")
    profile = HospitalProfile.create_from_cms(
        CmsData(facility_id="9", name="Demo", address=CmsAddress(city="A", state="GA"), source="t")
    )
    store.create(profile)
    module = OutreachModule({"pipeline": {"default_stage": "New", "stages": ["New", "Ready", "Won"]}})
    result = module.run(profile, ModuleContext())
    updated = store.apply_enrichment(result)
    assert updated.outreach.data["pipeline"]["stage"] == "New"


def test_analytics_summary(tmp_path) -> None:
    store = SqliteHospitalProfileStore(tmp_path / "p.sqlite")
    store.create(
        HospitalProfile.create_from_cms(
            CmsData(facility_id="1", name="A", address=CmsAddress(city="A", state="GA"), source="t")
        )
    )
    summary = AnalyticsService(store).summary()
    assert summary["hospital_count"] == 1


def test_api_health_and_list(tmp_path, monkeypatch) -> None:
    db = tmp_path / "profiles.sqlite"
    store = SqliteHospitalProfileStore(db)
    store.create(
        HospitalProfile.create_from_cms(
            CmsData(facility_id="100", name="Alpha Hospital", address=CmsAddress(city="Atlanta", state="GA"), source="t")
        )
    )

    import septr.api as api_mod

    api_mod.get_store.cache_clear()
    api_mod.get_queue.cache_clear()
    api_mod.get_runner.cache_clear()
    api_mod.get_analytics.cache_clear()
    api_mod.get_app_config.cache_clear()
    monkeypatch.setattr(api_mod, "get_store", lambda: store)
    monkeypatch.setattr(api_mod, "get_analytics", lambda: AnalyticsService(store))
    monkeypatch.setattr(api_mod, "get_queue", lambda: JobQueue(tmp_path / "jobs.sqlite"))
    monkeypatch.setattr(api_mod, "get_runner", lambda: ModuleRunner(store, modules={"outreach": OutreachModule({"pipeline": {"default_stage": "New", "stages": ["New", "Ready", "Won"]}})}))

    app = create_app()
    # Override dependencies explicitly
    app.dependency_overrides[api_mod.get_store] = lambda: store
    app.dependency_overrides[api_mod.get_analytics] = lambda: AnalyticsService(store)
    app.dependency_overrides[api_mod.get_queue] = lambda: JobQueue(tmp_path / "jobs.sqlite")

    client = TestClient(app)
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    listed = client.get("/api/hospitals?q=Alpha")
    assert listed.status_code == 200
    assert listed.json()["total"] >= 1
    detail = client.get("/api/hospitals/hp_100")
    assert detail.status_code == 200
    dash = client.get("/api/stats/dashboard")
    assert dash.status_code == 200


def test_job_queue_and_worker(tmp_path) -> None:
    store = SqliteHospitalProfileStore(tmp_path / "p.sqlite")
    profile = HospitalProfile.create_from_cms(
        CmsData(facility_id="7", name="Z", address=CmsAddress(city="A", state="GA"), source="t")
    )
    store.create(profile)
    queue = JobQueue(tmp_path / "jobs.sqlite")
    runner = ModuleRunner(store, modules={"outreach": OutreachModule({"pipeline": {"default_stage": "New", "stages": ["New"]}})})
    queue.enqueue("outreach", profile_id=profile.profile_id)
    worker = Worker(queue, runner, rate_limit_per_minute=1000)
    assert worker.process_one() is True
    updated = store.get(profile.profile_id)
    assert updated.outreach.data["pipeline"]["stage"] == "New"
