import { InteractionRequiredAuthError, type AccountInfo, type IPublicClientApplication } from "@azure/msal-browser";
import { loginRequest } from "./authConfig";

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

let authRedirectStarted = false;

async function acquireApiAccessToken(
  instance: IPublicClientApplication,
  account: AccountInfo,
): Promise<string> {
  try {
    const result = await instance.acquireTokenSilent({ ...loginRequest, account });
    return result.accessToken;
  } catch (error) {
    if (!(error instanceof InteractionRequiredAuthError)) throw error;

    // A cached MSAL account does not guarantee that the Entra browser session
    // still exists. Recover with an interactive sign-in instead of leaving
    // the user on an AADSTS160021 / interaction_required error.
    if (!authRedirectStarted) {
      authRedirectStarted = true;
      try {
        await instance.loginRedirect({ ...loginRequest, prompt: "select_account" });
      } catch (redirectError) {
        authRedirectStarted = false;
        throw redirectError;
      }
    }
    throw new Error("Your Microsoft sign-in session needs renewal. Redirecting you to sign in again.");
  }
}

export async function apiFetch<T>(
  instance: IPublicClientApplication,
  account: AccountInfo,
  path: string,
  init: RequestInit = {},
): Promise<T> {
  if (!API_BASE) throw new Error("API endpoint is not configured.");
  const accessToken = await acquireApiAccessToken(instance, account);
  const headers = new Headers(init.headers);
  headers.set("Authorization", `Bearer ${accessToken}`);
  if (init.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  const response = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!response.ok) {
    const body = await response.text();
    let message = body;
    try {
      const payload = JSON.parse(body) as { detail?: unknown; message?: unknown };
      if (typeof payload.detail === "string") message = payload.detail;
      else if (typeof payload.message === "string") message = payload.message;
    } catch {
      // Preserve a plain-text API error response as-is.
    }
    throw new Error(message || `Request failed (${response.status})`);
  }
  return response.json() as Promise<T>;
}

export type CurrentUser = {
  display_name: string;
  email: string;
  role: "admin";
};

export type DashboardSummary = {
  total_assets: number;
  assigned_assets: number;
  available_stock: number;
  under_repair: number;
  categories: Record<string, number>;
  status_counts: Record<string, number>;
};

export type AssetRecord = {
  id: string;
  asset_code: string;
  name: string;
  category: string;
  make: string | null;
  model: string | null;
  serial_number: string | null;
  operating_system?: string | null;
  encryption?: string | null;
  status: string;
  assigned_employee_name: string | null;
  assigned_employee_id?: string | null;
  assigned_employee_email?: string | null;
  department: string | null;
  location: string | null;
  purchase_date: string | null;
  vendor_name?: string | null;
  specification?: string | null;
  desktop_name?: string | null;
  warranty_expiry?: string | null;
};


export type IODeviceRecord = {
  id: string;
  asset_code: string;
  device_category: "keyboard" | "mouse" | "pendrive" | "harddisk";
  make: string | null;
  model: string;
  connection_type: "Wired" | "Wireless" | null;
  storage_capacity: string | null;
  status: string;
  location: string | null;
  department: string | null;
  created_at: string;
  updated_at: string;
};

export async function openPrintPage(
  instance: IPublicClientApplication,
  account: AccountInfo,
  path: string,
): Promise<void> {
  const printWindow = window.open("about:blank", "_blank");
  if (!printWindow) throw new Error("Allow pop-ups to print this form.");
  try {
    const accessToken = await acquireApiAccessToken(instance, account);
    const response = await fetch(`${API_BASE}${path}`, {
      headers: { Authorization: `Bearer ${accessToken}` },
    });
    if (!response.ok) throw new Error((await response.text()) || `Request failed (${response.status})`);
    printWindow.document.open();
    printWindow.document.write(await response.text());
    printWindow.document.close();
  } catch (error) {
    printWindow.close();
    throw error;
  }
}


export async function openQrLabel(
  instance: IPublicClientApplication,
  account: AccountInfo,
  assetId: string,
  assetCode: string,
): Promise<void> {
  const labelWindow = window.open("about:blank", "_blank");
  if (!labelWindow) throw new Error("Allow pop-ups to print the QR label.");
  try {
    const accessToken = await acquireApiAccessToken(instance, account);
    const response = await fetch(`${API_BASE}/api/assets/${encodeURIComponent(assetId)}/qr.svg`, {
      headers: { Authorization: `Bearer ${accessToken}` },
    });
    if (!response.ok) throw new Error((await response.text()) || `QR generation failed (${response.status})`);
    const svg = await response.text();
    const safeCode = assetCode.replace(/[&<>"']/g, (char) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    })[char] ?? char);
    labelWindow.document.open();
    labelWindow.document.write(`<!doctype html><html><head><meta charset="utf-8"><title>${safeCode} QR Label</title>
      <style>body{font-family:Inter,Arial,sans-serif;color:#142643;text-align:center;padding:30px}h1{font-size:24px}svg{width:240px;height:240px;max-width:80vw}</style>
      </head><body><h1>${safeCode}</h1>${svg}<p>Amberstone Properties</p><script>window.addEventListener("load",()=>window.print())</script></body></html>`);
    labelWindow.document.close();
  } catch (error) {
    labelWindow.close();
    throw error;
  }
}


export function openPublicAssetPage(assetCode: string): void {
  if (!API_BASE) throw new Error("API endpoint is not configured.");
  window.open(`${API_BASE}/a/${encodeURIComponent(assetCode.trim())}`, "_blank", "noopener,noreferrer");
}


export async function downloadAssetQr(
  instance: IPublicClientApplication,
  account: AccountInfo,
  assetId: string,
  assetCode: string,
  format: "png" | "pdf",
): Promise<void> {
  const accessToken = await acquireApiAccessToken(instance, account);
  const response = await fetch(`${API_BASE}/api/assets/${encodeURIComponent(assetId)}/qr.${format}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!response.ok) throw new Error((await response.text()) || `QR download failed (${response.status})`);
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${assetCode}-QR-label.${format}`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
