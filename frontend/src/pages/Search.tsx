import { type FormEvent, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { DataState } from "../components/DataState";
import { StatusBadge } from "../components/StatusBadge";
import type { HospitalProfile } from "../types";

export function Search() {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<HospitalProfile[]>([]);
  const [searched, setSearched] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    setError(null);
    setSearched(true);
    try {
      const response = await api.listHospitals({ q: query.trim(), page: 1, page_size: 25 });
      setResults(response.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Search unavailable");
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="page-stack">
      <div className="search-hero">
        <span className="eyebrow">Profile discovery</span>
        <h1>Search</h1>
        <p>Find hospitals by name, CMS facility ID, geography, or known website domain.</p>
        <form className="search-form" onSubmit={handleSearch}>
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search SEPTR hospitals"
          />
          <button type="submit">Search</button>
        </form>
      </div>

      <DataState
        loading={loading}
        error={error}
        empty={searched && !results.length}
        emptyMessage="No matching hospitals found."
      >
        {searched ? (
          <div className="result-list">
            {results.map((profile) => (
              <Link className="result-row" to={`/hospitals/${profile.profile_id}`} key={profile.profile_id}>
                <div>
                  <strong>{profile.cms.name}</strong>
                  <span>
                    {profile.cms.address?.city ?? "Unknown city"}, {profile.cms.address?.state ?? "Unknown state"}
                  </span>
                </div>
                <StatusBadge status={profile.identity?.status} />
              </Link>
            ))}
          </div>
        ) : (
          <div className="state-panel">Enter a search term to query hospital profiles.</div>
        )}
      </DataState>
    </section>
  );
}
