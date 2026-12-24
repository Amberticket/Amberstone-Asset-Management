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
type CacheEntry = { expiresAt: number; rows: DirectoryEmployee[] };
const directoryCache = new Map<string, CacheEntry>();
const directoryRequests = new Map<string, Promise<DirectoryEmployee[]>>();

function accountKey(account: AccountInfo): string {
  return account.homeAccountId || account.localAccountId || account.username;
}

function loadDirectory(instance: IPublicClientApplication, account: AccountInfo, forceRefresh = false): Promise<DirectoryEmployee[]> {
  const key = accountKey(account);
  const cached = directoryCache.get(key);
  if (!forceRefresh && cached && cached.expiresAt > Date.now()) return Promise.resolve(cached.rows);

  const pending = directoryRequests.get(key);
  if (pending) return pending;

  const request = apiFetch<DirectoryEmployee[]>(instance, account, forceRefresh ? "/api/admin/users?refresh=true" : "/api/admin/users")
    .then(rows => {
      directoryCache.set(key, { rows, expiresAt: Date.now() + CACHE_MS });
      return rows;
    })
    .finally(() => directoryRequests.delete(key));
  directoryRequests.set(key, request);
  return request;
}

export function useEmployeeDirectory(instance: IPublicClientApplication, account: AccountInfo) {
  const key = accountKey(account);
  const [employees, setEmployees] = useState<DirectoryEmployee[]>(() => {
    const cached = directoryCache.get(key);
    return cached && cached.expiresAt > Date.now() ? cached.rows : [];
  });
  const [loading, setLoading] = useState(() => {
    const cached = directoryCache.get(key);
    return !cached || cached.expiresAt <= Date.now();
  });
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    const cached = directoryCache.get(key);
    if (cached && cached.expiresAt > Date.now()) {
      setEmployees(cached.rows);
      setLoading(false);
      setError("");
      return () => { active = false; };
    }

    setLoading(true);
    setError("");
    loadDirectory(instance, account)
      .then(rows => { if (active) setEmployees(rows); })
      .catch((reason: Error) => { if (active) setError(reason.message || "Unable to load the Microsoft 365 employee directory."); })
      .finally(() => { if (active) setLoading(false); });

    return () => { active = false; };
  }, [instance, key]);

  async function refresh() {
    directoryCache.delete(key);
    setLoading(true);
    setError("");
    try {
      const rows = await loadDirectory(instance, account, true);
      setEmployees(rows);
      return rows;
    } catch (reason) {
      setError((reason as Error).message || "Unable to refresh the Microsoft 365 employee directory.");
      throw reason;
    } finally {
      setLoading(false);
    }
  }

  return { employees, loading, error, refresh };
}
