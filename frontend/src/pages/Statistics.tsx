import { useEffect, useMemo, useState } from "react";
import { api } from "../api/client";
import { DataState } from "../components/DataState";
import { MetricCard } from "../components/MetricCard";
import type { AnalyticsSummary, FunnelStep } from "../types";

function formatKey(key: string) {
  return key.replace(/_/g, " ").replace(/\b\w/g, (char) => char.toUpperCase());
}

export function Statistics() {
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null);
  const [funnel, setFunnel] = useState<FunnelStep[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;

    async function load() {
      setLoading(true);
      setError(null);
      try {
        const [summaryResponse, funnelResponse] = await Promise.all([
          api.analyticsSummary(),
          api.analyticsFunnel(),
        ]);
        if (mounted) {
          setSummary(summaryResponse);
          setFunnel(funnelResponse);
        }
      } catch (err) {
        if (mounted) {
          setError(err instanceof Error ? err.message : "Statistics unavailable");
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

  const numericSummary = useMemo(
    () =>
      Object.entries(summary ?? {}).filter((entry): entry is [string, number] => typeof entry[1] === "number"),
    [summary],
  );

  const maxFunnel = useMemo(
    () => Math.max(1, ...funnel.map((step) => Number(step.count) || 0)),
    [funnel],
  );

  return (
    <section className="page-stack">
      <div className="page-header">
        <div>
          <span className="eyebrow">Analytics</span>
          <h1>Statistics</h1>
          <p>Measure profile coverage, enrichment quality, and outreach conversion.</p>
        </div>
      </div>

      <DataState loading={loading} error={error}>
        <div className="metric-grid">
          {numericSummary.slice(0, 8).map(([key, value], index) => (
            <MetricCard
              key={key}
              label={formatKey(key)}
              value={Number.isInteger(value) ? value.toLocaleString() : value.toFixed(2)}
              tone={index % 3 === 0 ? "teal" : index % 3 === 1 ? "slate" : "amber"}
            />
          ))}
        </div>

        <div className="panel">
          <span className="eyebrow">Funnel detail</span>
          <h2>Stage distribution</h2>
          <div className="stat-bars">
            {funnel.map((step) => (
              <div className="stat-row" key={step.stage}>
                <span>{formatKey(step.stage)}</span>
                <div className="funnel-track">
                  <div
                    className="funnel-bar"
                    style={{ width: `${Math.max(6, (step.count / maxFunnel) * 100)}%` }}
                  />
                </div>
                <strong>{step.count.toLocaleString()}</strong>
              </div>
            ))}
          </div>
          {!funnel.length ? <p className="muted">No funnel statistics have been returned.</p> : null}
        </div>
      </DataState>
    </section>
  );
}
