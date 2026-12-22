import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { ClipboardList, History, Printer, UserRound, X } from "lucide-react";
import { apiFetch, openPrintPage } from "./api";
import type { AssetRecord } from "./api";

type Mode = "assign" | "return" | "surrender";

export default function AssignmentManager({ instance, account, isAdmin }: {
  instance: IPublicClientApplication;
  account: AccountInfo;
  isAdmin: boolean;
}) {
  const [assets, setAssets] = useState<AssetRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState<AssetRecord | null>(null);
  const [mode, setMode] = useState<Mode>("assign");
  const [employeeName, setEmployeeName] = useState("");
  const [employeeId, setEmployeeId] = useState("");
  const [employeeEmail, setEmployeeEmail] = useState("");
  const [department, setDepartment] = useState("");
  const [saving, setSaving] = useState(false);
  const [lastAssignedAssetCode, setLastAssignedAssetCode] = useState("");
  const [employeeCard, setEmployeeCard] = useState<AssetRecord | null>(null);
  const [employeeHistory, setEmployeeHistory] = useState<Array<{id:string;action:string;actor_email:string;created_at:string;entity_type:string;entity_id:string;before:Record<string,unknown>|null;after:Record<string,unknown>|null}>>([]);
  const [employeeHistoryLoading, setEmployeeHistoryLoading] = useState(false);

  async function refresh() {
    setLoading(true);
    setError("");
    try {
      setAssets(await apiFetch<AssetRecord[]>(instance, account, "/api/assets?limit=500"));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { void refresh(); }, [instance, account]);

  function openAction(asset: AssetRecord, nextMode: Mode) {
    setSelected(asset);
    setMode(nextMode);
    setEmployeeName(asset.assigned_employee_name || "");
    setEmployeeId("");
    setEmployeeEmail("");
    setDepartment(asset.department || "");
  }

  async function openEmployeeCard(asset: AssetRecord) {
    setEmployeeCard(asset); setEmployeeHistory([]); setEmployeeHistoryLoading(true);
    try {
      const term = asset.assigned_employee_email || asset.assigned_employee_name || "";
      const rows = await apiFetch<typeof employeeHistory>(instance, account, `/api/audit-events?entity_type=employee&search=${encodeURIComponent(term)}&limit=100&offset=0`);
      setEmployeeHistory(rows);
    } catch (e) { setError((e as Error).message); }
    finally { setEmployeeHistoryLoading(false); }
  }

  async function printForm(formType: Mode) {
    if (!selected) return;
    try {
      await openPrintPage(instance, account, `/api/io-devices/print/asset/${encodeURIComponent(selected.asset_code)}?form_type=${formType}`);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!selected) return;
    setSaving(true);
    setError("");
    try {
      if (mode === "assign") {
        await apiFetch(instance, account, `/api/assets/${selected.id}/assign`, {
          method: "POST",
          body: JSON.stringify({
            employee_name: employeeName.trim(),
            employee_id: employeeId.trim() || null,
            employee_email: employeeEmail.trim() || null,
            department: department.trim() || null,
          }),
        });
        setLastAssignedAssetCode(selected.asset_code);
      } else {
        await apiFetch(instance, account, `/api/assets/${selected.id}/${mode}`, { method: "POST" });
      }
      setSelected(null);
      await refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSaving(false);
    }
  }

  return <section className="assignment-panel">
    <div className="register-toolbar">
      <div><h2>Asset Assignments</h2><p>Assign, return and surrender assets with linked I/O device details on printed forms.</p></div>
    </div>
    {error && <div className="error-banner">{error}</div>}
    {lastAssignedAssetCode && <div className="io-print-actions"><span>Assignment recorded for {lastAssignedAssetCode}</span><button onClick={() => openPrintPage(instance, account, `/api/io-devices/print/asset/${encodeURIComponent(lastAssignedAssetCode)}?form_type=assign`)}>Print Assign Form</button></div>}
    {employeeCard && <div className="employee-card-drawer">
      <div className="employee-card-heading"><div><span>EMPLOYEE PROFILE</span><h3>{employeeCard.assigned_employee_name}</h3></div><button className="icon-button" onClick={() => setEmployeeCard(null)} aria-label="Close employee profile"><X size={17}/></button></div>
      <div className="asset-detail-grid">
        <div><span>Employee ID</span><b>{employeeCard.assigned_employee_id || "Not recorded"}</b></div>
        <div><span>Official email</span><b>{employeeCard.assigned_employee_email || "Not recorded"}</b></div>
        <div><span>Department</span><b>{employeeCard.department || "Not recorded"}</b></div>
        <div><span>Assigned major assets</span><b>{assets.filter(a => a.assigned_employee_name?.toLowerCase() === employeeCard.assigned_employee_name?.toLowerCase()).map(a => a.asset_code).join(", ") || "—"}</b></div>
      </div>
      <h4><History size={14}/> Employee-related changes</h4>
      {employeeHistoryLoading ? <p>Loading employee history…</p> : employeeHistory.length === 0 ? <p>No employee-related history was found for this search.</p> : employeeHistory.map(event => <div className="asset-history-event" key={event.id}><div><b>{event.action.replaceAll("_"," ")}</b><span>{new Date(event.created_at).toLocaleString("en-IN")} · {event.actor_email}</span></div><details><summary>Before / after</summary><pre>{JSON.stringify({before:event.before,after:event.after},null,2)}</pre></details></div>)}
    </div>}
    {selected && <form className="register-form" onSubmit={submit}>
      <h3>{mode === "assign" ? `Assign ${selected.asset_code}` : mode === "return" ? `Return ${selected.asset_code}` : `Surrender ${selected.asset_code}`}</h3>
      {mode === "assign" ? <div className="register-form-grid">
        <label>Employee name<input required value={employeeName} onChange={e => setEmployeeName(e.target.value)} /></label>
        <label>Employee ID<input value={employeeId} onChange={e => setEmployeeId(e.target.value)} /></label>
        <label>Employee email<input type="email" value={employeeEmail} onChange={e => setEmployeeEmail(e.target.value)} /></label>
        <label>Department<input value={department} onChange={e => setDepartment(e.target.value)} /></label>
      </div> : <>
        <p className="register-hint">Print the {mode} form first. It includes the I/O devices currently linked to this major Asset ID. Each I/O device must be returned and recorded separately.</p>
        <button type="button" className="secondary-button print-form-button" onClick={() => printForm(mode)}><Printer size={14}/> Print {mode} form</button>
      </>}
      <div className="register-form-actions">
        <button type="button" className="secondary-button" onClick={() => setSelected(null)}>Cancel</button>
        <button className="primary-button" disabled={saving}>{saving ? "Saving…" : mode === "assign" ? "Confirm assignment" : mode === "return" ? "Record return" : "Record surrender"}</button>
      </div>
    </form>}
    {loading ? <div className="table-message">Loading assignments…</div> : assets.length === 0 ? <div className="table-message">No major assets registered.</div> : <div className="table-scroll"><table className="asset-table">
      <thead><tr><th>ASSET ID</th><th>CATEGORY</th><th>ASSIGNED EMPLOYEE</th><th>DEPARTMENT</th><th>STATUS</th>{isAdmin && <th>ACTIONS</th>}</tr></thead>
      <tbody>{assets.map(asset => {
        const assigned = Boolean(asset.assigned_employee_name);
        return <tr key={asset.id}>
          <td className="asset-code">{asset.asset_code}</td>
          <td>{asset.category}</td>
          <td>{asset.assigned_employee_name ? <button className="employee-card-link" onClick={() => void openEmployeeCard(asset)}><UserRound size={14}/>{asset.assigned_employee_name}</button> : <span className="assignment-employee"><UserRound size={14}/>Unassigned</span>}</td>
          <td>{asset.department || "—"}</td>
          <td><span className="status-pill">{asset.status}</span></td>
          {isAdmin && <td className="assignment-actions">{assigned ? <>
            <button onClick={() => openAction(asset, "return")}>Return</button>
            <button onClick={() => openAction(asset, "surrender")}>Surrender</button>
          </> : <button onClick={() => openAction(asset, "assign")}>Assign</button>}</td>}
        </tr>;
      })}</tbody>
    </table></div>}
    <div className="assignment-note"><ClipboardList size={15}/> I/O devices remain individually assigned and must be returned separately; they are not automatically cleared when a major asset is returned.</div>
  </section>;
}
