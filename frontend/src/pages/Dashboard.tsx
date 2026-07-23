import { useEffect, useMemo, useState } from "react";
import { api } from "../api/client";
import { DataState } from "../components/DataState";
import { MetricCard } from "../components/MetricCard";
import type { AnalyticsSummary, DashboardStats, FunnelStep, HealthResponse } from "../types";

function valueFrom(stats: DashboardStats | null, summary: AnalyticsSummary | null, keys: string[]) {
  for (const key of keys) {
    const value = stats?.[key] ?? summary?.[key];
    if (typeof value === "number" || typeof value === "string") {
      return value;
    }
  }
  return 0;
}

export function Dashboard() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null);
  const [funnel, setFunnel] = useState<FunnelStep[]>([]);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;

    async function load() {
      setLoading(true);
      setError(null);
      try {
        const [statsResult, summaryResult, funnelResult, healthResult] = await Promise.allSettled([
          api.dashboardStats(),
          api.analyticsSummary(),
          api.analyticsFunnel(),
          api.health(),
        ]);

        if (!mounted) {
          return;
        }

        if (statsResult.status === "fulfilled") {
          setStats(statsResult.value);
        }
        if (summaryResult.status === "fulfilled") {
          setSummary(summaryResult.value);
        }
        if (funnelResult.status === "fulfilled") {
          setFunnel(funnelResult.value);
        }
        if (healthResult.status === "fulfilled") {
          setHealth(healthResult.value);
        }

        const rejected = [statsResult, summaryResult, funnelResult].find(
          (result) => result.status === "rejected",
        );
        if (rejected?.status === "rejected") {
          setError(rejected.reason instanceof Error ? rejected.reason.message : "Dashboard unavailable");
        }
      } finally {
        if (mounted) {
          setLoading(false);
        }
      }
    }

    void load();
    return () => {
      mounted = false;
    };
  }, []);

  const maxFunnel = useMemo(
    () => Math.max(1, ...funnel.map((step) => Number(step.count) || 0)),
    [funnel],
  );

  return (
    <section className="page-stack">
      <div className="page-header">
        <div>
          <span className="eyebrow">Command center</span>
          <h1>Dashboard</h1>
          <p>Monitor hospital enrichment readiness and outreach funnel movement.</p>
        </div>
        <div className="health-pill">
          API {health?.status ?? (health?.ok ? "healthy" : "unknown")}
        </div>
      </div>

      <DataState loading={loading} error={error}>
        <div className="metric-grid">
          <MetricCard
            label="Hospitals"
            value={valueFrom(stats, summary, ["total_hospitals"])}
            detail="Profiles in SEPTR"
          />
          <MetricCard
            label="Identity verified"
            value={valueFrom(stats, summary, ["identity_verified", "verified_identity"])}
            detail="Ready for confident outreach"
            tone="slate"
          />
          <MetricCard
            label="Review queue"
            value={valueFrom(stats, summary, ["needs_review"])}
            detail="Identity decisions pending"
            tone="amber"
          />
          <MetricCard
            label="Active outreach"
            value={valueFrom(stats, summary, ["outreach_active", "active_pipeline"])}
            detail="Pipeline records moving"
            tone="teal"
          />
        </div>

        <div className="panel two-column">
          <div>
            <span className="eyebrow">Outreach funnel</span>
            <h2>Progress by stage</h2>
            <div className="funnel-list">
              {funnel.length ? (
                funnel.map((step) => (
                  <div className="funnel-row" key={step.stage}>
                    <div className="funnel-label">
                      <strong>{step.stage.replace(/_/g, " ")}</strong>
                      <span>{step.count.toLocaleString()} hospitals</span>
                    </div>
                    <div className="funnel-track" aria-hidden="true">
                      <div
                        className="funnel-bar"
                        style={{ width: `${Math.max(7, (step.count / maxFunnel) * 100)}%` }}
                      />
                    </div>
                  </div>
                ))
              ) : (
                <p className="muted">No funnel data is available yet.</p>
              )}
            </div>
          </div>

          <div className="insight-card">
            <span className="eyebrow">Operational focus</span>
            <h2>Today’s review posture</h2>
            <p>
              Prioritize hospitals with verified CMS data, incomplete identity enrichment, and
              discoverable quality or innovation contacts.
            </p>
            <ul className="check-list">
              <li>Validate official domains before outreach.</li>
              <li>Resolve needs_review identity candidates.</li>
              <li>Queue enrichment jobs for missing contact data.</li>
            </ul>
          </div>
        </div>
      </DataState>
    </section>
  );
}
