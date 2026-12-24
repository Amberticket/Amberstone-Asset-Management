import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { ClipboardList, History, Printer, UserRound, X } from "lucide-react";
import { apiFetch, openPrintPage } from "./api";
import type { AssetRecord } from "./api";
import EmployeePicker, { type DirectoryEmployee } from "./EmployeePicker";

type Mode = "assign" | "return" | "surrender";

export default function AssignmentManager({ instance, account, isAdmin }: {
  instance: IPublicClientApplication;
  account: AccountInfo;
  isAdmin: boolean;
}) {
  const accountKey = account.homeAccountId || account.localAccountId || account.username;
  const [assets, setAssets] = useState<AssetRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState<AssetRecord | null>(null);
  const [mode, setMode] = useState<Mode>("assign");
  const [employee, setEmployee] = useState<DirectoryEmployee | null>(null);
  const [saving, setSaving] = useState(false);
  const [lastAssignedAssetCode, setLastAssignedAssetCode] = useState("");
  const [employeeCard, setEmployeeCard] = useState<AssetRecord | null>(null);
  const [employeeHistory, setEmployeeHistory] = useState<Array<{id:string;action:string;actor_email:string;created_at:string;entity_type:string;entity_id:string;before:Record<string,unknown>|null;after:Record<string,unknown>|null}>>([]);
  const [employeeHistoryLoading, setEmployeeHistoryLoading] = useState(false);
  const [assignmentHistory, setAssignmentHistory] = useState<Array<{id:string;employee_name:string;employee_id:string|null;employee_email:string|null;department:string|null;assigned_at:string;returned_at:string|null;status:string;assigned_by:string;returned_by:string|null;notes:string|null}>>([]);
  const [assignmentHistoryAsset, setAssignmentHistoryAsset] = useState<AssetRecord|null>(null);
  const [assignmentHistoryLoading, setAssignmentHistoryLoading] = useState(false);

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

  useEffect(() => { void refresh(); }, [instance, accountKey]);

  function openAction(asset: AssetRecord, nextMode: Mode) {
    setSelected(asset);
    setMode(nextMode);
    setEmployee(null);
  }

  async function openAssignmentHistory(asset: AssetRecord) {
    setAssignmentHistoryAsset(asset);
    setAssignmentHistory([]);
    setAssignmentHistoryLoading(true);
    setError("");
    try {
      const rows = await apiFetch<typeof assignmentHistory>(instance, account, "/api/assets/" + asset.id + "/assignments");
      setAssignmentHistory(rows);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setAssignmentHistoryLoading(false);
    }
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
            employee_name: employee?.name ?? "",
            employee_id: employee?.employee_id ?? null,
            employee_email: employee?.email ?? null,
            department: employee?.department ?? null,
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
    {assignmentHistoryAsset && <div className="employee-card-drawer">
      <div className="employee-card-heading"><div><span>PERMANENT ASSIGNMENT RECORD</span><h3>{assignmentHistoryAsset.asset_code} · {assignmentHistoryAsset.name}</h3></div><button className="icon-button" onClick={() => setAssignmentHistoryAsset(null)} aria-label="Close assignment history"><X size={17}/></button></div>
      {assignmentHistoryLoading ? <p>Loading assignment history…</p> : assignmentHistory.length === 0 ? <p>No assignment records have been recorded for this asset.</p> : <div className="table-scroll"><table className="asset-table"><thead><tr><th>EMPLOYEE</th><th>ASSIGNED</th><th>CLOSED</th><th>OUTCOME</th><th>RECORDED BY</th></tr></thead><tbody>{assignmentHistory.map(row => <tr key={row.id}><td><b>{row.employee_name}</b><span>{row.employee_email || row.employee_id || "Directory details not recorded"}</span></td><td>{new Date(row.assigned_at).toLocaleString("en-IN")}</td><td>{row.returned_at ? new Date(row.returned_at).toLocaleString("en-IN") : "Current assignment"}</td><td><span className="status-pill">{row.status.replaceAll("_"," ")}</span></td><td>{row.assigned_by}{row.returned_by ? <span>Closed by {row.returned_by}</span> : null}</td></tr>)}</tbody></table></div>}
    </div>}
    {selected && <form className="register-form" onSubmit={submit}>
      <h3>{mode === "assign" ? `Assign ${selected.asset_code}` : mode === "return" ? `Return ${selected.asset_code}` : `Surrender ${selected.asset_code}`}</h3>
      {mode === "assign" ? <div className="register-form-grid">
        <EmployeePicker instance={instance} account={account} value={employee?.id ?? ""} onChange={setEmployee} />
        {employee && <p className="register-hint register-wide">Directory details: {employee.email}{employee.employee_id ? ` · ${employee.employee_id}` : ""}{employee.department ? ` · ${employee.department}` : ""}</p>}
      </div> : <>
        <p className="register-hint">Print the {mode} form first. It includes the I/O devices currently linked to this major Asset ID. Each I/O device must be returned and recorded separately.</p>
        <button type="button" className="secondary-button print-form-button" onClick={() => printForm(mode)}><Printer size={14}/> Print {mode} form</button>
      </>}
      <div className="register-form-actions">
        <button type="button" className="secondary-button" onClick={() => setSelected(null)}>Cancel</button>
        <button className="primary-button" disabled={saving || (mode === "assign" && !employee)}>{saving ? "Saving…" : mode === "assign" ? "Confirm assignment" : mode === "return" ? "Record return" : "Record surrender"}</button>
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
          {isAdmin && <td className="assignment-actions"><button onClick={() => void openAssignmentHistory(asset)}>History</button>{assigned ? <>
            <button onClick={() => openAction(asset, "return")}>Return</button>
            <button onClick={() => openAction(asset, "surrender")}>Surrender</button>
          </> : <button onClick={() => openAction(asset, "assign")}>Assign</button>}</td>}
        </tr>;
      })}</tbody>
    </table></div>}
    <div className="assignment-note"><ClipboardList size={15}/> I/O devices remain individually assigned and must be returned separately; they are not automatically cleared when a major asset is returned.</div>
  </section>;
}
