import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { CheckCircle2, ClipboardCheck, MapPin, Plus, ScanLine, X } from "lucide-react";
import { apiFetch } from "./api";

type SessionRow = {
  id: string; name: string; location: string | null; status: "open" | "closed";
  created_by: string; created_at: string; closed_at: string | null;
  verified_count: number; expected_count: number; not_seen_count: number | null;
};
type VerificationRow = {
  id: string; asset_id: string; asset_code: string; expected_location: string | null;
  observed_location: string | null; condition: string; notes: string | null;
  verified_by: string; verified_at: string;
};
type SessionDetail = SessionRow & { verifications: VerificationRow[] };

export default function InventoryVerification({instance,account}:{instance:IPublicClientApplication;account:AccountInfo}) {
  const accountKey = account.homeAccountId || account.localAccountId || account.username;
  const [sessions,setSessions] = useState<SessionRow[]>([]);
  const [selected,setSelected] = useState<SessionDetail|null>(null);
  const [name,setName] = useState("");
  const [location,setLocation] = useState("");
  const [assetCode,setAssetCode] = useState("");
  const [observedLocation,setObservedLocation] = useState("");
  const [condition,setCondition] = useState("good");
  const [notes,setNotes] = useState("");
  const [loading,setLoading] = useState(true);
  const [saving,setSaving] = useState(false);
  const [error,setError] = useState("");
  const [message,setMessage] = useState("");

  async function loadSessions() {
    setLoading(true); setError("");
    try {
      const rows = await apiFetch<SessionRow[]>(instance,account,"/api/inventory/sessions");
      setSessions(rows);
      const current = selected ? rows.find(row => row.id === selected.id) : rows.find(row => row.status === "open");
      if (current) await loadSession(current.id);
      else setSelected(null);
    } catch(e) { setError((e as Error).message); }
    finally { setLoading(false); }
  }
  async function loadSession(id:string) {
    const row = await apiFetch<SessionDetail>(instance,account,"/api/inventory/sessions/"+id);
    setSelected(row);
  }
  useEffect(()=>{void loadSessions();},[instance,accountKey]);

  async function createSession(event:FormEvent) {
    event.preventDefault(); setSaving(true); setError(""); setMessage("");
    try {
      const row = await apiFetch<SessionRow>(instance,account,"/api/inventory/sessions",{method:"POST",body:JSON.stringify({name,location:location.trim()||null})});
      setName(""); setLocation(""); await loadSessions(); await loadSession(row.id);
      setMessage("Physical inventory session created.");
    } catch(e) { setError((e as Error).message); }
    finally { setSaving(false); }
  }
  async function scanAsset(event:FormEvent) {
    event.preventDefault(); if(!selected) return;
    setSaving(true); setError(""); setMessage("");
    try {
      const rawCode = assetCode.trim();
      const scannedCode = rawCode.includes("/a/") ? rawCode.split("/a/").pop()?.split(/[?#]/)[0] || rawCode : rawCode;
      const row = await apiFetch<VerificationRow>(instance,account,"/api/inventory/sessions/"+selected.id+"/scan",{method:"POST",body:JSON.stringify({asset_code:scannedCode,observed_location:observedLocation.trim()||null,condition,notes:notes.trim()||null})});
      setAssetCode(""); setNotes(""); await loadSession(selected.id);
      setMessage(row.asset_code+" verified and recorded.");
    } catch(e) { setError((e as Error).message); }
    finally { setSaving(false); }
  }
  async function closeSession() {
    if(!selected) return;
    setSaving(true); setError(""); setMessage("");
    try {
      await apiFetch(instance,account,"/api/inventory/sessions/"+selected.id+"/close",{method:"POST"});
      await loadSessions(); await loadSession(selected.id);
      setMessage("Inventory session closed. The not-seen count is now available.");
    } catch(e) { setError((e as Error).message); }
    finally { setSaving(false); }
  }

  return <section className="assignment-panel inventory-verification-panel">
    <div className="register-toolbar"><div><h2>Physical Inventory Verification</h2><p>Create a controlled stocktake, scan printed asset labels and record physical condition and observed location.</p></div><span className="section-tag">AUDITABLE STOCKTAKE</span></div>
    {error && <div className="error-banner">{error}</div>}
    {message && <div className="assignment-note"><CheckCircle2 size={15}/>{message}</div>}
    <form className="register-form" onSubmit={createSession}>
      <h3><Plus size={16}/> Start an inventory session</h3>
      <div className="register-form-grid">
        <label>Session name<input value={name} onChange={e=>setName(e.target.value)} placeholder="e.g. Bengaluru office – December 2026" minLength={2} maxLength={200} required/></label>
        <label>Expected location (optional)<input value={location} onChange={e=>setLocation(e.target.value)} placeholder="e.g. Bengaluru office"/></label>
      </div>
      <div className="register-form-actions"><button className="primary-button" disabled={saving||name.trim().length<2}>{saving?"Creating…":"Create session"}</button></div>
    </form>
    <div className="register-toolbar"><div><h3>Inventory sessions</h3><p>Open sessions can accept scans. Closed sessions preserve their results.</p></div><button className="secondary-button" onClick={()=>void loadSessions()} disabled={loading}><ClipboardCheck size={14}/> Refresh</button></div>
    {loading ? <div className="table-message">Loading inventory sessions…</div> : sessions.length===0 ? <div className="table-message">No inventory sessions created yet.</div> : <div className="table-scroll"><table className="asset-table"><thead><tr><th>SESSION</th><th>LOCATION</th><th>STATUS</th><th>VERIFIED</th><th>CREATED</th><th>ACTION</th></tr></thead><tbody>{sessions.map(row=><tr key={row.id}><td><b>{row.name}</b></td><td>{row.location||"All locations"}</td><td><span className="status-pill">{row.status}</span></td><td>{row.verified_count}{row.expected_count?"/"+row.expected_count:""}</td><td>{new Date(row.created_at).toLocaleDateString("en-IN")}</td><td><button className="secondary-button" onClick={()=>void loadSession(row.id)}>Open</button></td></tr>)}</tbody></table></div>}
    {selected && <div className="employee-card-drawer">
      <div className="employee-card-heading"><div><span>STOCKTAKE WORKSPACE</span><h3>{selected.name}</h3><p>{selected.location||"All locations"} · {selected.status.toUpperCase()}</p></div><button className="icon-button" onClick={()=>setSelected(null)} aria-label="Close session"><X size={17}/></button></div>
      <div className="reports-kpi-grid"><article className="reports-kpi"><span>Assets verified</span><strong>{selected.verified_count}</strong></article><article className="reports-kpi"><span>Expected at location</span><strong>{selected.expected_count}</strong></article>{selected.status==="closed"&&<article className="reports-kpi"><span>Not seen</span><strong>{selected.not_seen_count??0}</strong></article>}</div>
      {selected.status==="open" && <form className="register-form" onSubmit={scanAsset}>
        <h3><ScanLine size={16}/> Record physical asset</h3>
        <div className="register-form-grid">
          <label>Scan or enter Asset ID<input autoFocus value={assetCode} onChange={e=>setAssetCode(e.target.value.toUpperCase())} placeholder="LAP-0001 or paste the scanned QR URL" required/></label>
          <label><MapPin size={13}/> Observed location<input value={observedLocation} onChange={e=>setObservedLocation(e.target.value)} placeholder={selected.location||"Actual location"}/></label>
          <label>Physical condition<select value={condition} onChange={e=>setCondition(e.target.value)}><option value="good">Good</option><option value="damaged">Damaged</option><option value="missing_parts">Missing parts</option><option value="not_assessed">Not assessed</option></select></label>
          <label>Notes<input value={notes} onChange={e=>setNotes(e.target.value)} placeholder="Optional observation"/></label>
        </div>
        <div className="register-form-actions"><button className="primary-button" disabled={saving||!assetCode.trim()}>{saving?"Recording…":"Record verification"}</button></div>
      </form>}
      <div className="register-toolbar"><div><h3>Verified assets</h3><p>Each Asset ID can be recorded once per session.</p></div>{selected.status==="open"&&<button className="secondary-button" onClick={()=>void closeSession()} disabled={saving}>Close session</button>}</div>
      {selected.verifications.length===0?<div className="table-message">No physical assets scanned in this session.</div>:<div className="table-scroll"><table className="asset-table"><thead><tr><th>ASSET ID</th><th>EXPECTED LOCATION</th><th>OBSERVED LOCATION</th><th>CONDITION</th><th>VERIFIED BY</th><th>TIME</th></tr></thead><tbody>{selected.verifications.map(row=><tr key={row.id}><td className="asset-code">{row.asset_code}</td><td>{row.expected_location||"—"}</td><td>{row.observed_location||"—"}</td><td>{row.condition.replaceAll("_"," ")}</td><td>{row.verified_by}</td><td>{new Date(row.verified_at).toLocaleString("en-IN")}</td></tr>)}</tbody></table></div>}
    </div>}
    <div className="assignment-note"><ClipboardCheck size={15}/> Verification records are append-only. Scanning records physical presence and condition; it does not alter asset ownership, status or location in the asset register.</div>
  </section>;
}
