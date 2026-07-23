import { useEffect, useState } from "react";
import { API_BASE_URL, api } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import type { HealthResponse } from "../types";

const APP_VERSION = "0.1.0";

const endpoints = [
  "GET /api/health",
  "GET /api/hospitals",
  "GET /api/hospitals/{profile_id}",
  "GET /api/identity/review",
  "GET /api/analytics/summary",
  "GET /api/analytics/funnel",
  "GET /api/stats/dashboard",
  "POST /api/jobs/enqueue",
];

export function Settings() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [jobMessage, setJobMessage] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;

    async function loadHealth() {
      try {
        const response = await api.health();
        if (mounted) {
          setHealth(response);
        }
      } catch (err) {
        if (mounted) {
          setHealthError(err instanceof Error ? err.message : "Health check unavailable");
        }
      }
    }

    void loadHealth();
    return () => {
      mounted = false;
    };
  }, []);

  async function enqueueDashboardRefresh() {
    setJobMessage(null);
    await api.enqueueJob({ job_type: "dashboard_refresh" });
    setJobMessage("Dashboard refresh job enqueued.");
  }

  return (
    <section className="page-stack">
      <div className="page-header">
        <div>
          <span className="eyebrow">Administration</span>
          <h1>Settings</h1>
          <p>Runtime configuration for the SEPTR Outreach Manager MVP.</p>
        </div>
      </div>

      <div className="panel-grid">
        <article className="panel">
          <span className="eyebrow">Runtime</span>
          <h2>Frontend configuration</h2>
          <dl className="detail-list">
            <div>
              <dt>API base URL</dt>
              <dd>{API_BASE_URL}</dd>
            </div>
            <div>
              <dt>Version</dt>
              <dd>{APP_VERSION}</dd>
            </div>
            <div>
              <dt>Authentication</dt>
              <dd>No authentication is enabled for this MVP.</dd>
            </div>
          </dl>
        </article>

        <article className="panel">
          <span className="eyebrow">API status</span>
          <h2>Health check</h2>
          <StatusBadge status={health?.status ?? (health?.ok ? "verified" : healthError ? "failed" : "unknown")} />
          <pre className="json-panel">{JSON.stringify(health ?? { error: healthError }, null, 2)}</pre>
        </article>
      </div>

      <div className="panel-grid">
        <article className="panel">
          <span className="eyebrow">Jobs</span>
          <h2>Queue maintenance work</h2>
          <p className="muted">
            Jobs are sent to the backend queue endpoint. The backend owns execution and validation.
          </p>
          <button type="button" onClick={() => void enqueueDashboardRefresh()}>
            Enqueue dashboard refresh
          </button>
          {jobMessage ? <p className="success-message">{jobMessage}</p> : null}
        </article>

        <article className="panel">
          <span className="eyebrow">REST contract</span>
          <h2>Configured endpoints</h2>
          <div className="endpoint-list">
            {endpoints.map((endpoint) => (
              <code key={endpoint}>{endpoint}</code>
            ))}
          </div>
        </article>
      </div>
    </section>
  );
}
