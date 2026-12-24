import { useMemo, useState } from "react";
import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { RefreshCw, Search } from "lucide-react";
import { useEmployeeDirectory } from "./employeeDirectory";

export default function UserManagement({ instance, account }: { instance: IPublicClientApplication; account: AccountInfo }) {
  const { employees: users, loading, error, refresh } = useEmployeeDirectory(instance, account);
  const [search, setSearch] = useState("");

  const filtered = useMemo(() => {
    const term = search.trim().toLowerCase();
    return term ? users.filter(person => [person.name, person.email, person.employee_id, person.job_title, person.department].some(value => value?.toLowerCase().includes(term))) : users;
  }, [users, search]);

  return <section className="asset-list-panel">
    <div className="asset-list-heading"><div><h2>Employee directory</h2><p>Active employees synced directly from Microsoft 365. Select an employee when assigning an asset.</p></div><div className="register-form-actions"><span className="section-tag">{users.length} EMPLOYEES</span><button className="secondary-button" type="button" onClick={() => void refresh().catch(() => undefined)} disabled={loading}><RefreshCw size={14}/>{loading ? "Refreshing…" : "Sync from Microsoft 365"}</button></div></div>
    <label className="register-search"><Search size={16}/><input value={search} onChange={event => setSearch(event.target.value)} placeholder="Search employee name, email or department" /></label>
    {loading ? <div className="table-message">Loading Microsoft 365 employees…</div> : error ? <div className="table-message error-text">{error}</div> : filtered.length === 0 ? <div className="table-message">No matching employees found.</div> : <div className="table-scroll"><table className="asset-table"><thead><tr><th>EMPLOYEE NAME</th><th>EMAIL</th><th>EMPLOYEE ID</th><th>JOB TITLE</th><th>DEPARTMENT</th></tr></thead><tbody>{filtered.map(person => <tr key={person.id}><td><b>{person.name}</b></td><td>{person.email}</td><td>{person.employee_id || "—"}</td><td>{person.job_title || "—"}</td><td>{person.department || "—"}</td></tr>)}</tbody></table></div>}
  </section>;
}
