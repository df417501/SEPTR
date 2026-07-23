import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { DataState } from "../components/DataState";
import { StatusBadge } from "../components/StatusBadge";
import type { HospitalProfile } from "../types";

const stages = ["not_started", "queued", "sent", "replied", "bounced", "do_not_contact"];

function stageFor(profile: HospitalProfile, overrides: Record<string, string> = {}) {
  if (overrides[profile.profile_id]) {
    return overrides[profile.profile_id];
  }
  const firstSequence = profile.outreach?.data.sequences?.[0];
  return firstSequence?.status ?? profile.outreach?.status ?? "not_started";
}

export function Pipeline() {
  const [hospitals, setHospitals] = useState<HospitalProfile[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [stageOverrides, setStageOverrides] = useState<Record<string, string>>({});

  useEffect(() => {
    let mounted = true;

    async function load() {
      setLoading(true);
      setError(null);
      try {
        const response = await api.listHospitals({ page: 1, page_size: 100 });
        if (mounted) {
          setHospitals(response.items);
        }
      } catch (err) {
        if (mounted) {
          setError(err instanceof Error ? err.message : "Pipeline unavailable");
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

  const grouped = useMemo(() => {
    return stages.reduce<Record<string, HospitalProfile[]>>((accumulator, stage) => {
      accumulator[stage] = hospitals.filter((profile) => stageFor(profile, stageOverrides) === stage);
      return accumulator;
    }, {});
  }, [hospitals, stageOverrides]);

  async function moveProfile(profileId: string, stage: string) {
    setMessage(null);
    await api.updateHospitalPipeline(profileId, { stage });
    setStageOverrides((current) => ({ ...current, [profileId]: stage }));
    setMessage("Pipeline stage updated.");
  }

  return (
    <section className="page-stack">
      <div className="page-header">
        <div>
          <span className="eyebrow">Outreach operations</span>
          <h1>Pipeline</h1>
          <p>Track hospitals through queued outreach, replies, bounces, and suppression states.</p>
        </div>
      </div>

      {message ? <p className="success-message">{message}</p> : null}

      <DataState
        loading={loading}
        error={error}
        empty={!hospitals.length}
        emptyMessage="No hospital pipeline records are available."
      >
        <div className="kanban">
          {stages.map((stage) => (
            <section className="kanban-column" key={stage}>
              <div className="kanban-heading">
                <StatusBadge status={stage} />
                <span>{grouped[stage]?.length ?? 0}</span>
              </div>
              <div className="kanban-stack">
                {(grouped[stage] ?? []).map((profile) => (
                  <article className="pipeline-card" key={profile.profile_id}>
                    <h2>{profile.cms.name}</h2>
                    <p>
                      {(profile.contacts?.data.people ?? []).length} contacts ·{" "}
                      {profile.identity?.data.official_domain ?? "domain pending"}
                    </p>
                    <Link to={`/hospitals/${profile.profile_id}`}>Open profile</Link>
                    <select
                      value={stageFor(profile, stageOverrides)}
                      onChange={(event) => void moveProfile(profile.profile_id, event.target.value)}
                    >
                      {stages.map((option) => (
                        <option key={option} value={option}>
                          {option.replace(/_/g, " ")}
                        </option>
                      ))}
                    </select>
                  </article>
                ))}
              </div>
            </section>
          ))}
        </div>
      </DataState>
    </section>
  );
}
