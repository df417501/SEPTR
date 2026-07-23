import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { DataState } from "../components/DataState";
import { StatusBadge } from "../components/StatusBadge";
import type { HospitalProfile, PersonContact } from "../types";

interface ContactRow {
  hospital: HospitalProfile;
  person: PersonContact;
}

export function Contacts() {
  const [hospitals, setHospitals] = useState<HospitalProfile[]>([]);
  const [roleFilter, setRoleFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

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
          setError(err instanceof Error ? err.message : "Contacts unavailable");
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

  const contacts = useMemo<ContactRow[]>(() => {
    return hospitals.flatMap((hospital) =>
      (hospital.contacts?.data.people ?? [])
        .filter((person) => !roleFilter || person.role_category === roleFilter)
        .map((person) => ({ hospital, person })),
    );
  }, [hospitals, roleFilter]);

  const roles = useMemo(
    () =>
      Array.from(
        new Set(
          hospitals.flatMap((hospital) =>
            (hospital.contacts?.data.people ?? [])
              .map((person) => person.role_category)
              .filter((role): role is string => Boolean(role)),
          ),
        ),
      ),
    [hospitals],
  );

  return (
    <section className="page-stack">
      <div className="page-header">
        <div>
          <span className="eyebrow">Relationship intelligence</span>
          <h1>Contacts</h1>
          <p>Review discovered contacts by hospital, role category, and verification status.</p>
        </div>
        <label className="compact-filter">
          Role
          <select value={roleFilter} onChange={(event) => setRoleFilter(event.target.value)}>
            <option value="">All roles</option>
            {roles.map((role) => (
              <option key={role} value={role}>
                {role.replace(/_/g, " ")}
              </option>
            ))}
          </select>
        </label>
      </div>

      <DataState
        loading={loading}
        error={error}
        empty={!contacts.length}
        emptyMessage="No contacts are available for the selected role."
      >
        <div className="contact-grid wide">
          {contacts.map(({ hospital, person }) => (
            <article className="contact-card" key={`${hospital.profile_id}-${person.person_id}`}>
              <div className="card-topline">
                <StatusBadge status={person.status} />
                <span>{person.confidence ?? 0}% confidence</span>
              </div>
              <h2>{person.full_name ?? "Unnamed contact"}</h2>
              <p>{person.title ?? person.role_category ?? "Role unavailable"}</p>
              <small>{person.email ?? person.phone ?? "No direct channel discovered"}</small>
              <Link to={`/hospitals/${hospital.profile_id}`}>{hospital.cms.name}</Link>
            </article>
          ))}
        </div>
      </DataState>
    </section>
  );
}
