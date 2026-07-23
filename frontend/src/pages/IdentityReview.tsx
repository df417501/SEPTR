import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { DataState } from "../components/DataState";
import { StatusBadge } from "../components/StatusBadge";
import type { HospitalProfile } from "../types";

export function IdentityReview() {
  const [queue, setQueue] = useState<HospitalProfile[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;

    async function load() {
      setLoading(true);
      setError(null);
      try {
        const profiles = await api.identityReview();
        if (mounted) {
          setQueue(
            profiles.filter((profile) =>
              ["needs_review", "needs_enrichment"].includes(profile.identity?.status ?? ""),
            ),
          );
        }
      } catch (err) {
        if (mounted) {
          setError(err instanceof Error ? err.message : "Identity review queue unavailable");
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

  const counts = useMemo(
    () => ({
      needsReview: queue.filter((profile) => profile.identity?.status === "needs_review").length,
      needsEnrichment: queue.filter((profile) => profile.identity?.status === "needs_enrichment").length,
    }),
    [queue],
  );

  async function enqueueIdentityJob(profileId: string) {
    setMessage(null);
    await api.enqueueJob({ job_type: "identity_enrichment", profile_id: profileId });
    setMessage("Identity enrichment job enqueued.");
  }

  return (
    <section className="page-stack">
      <div className="page-header">
        <div>
          <span className="eyebrow">Review operations</span>
          <h1>Identity Review</h1>
          <p>Work through hospitals marked needs_review or needs_enrichment.</p>
        </div>
        <div className="summary-badges">
          <span>{counts.needsReview} needs review</span>
          <span>{counts.needsEnrichment} needs enrichment</span>
        </div>
      </div>

      {message ? <p className="success-message">{message}</p> : null}

      <DataState
        loading={loading}
        error={error}
        empty={!queue.length}
        emptyMessage="The identity review queue is clear."
      >
        <div className="review-grid">
          {queue.map((profile) => (
            <article className="review-card" key={profile.profile_id}>
              <div className="card-topline">
                <StatusBadge status={profile.identity?.status} />
                <span>{profile.identity?.confidence ?? "No"} confidence</span>
              </div>
              <h2>{profile.cms.name}</h2>
              <p>{profile.identity?.reason ?? "Review official domain and ownership evidence."}</p>
              <dl className="detail-list compact">
                <div>
                  <dt>Candidate domain</dt>
                  <dd>{profile.identity?.data.official_domain ?? "Missing"}</dd>
                </div>
                <div>
                  <dt>Homepage</dt>
                  <dd>{profile.identity?.data.homepage_url ?? "Missing"}</dd>
                </div>
                <div>
                  <dt>Health system</dt>
                  <dd>{profile.identity?.data.health_system_name ?? "Unknown"}</dd>
                </div>
              </dl>
              <div className="card-actions">
                <Link to={`/hospitals/${profile.profile_id}`}>Open detail</Link>
                <button type="button" onClick={() => void enqueueIdentityJob(profile.profile_id)}>
                  Enqueue enrichment
                </button>
              </div>
            </article>
          ))}
        </div>
      </DataState>
    </section>
  );
}
