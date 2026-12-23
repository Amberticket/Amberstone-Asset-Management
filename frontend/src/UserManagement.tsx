import { useEffect, useState } from "react";
import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { apiFetch } from "./api";
type DirectoryUser = { id: string; name: string; email: string; job_title: string | null; access: string };
export default function UserManagement({ instance, account }: { instance: IPublicClientApplication; account: AccountInfo }) {
  const [users, setUsers] = useState<DirectoryUser[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    apiFetch<DirectoryUser[]>(instance, account, "/api/admin/users").then(rows => { if (active) setUsers(rows); }).catch((e: Error) => { if (active) setError(e.message); }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [instance, account]);
  return <section className="asset-list-panel">
    <div className="asset-list-heading"><div><h2>Microsoft 365 directory</h2><p>Active internal accounts retrieved directly from your Amberstone tenant.</p></div><span className="section-tag">{users.length} USERS</span></div>
    {loading ? <div className="table-message">Loading Microsoft 365 users…</div> : error ? <div className="table-message error-text">{error}</div> : <div className="table-scroll"><table className="asset-table"><thead><tr><th>NAME</th><th>EMAIL</th><th>JOB TITLE</th><th>PORTAL ACCESS</th></tr></thead><tbody>{users.map(person => <tr key={person.id}><td><b>{person.name}</b></td><td>{person.email}</td><td>{person.job_title || "—"}</td><td><span className={person.access === "Administrator" ? "status-pill status-active" : "status-pill"}>{person.access}</span></td></tr>)}</tbody></table></div>}
  </section>;
}