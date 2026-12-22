import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { loginRequest } from "./authConfig";

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

export async function apiFetch<T>(
  instance: IPublicClientApplication,
  account: AccountInfo,
  path: string,
  init: RequestInit = {},
): Promise<T> {
  if (!API_BASE) throw new Error("API endpoint is not configured.");
  const token = await instance.acquireTokenSilent({ ...loginRequest, account });
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token.accessToken}`,
      ...init.headers,
    },
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Request failed (${response.status})`);
  }
  return response.json() as Promise<T>;
}

export type CurrentUser = {
  display_name: string;
  email: string;
  role: "global_admin" | "hr_read_only" | "gm_read_only";
};
