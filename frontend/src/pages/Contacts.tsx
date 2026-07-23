/** Hospital contact directory — grouped by hospital, then by role. */

import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { API_BASE_URL, api } from "../api/client";
import { DataState } from "../components/DataState";

type ContactPerson = {
  person_id: string;
  full_name?: string | null;
  title?: string | null;
  department?: string | null;
  priority?: number | null;
  email?: string | null;
  emails?: string[];
  phone?: string | null;
  source_url?: string | null;
  confidence?: number;
};

type HospitalContacts = {
  profile_id: string;
  facility_id: string;
  hospital_name: string;
  city?: string | null;
  state?: string | null;
  official_website?: string | null;
  contact_count: number;
  grouped_by_role: Record<string, ContactPerson[]>;
  people: ContactPerson[];
};

export function Contacts() {
  const [query, setQuery] = useState("");
  const [items, setItems] = useState<HospitalContacts[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const data = await api.listContactDirectory(query);
        if (!mounted) return;
        setItems(data.items);
        if (!selectedId && data.items.length > 0) {
          setSelectedId(data.items[0].profile_id);
        }
      } catch (err) {
        if (mounted) setError(err instanceof Error ? err.message : "Failed to load contacts");
      } finally {
        if (mounted) setLoading(false);
      }
    }
    void load();
    return () => {
      mounted = false;
    };
  }, [query]);

  const selected = useMemo(
    () => items.find((item) => item.profile_id === selectedId) ?? null,
    [items, selectedId],
  );

  const groupedEntries = useMemo(() => {
    if (!selected) return [];
    return Object.entries(selected.grouped_by_role || {}).sort(([a], [b]) => a.localeCompare(b));
  }, [selected]);

  return (
    <div className="page">
      <header className="page-header">
        <div>
          <p className="eyebrow">Contact directory</p>
          <h1>Hospital contacts</h1>
          <p className="lede">
            Contacts are grouped by hospital, then by role. Sepsis leadership is prioritized during
            discovery. Selecting a hospital shows every contact found for that facility only.
          </p>
        </div>
        <div className="header-actions">
          <a className="button secondary" href={`${API_BASE_URL}/api/export/contacts.csv`}>
            Export CSV
          </a>
          <a className="button" href={`${API_BASE_URL}/api/export/contacts.xlsx`}>
            Export Excel
          </a>
        </div>
      </header>

      <div className="toolbar">
        <input
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Search hospitals, names, titles, or emails"
          aria-label="Search contacts"
        />
      </div>

      <DataState loading={loading} error={error}>
        <div className="split-pane">
          <section className="panel list-panel">
            <h2>Hospitals</h2>
            <ul className="plain-list">
              {items.map((hospital) => (
                <li key={hospital.profile_id}>
                  <button
                    type="button"
                    className={`list-button${selectedId === hospital.profile_id ? " active" : ""}`}
                    onClick={() => setSelectedId(hospital.profile_id)}
                  >
                    <strong>{hospital.hospital_name}</strong>
                    <span>
                      {hospital.city}, {hospital.state} · {hospital.contact_count} contacts
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </section>

          <section className="panel detail-panel">
            {!selected ? (
              <p>Select a hospital to view its contacts.</p>
            ) : (
              <>
                <div className="detail-header">
                  <div>
                    <h2>{selected.hospital_name}</h2>
                    <p>
                      CMS {selected.facility_id}
                      {selected.official_website ? ` · ${selected.official_website}` : ""}
                    </p>
                  </div>
                  <Link className="button secondary" to={`/hospitals/${selected.profile_id}`}>
                    Open profile
                  </Link>
                </div>

                {groupedEntries.length === 0 ? (
                  <p>No contacts discovered for this hospital yet.</p>
                ) : (
                  groupedEntries.map(([role, people]) => (
                    <div key={role} className="role-group">
                      <h3>{role}</h3>
                      <div className="table-wrap">
                        <table>
                          <thead>
                            <tr>
                              <th>Name</th>
                              <th>Department</th>
                              <th>Priority</th>
                              <th>Email</th>
                              <th>Phone</th>
                              <th>Source</th>
                              <th>Confidence</th>
                            </tr>
                          </thead>
                          <tbody>
                            {people.map((person) => (
                              <tr key={person.person_id}>
                                <td>{person.full_name || "—"}</td>
                                <td>{person.department || "—"}</td>
                                <td>{person.priority ?? "—"}</td>
                                <td>
                                  {(person.emails && person.emails.length > 0
                                    ? person.emails
                                    : person.email
                                      ? [person.email]
                                      : []
                                  ).join(", ") || "—"}
                                </td>
                                <td>{person.phone || "—"}</td>
                                <td>
                                  {person.source_url ? (
                                    <a href={person.source_url} target="_blank" rel="noreferrer">
                                      Source
                                    </a>
                                  ) : (
                                    "—"
                                  )}
                                </td>
                                <td>{person.confidence ?? "—"}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  ))
                )}
              </>
            )}
          </section>
        </div>
      </DataState>
    </div>
  );
}
