"""Module runner: eligibility → run → apply enrichment via profile store."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Iterable

from septr.config import DEFAULT_CONFIG_DIR, load_yaml
from septr.enrichment import EnrichmentModule, ModuleContext
from septr.enrichment.contacts import ContactDiscoveryModule
from septr.enrichment.identity import IdentityModule
from septr.enrichment.outreach import OutreachModule
from septr.enrichment.site import SiteExplorerModule
from septr.profile.models import EnrichmentResult, HospitalProfile
from septr.profile.store import HospitalProfileStore

logger = logging.getLogger(__name__)


def build_default_modules(config_dir: str | Path | None = None) -> dict[str, EnrichmentModule]:
    """Construct the standard enrichment module set from YAML configs."""

    root = Path(config_dir) if config_dir else DEFAULT_CONFIG_DIR
    return {
        "identity": IdentityModule(load_yaml(root / "identity.yaml")),
        "site": SiteExplorerModule(load_yaml(root / "site.yaml")),
        "contacts": ContactDiscoveryModule(load_yaml(root / "contacts.yaml")),
        "outreach": OutreachModule(load_yaml(root / "outreach.yaml")),
    }


class ModuleRunner:
    """Runs enrichment modules against HospitalProfiles through the store."""

    def __init__(
        self,
        store: HospitalProfileStore,
        modules: dict[str, EnrichmentModule] | None = None,
        *,
        config_dir: str | Path | None = None,
    ) -> None:
        """Create a runner bound to a profile store."""

        self.store = store
        self.modules = modules or build_default_modules(config_dir)

    def run_module(self, profile_id: str, module_name: str, context: ModuleContext | None = None) -> EnrichmentResult:
        """Run one module for a profile and persist the EnrichmentResult."""

        if module_name not in self.modules:
            raise KeyError(f"Unknown module: {module_name}")
        profile = self.store.get(profile_id)
        module = self.modules[module_name]
        result = module.safe_run(profile, context or ModuleContext())
        # Always persist result except pure skip with identical payload? Persist for audit.
        return self.store.apply_enrichment(result)

    def run_pipeline(
        self,
        profile_id: str,
        module_names: Iterable[str] | None = None,
        context: ModuleContext | None = None,
    ) -> list[HospitalProfile]:
        """Run modules in dependency order for one profile."""

        order = list(module_names or ["identity", "site", "contacts", "outreach"])
        profiles: list[HospitalProfile] = []
        for name in order:
            updated = self.run_module(profile_id, name, context)
            profiles.append(updated)
            logger.info("Pipeline step done module=%s profile_id=%s status=%s", name, profile_id, updated.enrichment_block(name).status.value)
        return profiles
