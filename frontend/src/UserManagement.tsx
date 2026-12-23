import { useEffect, useMemo, useState } from "react";
import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { Search } from "lucide-react";
import { apiFetch } from "./api";

type DirectoryEmployee = { id: string; name: string; email: string; employee_id: string | null; job_title: string | null; department: string | null };

export default function UserManagement({ instance, account }: { instance: IPublicClientApplication; account: AccountInfo }) {
  const [users, setUsers] = useState<DirectoryEmployee[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");

  useEffect(() => {
    let active = true;
    apiFetch<DirectoryEmployee[]>(instance, account, "/api/admin/users")
      .then(rows => { if (active) setUsers(rows); })
      .catch((e: Error) => { if (active) setError(e.message); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [instance, account]);

  const filtered = useMemo(() => {
    const term = search.trim().toLowerCase();
    return term ? users.filter(person => [person.name, person.email, person.employee_id, person.job_title, person.department].some(value => value?.toLowerCase().includes(term))) : users;
  }, [users, search]);

  return <section className="asset-list-panel">
    <div className="asset-list-heading"><div><h2>Employee directory</h2><p>Active employees synced directly from Microsoft 365. Select an employee when assigning an asset.</p></div><span className="section-tag">{users.length} EMPLOYEES</span></div>
    <label className="register-search"><Search size={16}/><input value={search} onChange={event => setSearch(event.target.value)} placeholder="Search employee name, email or department" /></label>
    {loading ? <div className="table-message">Loading Microsoft 365 employees…</div> : error ? <div className="table-message error-text">{error}</div> : filtered.length === 0 ? <div className="table-message">No matching employees found.</div> : <div className="table-scroll"><table className="asset-table"><thead><tr><th>EMPLOYEE NAME</th><th>EMAIL</th><th>EMPLOYEE ID</th><th>JOB TITLE</th><th>DEPARTMENT</th></tr></thead><tbody>{filtered.map(person => <tr key={person.id}><td><b>{person.name}</b></td><td>{person.email}</td><td>{person.employee_id || "—"}</td><td>{person.job_title || "—"}</td><td>{person.department || "—"}</td></tr>)}</tbody></table></div>}
  </section>;
}
