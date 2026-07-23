import { type FormEvent, useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client";
import { DataState } from "../components/DataState";
import { StatusBadge } from "../components/StatusBadge";
import type { HospitalProfile, PipelineRecord } from "../types";

type DetailTab = "overview" | "identity" | "site" | "contacts" | "pipeline";

const tabs: Array<{ id: DetailTab; label: string }> = [
  { id: "overview", label: "Overview" },
  { id: "identity", label: "Identity" },
  { id: "site", label: "Site" },
  { id: "contacts", label: "Contacts" },
  { id: "pipeline", label: "Pipeline / Notes" },
];

function formatAddress(profile: HospitalProfile) {
  const address = profile.cms.address;
  return [address?.street, address?.city, address?.state, address?.zip].filter(Boolean).join(", ");
}

export function HospitalDetail() {
  const { profileId } = useParams<{ profileId: string }>();
  const [profile, setProfile] = useState<HospitalProfile | null>(null);
  const [identity, setIdentity] = useState<HospitalProfile["identity"] | null>(null);
  const [contacts, setContacts] = useState<HospitalProfile["contacts"] | null>(null);
  const [pipelineRecords, setPipelineRecords] = useState<PipelineRecord[]>([]);
  const [activeTab, setActiveTab] = useState<DetailTab>("overview");
  const [pipelineStage, setPipelineStage] = useState("queued");
  const [note, setNote] = useState("");
  const [actionMessage, setActionMessage] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;

    async function load() {
      if (!profileId) {
        return;
      }
      setLoading(true);
      setError(null);
      try {
        const [profileResult, identityResult, contactsResult, pipelineResult] = await Promise.allSettled([
          api.getHospital(profileId),
          api.getHospitalIdentity(profileId),
          api.getHospitalContacts(profileId),
          api.getHospitalPipeline(profileId),
        ]);

        if (!mounted) {
          return;
        }

        if (profileResult.status === "fulfilled") {
          setProfile(profileResult.value);
        } else {
          throw profileResult.reason;
        }

        if (identityResult.status === "fulfilled") {
          setIdentity(identityResult.value ?? null);
        }
        if (contactsResult.status === "fulfilled") {
          const value = contactsResult.value as any;
          setContacts(value?.contacts ?? value ?? null);
        }
        if (pipelineResult.status === "fulfilled") {
          setPipelineRecords(api.normalizePipelineRecords(pipelineResult.value));
        }
      } catch (err) {
        if (mounted) {
          setError(err instanceof Error ? err.message : "Hospital profile unavailable");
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
  }, [profileId]);

  const identityBlock = identity ?? profile?.identity;
  const contactsBlock = contacts ?? profile?.contacts;
  const siteBlock = profile?.site;
  const outreachBlock = profile?.outreach;

  const sequences = useMemo(() => outreachBlock?.data.sequences ?? [], [outreachBlock]);

  async function handlePipelineUpdate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!profileId) {
      return;
    }
    setActionMessage(null);
    await api.updateHospitalPipeline(profileId, { stage: pipelineStage });
    setActionMessage(`Pipeline moved to ${pipelineStage.replace(/_/g, " ")}.`);
  }

  async function handleNoteSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!profileId || !note.trim()) {
      return;
    }
    setActionMessage(null);
    await api.addHospitalNote(profileId, { body: note.trim(), category: "operator_note" });
    setNote("");
    setActionMessage("Note saved to the hospital profile.");
  }

  return (
    <section className="page-stack">
      <div className="page-header">
        <div>
          <Link className="back-link" to="/hospitals">
            Back to hospitals
          </Link>
          <h1>{profile?.cms.name ?? "Hospital Detail"}</h1>
          <p>{profile ? formatAddress(profile) || "Address unavailable" : "Loading profile..."}</p>
        </div>
        <StatusBadge status={identityBlock?.status} />
      </div>

      <DataState loading={loading} error={error} empty={!profile}>
        <div className="tab-list" role="tablist" aria-label="Hospital detail sections">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              type="button"
              className={activeTab === tab.id ? "active" : ""}
              onClick={() => setActiveTab(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {activeTab === "overview" && profile ? (
          <div className="panel-grid">
            <article className="panel">
              <span className="eyebrow">CMS core</span>
              <h2>{profile.cms.name}</h2>
              <dl className="detail-list">
                <div>
                  <dt>Facility ID</dt>
                  <dd>{profile.cms.facility_id}</dd>
                </div>
                <div>
                  <dt>Hospital type</dt>
                  <dd>{profile.cms.hospital_type ?? "Unavailable"}</dd>
                </div>
                <div>
                  <dt>Ownership</dt>
                  <dd>{profile.cms.ownership_type ?? "Unavailable"}</dd>
                </div>
                <div>
                  <dt>Phone</dt>
                  <dd>{profile.cms.phone ?? "Unavailable"}</dd>
                </div>
                <div>
                  <dt>CMS rating</dt>
                  <dd>{profile.cms.overall_rating ?? "Unavailable"}</dd>
                </div>
              </dl>
            </article>
            <article className="panel">
              <span className="eyebrow">Enrichment status</span>
              <div className="status-stack">
                <div>
                  <span>Identity</span>
                  <StatusBadge status={identityBlock?.status} />
                </div>
                <div>
                  <span>Site</span>
                  <StatusBadge status={siteBlock?.status} />
                </div>
                <div>
                  <span>Contacts</span>
                  <StatusBadge status={contactsBlock?.status} />
                </div>
                <div>
                  <span>Pipeline</span>
                  <StatusBadge status={outreachBlock?.status} />
                </div>
              </div>
            </article>
          </div>
        ) : null}

        {activeTab === "identity" ? (
          <div className="panel-grid">
            <article className="panel">
              <span className="eyebrow">Identity</span>
              <h2>Digital identity decision</h2>
              <dl className="detail-list">
                <div>
                  <dt>Status</dt>
                  <dd>
                    <StatusBadge status={identityBlock?.status} />
                  </dd>
                </div>
                <div>
                  <dt>Official domain</dt>
                  <dd>{identityBlock?.data.official_domain ?? "Not confirmed"}</dd>
                </div>
                <div>
                  <dt>Homepage URL</dt>
                  <dd>{identityBlock?.data.homepage_url ?? "Not confirmed"}</dd>
                </div>
                <div>
                  <dt>Health system</dt>
                  <dd>{identityBlock?.data.health_system_name ?? "Independent or unknown"}</dd>
                </div>
                <div>
                  <dt>Confidence</dt>
                  <dd>{identityBlock?.confidence ?? "Unavailable"}</dd>
                </div>
                <div>
                  <dt>Reason</dt>
                  <dd>{identityBlock?.reason ?? "No decision reason recorded"}</dd>
                </div>
              </dl>
            </article>
            <article className="panel">
              <span className="eyebrow">Candidates</span>
              <pre className="json-panel">
                {JSON.stringify(identityBlock?.candidates ?? identityBlock?.decision_log ?? {}, null, 2)}
              </pre>
            </article>
          </div>
        ) : null}

        {activeTab === "site" ? (
          <div className="panel-grid">
            <article className="panel">
              <span className="eyebrow">Site map</span>
              <h2>{siteBlock?.data.base_domain ?? "No base domain"}</h2>
              <div className="chip-list">
                {Object.entries(siteBlock?.data.pages ?? {}).map(([label, url]) => (
                  <a key={label} className="chip" href={url ?? "#"} target="_blank" rel="noreferrer">
                    {label}
                  </a>
                ))}
              </div>
            </article>
            <article className="panel">
              <span className="eyebrow">Subdomains</span>
              <div className="record-list">
                {(siteBlock?.data.subdomains ?? []).map((subdomain) => (
                  <div className="record-row" key={subdomain.host}>
                    <strong>{subdomain.host}</strong>
                    <span>{subdomain.role ?? "Unclassified"}</span>
                  </div>
                ))}
                {!siteBlock?.data.subdomains?.length ? <p className="muted">No subdomains recorded.</p> : null}
              </div>
            </article>
          </div>
        ) : null}

        {activeTab === "contacts" ? (
          <div className="panel">
            <span className="eyebrow">Contacts</span>
            <h2>Discovered people</h2>
            <div className="contact-grid">
              {(contactsBlock?.data.people ?? []).map((person) => (
                <article className="contact-card" key={person.person_id}>
                  <StatusBadge status={person.status} />
                  <h3>{person.full_name ?? "Unnamed contact"}</h3>
                  <p>{person.title ?? person.role_category ?? "Role unavailable"}</p>
                  <small>{person.email ?? person.phone ?? "No direct channel"}</small>
                </article>
              ))}
            </div>
            {!contactsBlock?.data.people?.length ? <p className="muted">No people have been discovered.</p> : null}
          </div>
        ) : null}

        {activeTab === "pipeline" ? (
          <div className="panel-grid">
            <article className="panel">
              <span className="eyebrow">Pipeline</span>
              <h2>Sequences and stage</h2>
              <form className="inline-form" onSubmit={handlePipelineUpdate}>
                <select value={pipelineStage} onChange={(event) => setPipelineStage(event.target.value)}>
                  {["queued", "sent", "replied", "bounced", "do_not_contact"].map((stage) => (
                    <option key={stage} value={stage}>
                      {stage.replace(/_/g, " ")}
                    </option>
                  ))}
                </select>
                <button type="submit">Update stage</button>
              </form>
              <div className="record-list">
                {pipelineRecords.map((record) => (
                  <div className="record-row" key={`${record.profile_id}-${record.stage}`}>
                    <strong>{record.stage}</strong>
                    <span>{record.next_step ?? record.owner ?? "No next step"}</span>
                  </div>
                ))}
                {sequences.map((sequence) => (
                  <div className="record-row" key={sequence.sequence_id}>
                    <strong>{sequence.channel}</strong>
                    <span>{sequence.status}</span>
                  </div>
                ))}
                {!pipelineRecords.length && !sequences.length ? (
                  <p className="muted">No pipeline activity has been recorded.</p>
                ) : null}
              </div>
            </article>
            <article className="panel">
              <span className="eyebrow">Notes</span>
              <h2>Add an operator note</h2>
              <form className="note-form" onSubmit={handleNoteSubmit}>
                <textarea
                  value={note}
                  onChange={(event) => setNote(event.target.value)}
                  placeholder="Capture outreach context, reviewer decision, or follow-up timing."
                  rows={7}
                />
                <button type="submit">Save note</button>
              </form>
              {actionMessage ? <p className="success-message">{actionMessage}</p> : null}
            </article>
          </div>
        ) : null}
      </DataState>
    </section>
  );
}
