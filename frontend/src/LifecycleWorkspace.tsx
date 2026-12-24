import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { Plus, ShieldCheck } from "lucide-react";
import { apiFetch } from "./api";
import type { AssetRecord } from "./api";

type Section = "Asset Movements" | "Repairs & Maintenance" | "Lifecycle & Warranty" | "Audit Trail";
type Movement = { id: string; asset_id: string; from_location: string | null; to_location: string; moved_at: string; moved_by: string; reason: string | null };
type RepairRecord = { id: string; asset_id: string; issue_description: string; vendor_name: string | null; estimated_cost: number | null; actual_cost: number | null; status: string; opened_at: string; closed_at: string | null; created_by: string; notes: string | null };
type WarrantyRecord = { id: string; asset_code: string; category: string; make: string | null; model: string | null; serial_number: string | null; purchase_date: string | null; warranty_expiry: string | null; vendor_name: string | null };
type AuditRecord = { id: string; actor_email: string; action: string; entity_type: string; entity_id: string; created_at: string };

export default function LifecycleWorkspace({ section, instance, account, isAdmin }: {
  section: Section;
  instance: IPublicClientApplication;
  account: AccountInfo;
  isAdmin: boolean;
}) {
  const accountKey = account.homeAccountId || account.localAccountId || account.username;
  const [assets, setAssets] = useState<AssetRecord[]>([]);
  const [movements, setMovements] = useState<Movement[]>([]);
  const [repairs, setRepairs] = useState<RepairRecord[]>([]);
  const [warranty, setWarranty] = useState<WarrantyRecord[]>([]);
  const [events, setEvents] = useState<AuditRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [assetId, setAssetId] = useState("");
  const [toLocation, setToLocation] = useState("");
  const [reason, setReason] = useState("");
  const [issue, setIssue] = useState("");
  const [repairVendor, setRepairVendor] = useState("");
  const [estimatedCost, setEstimatedCost] = useState("");
  const [saving, setSaving] = useState(false);

  async function refresh() {
    setLoading(true); setError("");
    try {
      if (section === "Asset Movements") {
        const [rows, assetRows] = await Promise.all([
          apiFetch<Movement[]>(instance, account, "/api/asset-movements"),
          apiFetch<AssetRecord[]>(instance, account, "/api/assets?limit=500"),
        ]);
        setMovements(rows); setAssets(assetRows);
      } else if (section === "Repairs & Maintenance") {
        const [rows, assetRows] = await Promise.all([
          apiFetch<RepairRecord[]>(instance, account, "/api/repairs"),
          apiFetch<AssetRecord[]>(instance, account, "/api/assets?limit=500"),
        ]);
        setRepairs(rows); setAssets(assetRows);
      } else if (section === "Lifecycle & Warranty") {
        setWarranty(await apiFetch<WarrantyRecord[]>(instance, account, "/api/lifecycle/warranty"));
      } else {
        setEvents(await apiFetch<AuditRecord[]>(instance, account, "/api/audit-events"));
      }
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { void refresh(); }, [section, instance, accountKey]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!assetId) return;
    setSaving(true); setError("");
    try {
      if (section === "Asset Movements") {
        await apiFetch(instance, account, `/api/assets/${assetId}/movements`, {
          method: "POST",
          body: JSON.stringify({ to_location: toLocation.trim(), reason: reason.trim() || null }),
        });
      } else {
        await apiFetch(instance, account, `/api/assets/${assetId}/repairs`, {
          method: "POST",
          body: JSON.stringify({
            issue_description: issue.trim(),
            vendor_name: repairVendor.trim() || null,
            estimated_cost: estimatedCost ? Number(estimatedCost) : null,
          }),
        });
      }
      setShowForm(false); setAssetId(""); setToLocation(""); setReason(""); setIssue(""); setRepairVendor(""); setEstimatedCost("");
      await refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSaving(false);
    }
  }

  async function closeRepair(repair: RepairRecord) {
    setSaving(true); setError("");
    try {
      await apiFetch(instance, account, `/api/repairs/${repair.id}`, {
        method: "PATCH",
        body: JSON.stringify({ status: "completed" }),
      });
      await refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSaving(false);
    }
  }

  const assetCode = (id: string) => assets.find(asset => asset.id === id)?.asset_code || id;

  return <section className="lifecycle-panel">
    <div className="register-toolbar">
      <div><h2>{section}</h2><p>{section === "Asset Movements" ? "Track asset location transfers and their audit trail." : section === "Repairs & Maintenance" ? "Record repair work, vendors and costs." : section === "Lifecycle & Warranty" ? "Review purchase and warranty information by asset." : "Review administrative actions and changes."}</p></div>
      {isAdmin && (section === "Asset Movements" || section === "Repairs & Maintenance") && <button className="primary-button" onClick={() => setShowForm(!showForm)}><Plus size={15}/> {section === "Asset Movements" ? "Record movement" : "Open repair"}</button>}
    </div>
    {error && <div className="error-banner">{error}</div>}
    {showForm && isAdmin && <form className="register-form" onSubmit={submit}>
      <h3>{section === "Asset Movements" ? "Record asset movement" : "Open repair record"}</h3>
      <div className="register-form-grid">
        <label>Asset<select required value={assetId} onChange={e => setAssetId(e.target.value)}><option value="">Select Asset ID</option>{assets.map(asset => <option key={asset.id} value={asset.id}>{asset.asset_code} · {asset.name}</option>)}</select></label>
        {section === "Asset Movements" ? <>
          <label>New location<input required value={toLocation} onChange={e => setToLocation(e.target.value)} /></label>
          <label className="register-wide">Reason<input value={reason} onChange={e => setReason(e.target.value)} /></label>
        </> : <>
          <label>Repair vendor<input value={repairVendor} onChange={e => setRepairVendor(e.target.value)} /></label>
          <label>Estimated cost<input type="number" min="0" step="0.01" value={estimatedCost} onChange={e => setEstimatedCost(e.target.value)} /></label>
          <label className="register-wide">Issue description<textarea required rows={3} value={issue} onChange={e => setIssue(e.target.value)} /></label>
        </>}
      </div>
      <div className="register-form-actions"><button type="button" className="secondary-button" onClick={() => setShowForm(false)}>Cancel</button><button className="primary-button" disabled={saving}>{saving ? "Saving…" : "Save record"}</button></div>
    </form>}
    {loading ? <div className="table-message">Loading records…</div> : section === "Asset Movements" ? movements.length === 0 ? <div className="table-message">No asset movements recorded.</div> : <div className="table-scroll"><table className="asset-table"><thead><tr><th>ASSET ID</th><th>FROM</th><th>TO</th><th>DATE</th><th>RECORDED BY</th><th>REASON</th></tr></thead><tbody>{movements.map(row => <tr key={row.id}><td className="asset-code">{assetCode(row.asset_id)}</td><td>{row.from_location || "—"}</td><td>{row.to_location}</td><td>{new Date(row.moved_at).toLocaleDateString("en-IN")}</td><td>{row.moved_by}</td><td>{row.reason || "—"}</td></tr>)}</tbody></table></div> : section === "Repairs & Maintenance" ? repairs.length === 0 ? <div className="table-message">No repair records.</div> : <div className="table-scroll"><table className="asset-table"><thead><tr><th>ASSET ID</th><th>ISSUE</th><th>VENDOR</th><th>ESTIMATED</th><th>ACTUAL</th><th>STATUS</th>{isAdmin && <th>ACTION</th>}</tr></thead><tbody>{repairs.map(row => <tr key={row.id}><td className="asset-code">{assetCode(row.asset_id)}</td><td>{row.issue_description}</td><td>{row.vendor_name || "—"}</td><td>{row.estimated_cost ?? "—"}</td><td>{row.actual_cost ?? "—"}</td><td><span className="status-pill">{row.status}</span></td>{isAdmin && <td>{row.status !== "completed" && row.status !== "cancelled" && <button className="secondary-button" onClick={() => closeRepair(row)} disabled={saving}>Complete</button>}</td>}</tr>)}</tbody></table></div> : section === "Lifecycle & Warranty" ? warranty.length === 0 ? <div className="table-message">No purchase or warranty details available.</div> : <div className="table-scroll"><table className="asset-table"><thead><tr><th>ASSET ID</th><th>CATEGORY</th><th>MAKE / MODEL</th><th>SERIAL NUMBER</th><th>PURCHASED</th><th>WARRANTY EXPIRY</th><th>VENDOR</th></tr></thead><tbody>{warranty.map(row => <tr key={row.id}><td className="asset-code">{row.asset_code}</td><td>{row.category}</td><td>{[row.make,row.model].filter(Boolean).join(" ")}</td><td>{row.serial_number || "—"}</td><td>{row.purchase_date || "—"}</td><td>{row.warranty_expiry || "—"}</td><td>{row.vendor_name || "—"}</td></tr>)}</tbody></table></div> : events.length === 0 ? <div className="table-message">No audit events.</div> : <div className="table-scroll"><table className="asset-table"><thead><tr><th>DATE</th><th>ACTOR</th><th>ACTION</th><th>ENTITY</th><th>RECORD ID</th></tr></thead><tbody>{events.map(row => <tr key={row.id}><td>{new Date(row.created_at).toLocaleString("en-IN")}</td><td>{row.actor_email}</td><td>{row.action}</td><td>{row.entity_type}</td><td className="asset-code">{row.entity_id}</td></tr>)}</tbody></table></div>}
    <div className="assignment-note"><ShieldCheck size={15}/> Changes are recorded in the administrative audit trail.</div>
  </section>;
}
