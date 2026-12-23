import { useEffect, useState } from "react";
import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { apiFetch } from "./api";

export type DirectoryEmployee = {
  id: string;
  name: string;
  email: string;
  employee_id: string | null;
  job_title: string | null;
  department: string | null;
};

export default function EmployeePicker({ instance, account, value, onChange }: {
  instance: IPublicClientApplication;
  account: AccountInfo;
  value: string;
  onChange: (employee: DirectoryEmployee | null) => void;
}) {
  const [employees, setEmployees] = useState<DirectoryEmployee[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    apiFetch<DirectoryEmployee[]>(instance, account, "/api/admin/users")
      .then(rows => { if (active) setEmployees(rows); })
      .catch((e: Error) => { if (active) setError(e.message); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [instance, account]);

  return <label>Employee name
    <select required value={value} disabled={loading || Boolean(error)} onChange={event => onChange(employees.find(person => person.id === event.target.value) ?? null)}>
      <option value="">{loading ? "Loading Office 365 employees…" : error ? "Employee directory unavailable" : "Select employee"}</option>
      {employees.map(person => <option key={person.id} value={person.id}>{person.name}</option>)}
    </select>
    {error && <small className="error-text">{error}</small>}
  </label>;
}
