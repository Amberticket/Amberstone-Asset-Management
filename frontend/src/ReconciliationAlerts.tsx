import { useEffect, useState } from "react";
import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { AlertTriangle, RefreshCw } from "lucide-react";
import { apiFetch } from "./api";

type ReconciliationAlert = {
  alert_id: string;
  alert_type: "missing_serial_number" | "duplicate_serial_number";
  severity: string;
  asset_id: string;
  asset_code: string;
  category: string;
  make: string | null;
  model: string | null;
  source_key: string | null;
  duplicate_count?: number;
  message: string;
};

type ResponseData = { total_alerts: number; alerts: ReconciliationAlert[] };

export default function ReconciliationAlerts({ instance, account }: {
  instance: IPublicClientApplication;
  account: AccountInfo;
}) {
  const accountKey = account.homeAccountId || account.localAccountId || account.username;
  const [data, setData] = useState<ResponseData>({ total_alerts: 0, alerts: [] });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function refresh() {
    setLoading(true);
    setError("");
    try {
      setData(await apiFetch<ResponseData>(instance, account, "/api/reconciliation/alerts"));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { void refresh(); }, [instance, accountKey]);

  return <section className="reconciliation-panel">
    <div className="register-toolbar">
      <div><h2>Reconciliation Alerts</h2><p>Major assets excluded from eligible totals or requiring serial-number review.</p></div>
      <button className="secondary-button refresh-button" onClick={refresh} disabled={loading}><RefreshCw size={14}/> Refresh</button>
    </div>
    {error && <div className="error-banner">{error}</div>}
    <div className="reconciliation-summary"><AlertTriangle size={18}/><strong>{data.total_alerts}</strong><span>open alerts detected from current asset records</span></div>
    {loading ? <div className="table-message">Checking asset records…</div> : data.alerts.length === 0 ? <div className="table-message">No serial-number reconciliation alerts.</div> : <div className="table-scroll"><table className="asset-table">
      <thead><tr><th>ALERT</th><th>ASSET ID</th><th>CATEGORY</th><th>MAKE / MODEL</th><th>DETAIL</th><th>SOURCE ROW KEY</th></tr></thead>
      <tbody>{data.alerts.map(alert => <tr key={alert.alert_id}>
        <td><span className="alert-type">{alert.alert_type === "missing_serial_number" ? "Missing serial" : "Duplicate serial"}</span></td>
        <td className="asset-code">{alert.asset_code}</td>
        <td>{alert.category}</td>
        <td>{[alert.make, alert.model].filter(Boolean).join(" ") || "—"}</td>
        <td>{alert.message}{alert.duplicate_count ? ` (${alert.duplicate_count} records)` : ""}</td>
        <td>{alert.source_key || "—"}</td>
      </tr>)}</tbody>
    </table></div>}
  </section>;
}
