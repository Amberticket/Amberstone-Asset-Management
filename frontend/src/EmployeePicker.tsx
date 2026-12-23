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

const CACHE_MS = 5 * 60 * 1000;
let directoryCache: { expiresAt: number; rows: DirectoryEmployee[] } | null = null;
let directoryRequest: Promise<DirectoryEmployee[]> | null = null;

function loadDirectory(instance: IPublicClientApplication, account: AccountInfo): Promise<DirectoryEmployee[]> {
  if (directoryCache && directoryCache.expiresAt > Date.now()) return Promise.resolve(directoryCache.rows);
  if (directoryRequest) return directoryRequest;
  directoryRequest = apiFetch<DirectoryEmployee[]>(instance, account, "/api/admin/users")
    .then(rows => {
      directoryCache = { rows, expiresAt: Date.now() + CACHE_MS };
      return rows;
    })
    .finally(() => { directoryRequest = null; });
  return directoryRequest;
}

export default function EmployeePicker({ instance, account, value, onChange }: {
  instance: IPublicClientApplication;
  account: AccountInfo;
  value: string;
  onChange: (employee: DirectoryEmployee | null) => void;
}) {
  const [employees, setEmployees] = useState<DirectoryEmployee[]>(() => directoryCache?.rows ?? []);
  const [loading, setLoading] = useState(() => !directoryCache || directoryCache.expiresAt <= Date.now());
  const [error, setError] = useState("");
  const accountKey = account.homeAccountId || account.localAccountId || account.username;

  useEffect(() => {
    let active = true;
    setError("");
    loadDirectory(instance, account)
      .then(rows => { if (active) setEmployees(rows); })
      .catch((e: Error) => { if (active) setError(e.message); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [instance, accountKey]);

  return <label>Employee name
    <select required value={value} disabled={loading || Boolean(error)} onChange={event => onChange(employees.find(person => person.id === event.target.value) ?? null)}>
      <option value="">{loading ? "Loading Office 365 employees…" : error ? "Employee directory unavailable" : "Select employee"}</option>
      {employees.map(person => <option key={person.id} value={person.id}>{person.name}</option>)}
    </select>
    {error && <small className="error-text">{error}</small>}
  </label>;
}
