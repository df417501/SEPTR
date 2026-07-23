import { type FormEvent, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { DataState } from "../components/DataState";
import { StatusBadge } from "../components/StatusBadge";
import type { EnrichmentStatus, HospitalListResponse, PipelineStage } from "../types";

const identityStatuses: Array<EnrichmentStatus | ""> = [
  "",
  "not_started",
  "in_progress",
  "verified",
  "needs_enrichment",
  "needs_review",
  "failed",
];

const pipelineStages: Array<PipelineStage | ""> = [
  "",
  "not_started",
  "queued",
  "sent",
  "replied",
  "bounced",
  "do_not_contact",
];

function addressLine(profile: HospitalListResponse["items"][number]) {
  const address = profile.cms.address;
  return [address?.city, address?.state].filter(Boolean).join(", ") || "Location unavailable";
}

export function HospitalList() {
  const [query, setQuery] = useState("");
  const [submittedQuery, setSubmittedQuery] = useState("");
  const [identityStatus, setIdentityStatus] = useState<EnrichmentStatus | "">("");
  const [pipelineStage, setPipelineStage] = useState<PipelineStage | "">("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<HospitalListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;

    async function load() {
      setLoading(true);
      setError(null);
      try {
        const response = await api.listHospitals({
          q: submittedQuery,
          page,
          page_size: 20,
          identity_status: identityStatus,
          pipeline_stage: pipelineStage,
        });
        if (mounted) {
          setData(response);
        }
      } catch (err) {
        if (mounted) {
          setError(err instanceof Error ? err.message : "Hospital list unavailable");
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
  }, [submittedQuery, identityStatus, pipelineStage, page]);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPage(1);
    setSubmittedQuery(query.trim());
  }

  const totalPages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <section className="page-stack">
      <div className="page-header">
        <div>
          <span className="eyebrow">Hospital directory</span>
          <h1>Hospital List</h1>
          <p>Search and filter CMS-backed profiles by enrichment and outreach status.</p>
        </div>
      </div>

      <form className="filter-bar" onSubmit={handleSubmit}>
        <label>
          <span>Search</span>
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Hospital, city, facility ID, or domain"
          />
        </label>
        <label>
          <span>Identity</span>
          <select
            value={identityStatus}
            onChange={(event) => {
              setPage(1);
              setIdentityStatus(event.target.value as EnrichmentStatus | "");
            }}
          >
            {identityStatuses.map((status) => (
              <option key={status || "all"} value={status}>
                {status ? status.replace(/_/g, " ") : "All statuses"}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span>Pipeline</span>
          <select
            value={pipelineStage}
            onChange={(event) => {
              setPage(1);
              setPipelineStage(event.target.value as PipelineStage | "");
            }}
          >
            {pipelineStages.map((stage) => (
              <option key={stage || "all"} value={stage}>
                {stage ? stage.replace(/_/g, " ") : "All stages"}
              </option>
            ))}
          </select>
        </label>
        <button type="submit">Apply</button>
      </form>

      <DataState
        loading={loading}
        error={error}
        empty={!data?.items.length}
        emptyMessage="No hospitals match the current filters."
      >
        <div className="table-card">
          <table>
            <thead>
              <tr>
                <th>Hospital</th>
                <th>Location</th>
                <th>Identity</th>
                <th>Contacts</th>
                <th>Pipeline</th>
                <th>Updated</th>
              </tr>
            </thead>
            <tbody>
              {data?.items.map((profile) => (
                <tr key={profile.profile_id}>
                  <td>
                    <Link className="strong-link" to={`/hospitals/${profile.profile_id}`}>
                      {profile.cms.name}
                    </Link>
                    <small>{profile.cms.facility_id}</small>
                  </td>
                  <td>{addressLine(profile)}</td>
                  <td>
                    <StatusBadge status={profile.identity?.status} />
                  </td>
                  <td>
                    <StatusBadge status={profile.contacts?.status} />
                  </td>
                  <td>
                    <StatusBadge status={profile.outreach?.status} />
                  </td>
                  <td>{profile.updated_at ? new Date(profile.updated_at).toLocaleDateString() : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="pagination">
          <span>
            Page {page} of {totalPages} · {data?.total.toLocaleString() ?? 0} hospitals
          </span>
          <div>
            <button type="button" disabled={page <= 1} onClick={() => setPage((value) => value - 1)}>
              Previous
            </button>
            <button
              type="button"
              disabled={page >= totalPages}
              onClick={() => setPage((value) => value + 1)}
            >
              Next
            </button>
          </div>
        </div>
      </DataState>
    </section>
  );
}
