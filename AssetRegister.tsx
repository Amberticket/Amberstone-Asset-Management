import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { History, Laptop, Monitor, Tablet, Printer, Smartphone, Pencil, Plus, QrCode, Search } from "lucide-react";
import { apiFetch, openQrLabel } from "./api";
import type { AssetRecord, DashboardSummary } from "./api";

type Props = {
  instance: IPublicClientApplication;
  account: AccountInfo;
  isAdmin: boolean;
  initialSearch?: string;
  initialStatus?: string;
};

type MajorCategory = "Laptop" | "Desktop" | "Tablet" | "Printer" | "Phone";
const categories: MajorCategory[] = ["Laptop", "Desktop", "Tablet", "Printer", "Phone"];
const statuses = ["Active", "Stock", "Backup stock", "Fresh stock", "Repair", "Scrap"];

function normaliseCategory(value: string): MajorCategory {
  const key = value.toLowerCase();
  if (key.includes("desktop")) return "Desktop";
  if (key.includes("tablet") || key.includes("tab")) return "Tablet";
  if (key.includes("printer") || key.includes("scanner")) return "Printer";
  if (key.includes("phone")) return "Phone";
  return "Laptop";
}

export default function AssetRegister({ instance, account, isAdmin, initialSearch = "", initialStatus = "" }: Props) {
  const accountKey = account.homeAccountId || account.localAccountId || account.username;
  const accountRef = useRef(account);
  accountRef.current = account;
  const [assets, setAssets] = useState<AssetRecord[]>([]);
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [filterCategory, setFilterCategory] = useState("");
  const [filterStatus, setFilterStatus] = useState("");
  const [selectedAsset, setSelectedAsset] = useState<AssetRecord | null>(null);
  const [assetHistory, setAssetHistory] = useState<Array<{id:string;actor_email:string;action:string;created_at:string;before:Record<string,unknown>|null;after:Record<string,unknown>|null}>>([]);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [showForm, setShowForm] = useState(false);
  const [editing, setEditing] = useState<AssetRecord | null>(null);
  const [saving, setSaving] = useState(false);
  const [category, setCategory] = useState<MajorCategory>("Laptop");
  const [make, setMake] = useState("");
  const [model, setModel] = useState("");
  const [serialNumber, setSerialNumber] = useState("");
  const [operatingSystem, setOperatingSystem] = useState("");
  const [encryption, setEncryption] = useState("");
  const [specification, setSpecification] = useState("");
  const [location, setLocation] = useState("");
  const [department, setDepartment] = useState("");
  const [vendor, setVendor] = useState("");
  const [purchaseDate, setPurchaseDate] = useState("");
  const [assetStatus, setAssetStatus] = useState("Stock");

  async function refresh() {
    setLoading(true);
    setError("");
    try {
      const params = new URLSearchParams({ limit: "500" });
      if (search.trim()) params.set("search", search.trim());
      if (filterCategory) params.set("category", filterCategory);
      if (filterStatus) params.set("status", filterStatus);
      setAssets(await apiFetch<AssetRecord[]>(instance, accountRef.current, `/api/assets?${params.toString()}`));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { if (initialSearch) setSearch(initialSearch); }, [initialSearch]);
  useEffect(() => { if (initialStatus) setFilterStatus(initialStatus); }, [initialStatus]);
  useEffect(() => {
    let active = true;
    apiFetch<DashboardSummary>(instance, accountRef.current, "/api/dashboard/summary")
      .then(data => { if (active) setSummary(data); })
      .catch(() => undefined);
    return () => { active = false; };
  }, [accountKey, instance]);
  useEffect(() => { void refresh(); }, [accountKey, instance, search, filterCategory, filterStatus]);

  function resetForm() {
    setEditing(null); setCategory("Laptop"); setMake(""); setModel("");
    setSerialNumber(""); setOperatingSystem(""); setEncryption(""); setSpecification(""); setLocation(""); setDepartment("");
    setVendor(""); setPurchaseDate(""); setAssetStatus("Stock");
  }

  function startEdit(asset: AssetRecord) {
    setEditing(asset);
    setCategory(normaliseCategory(asset.category));
    setMake(asset.make || "");
    setModel(asset.model || "");
    setSerialNumber(asset.serial_number || "");
    setOperatingSystem(asset.operating_system || "");
    setEncryption(asset.encryption || "");
    setSpecification(asset.specification || "");
    setLocation(asset.location || "");
    setDepartment(asset.department || "");
    setVendor(asset.vendor_name || "");
    setPurchaseDate(asset.purchase_date || "");
    setAssetStatus(asset.status || "Stock");
    setShowForm(true);
  }

  async function saveAsset(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setError("");
    const payload = {
      name: [make.trim(), model.trim()].filter(Boolean).join(" ") || category,
      category,
      make: make.trim() || null,
      model: model.trim() || null,
      serial_number: serialNumber.trim() || null,
      operating_system: operatingSystem.trim() || null,
      encryption: encryption.trim() || null,
      specification: specification.trim() || null,
      location: location.trim() || null,
      department: department.trim() || null,
      vendor_name: vendor.trim() || null,
      purchase_date: purchaseDate || null,
      status: assetStatus,
    };
    try {
      if (editing) {
        await apiFetch<AssetRecord>(instance, account, `/api/assets/${editing.id}`, {
          method: "PATCH",
          body: JSON.stringify(payload),
        });
      } else {
        await apiFetch<AssetRecord>(instance, account, "/api/assets", {
          method: "POST",
          body: JSON.stringify(payload),
        });
      }
      setShowForm(false);
      resetForm();
      await refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSaving(false);
    }
  }

  async function openAssetHistory(asset: AssetRecord) {
    setSelectedAsset(asset); setHistoryOpen(true); setHistoryLoading(true); setAssetHistory([]);
    try {
      const rows = await apiFetch<typeof assetHistory>(instance, account, `/api/audit-events?entity_id=${encodeURIComponent(asset.id)}&limit=100&offset=0`);
      setAssetHistory(rows);
    } catch (e) { setError((e as Error).message); }
    finally { setHistoryLoading(false); }
  }

  async function printQr(asset: AssetRecord) {
    try {
      await openQrLabel(instance, account, asset.id, asset.asset_code);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return <section className="asset-register-panel">
    <div className="register-toolbar">
      <div><h2>Asset Register</h2><p>Permanent Asset IDs with separate manufacturer serial numbers.</p></div>
      {isAdmin && <button className="primary-button" onClick={() => { if (showForm) resetForm(); setShowForm(!showForm); }}><Plus size={15}/> Add Asset</button>}
    </div>
    {error && <div className="error-banner">{error}</div>}
    {showForm && isAdmin && <form className="register-form" onSubmit={saveAsset}>
      <h3>{editing ? `Edit ${editing.asset_code}` : "Register major asset"}</h3>
      <div className="register-form-grid">
        <label>Category<select value={category} disabled={Boolean(editing)} onChange={e => setCategory(e.target.value as MajorCategory)}>{categories.map(item => <option key={item}>{item}</option>)}</select></label>
        <label>Make<input value={make} onChange={e => setMake(e.target.value)} /></label>
        <label>Model<input value={model} onChange={e => setModel(e.target.value)} /></label>
        <label>Serial number<input required={["Laptop", "Desktop", "Phone"].includes(category)} value={serialNumber} onChange={e => setSerialNumber(e.target.value)} placeholder={["Laptop", "Desktop", "Phone"].includes(category) ? "Manufacturer serial number (required)" : "Optional for Tabs and Printers"} /></label>
        <label>Operating system<input value={operatingSystem} onChange={e => setOperatingSystem(e.target.value)} /></label>
        <label>Encryption<input value={encryption} onChange={e => setEncryption(e.target.value)} /></label>
        <label>Status<select value={assetStatus} onChange={e => setAssetStatus(e.target.value)}>{statuses.map(item => <option key={item}>{item}</option>)}</select></label>
        <label>Purchase date<input type="date" value={purchaseDate} onChange={e => setPurchaseDate(e.target.value)} /></label>
        <label>Location<input value={location} onChange={e => setLocation(e.target.value)} /></label>
        <label>Department<input value={department} onChange={e => setDepartment(e.target.value)} /></label>
        <label>Vendor<input value={vendor} onChange={e => setVendor(e.target.value)} /></label>
        <label className="register-wide">Technical specifications<textarea rows={2} value={specification} onChange={e => setSpecification(e.target.value)} /></label>
      </div>
      <p className="register-hint">Asset ID is generated automatically and cannot be changed. Manufacturer serial numbers are mandatory for Laptop, Desktop and Phone. Tabs and Printers are exempt.</p>
      <div className="register-form-actions"><button type="button" className="secondary-button" onClick={() => { setShowForm(false); resetForm(); }}>Cancel</button><button className="primary-button" disabled={saving}>{saving ? "Saving…" : editing ? "Save changes" : "Create Asset"}</button></div>
    </form>}
    <div className="section-heading"><div><h2>Asset categories</h2><p>Select a category to view matching records from the asset database.</p></div></div>
    <div className="category-grid asset-register-category-grid">
      {[
        { label: "Laptop", filter: "Laptop", icon: Laptop, count: summary?.categories?.Laptop },
        { label: "Desktop", filter: "Desktop", icon: Monitor, count: summary?.categories?.Desktop },
        { label: "Tab", filter: "Tabs", icon: Tablet, count: summary?.categories?.Tabs },
        { label: "Printers", filter: "Printers", icon: Printer, count: summary?.categories?.Printers },
        { label: "Phone", filter: "Phone", icon: Smartphone, count: summary?.categories?.Phone },
      ].map(item => <button type="button" className={`category-card ${filterCategory === item.filter ? "category-card-selected" : ""}`} key={item.label} onClick={() => setFilterCategory(current => current === item.filter ? "" : item.filter)}>
        <div className="category-icon"><item.icon size={23}/></div><div className="category-copy"><h3>{item.label}</h3><p>Open category register</p></div><div className="category-arrow">↗</div>
        <div className="category-count">{item.count ?? "—"} <span>assets</span></div>
      </button>)}
    </div>
    <div className="asset-filter-bar">
      <label>Category<select value={filterCategory} onChange={e => setFilterCategory(e.target.value)}><option value="">All categories</option>{categories.map(item => <option key={item} value={item === "Tablet" ? "Tabs" : item === "Printer" ? "Printers" : item}>{item}</option>)}</select></label>
      <label>Status<select value={filterStatus} onChange={e => setFilterStatus(e.target.value)}><option value="">All statuses</option>{statuses.map(item => <option key={item} value={item}>{item}</option>)}</select></label>
    </div>
    <div className="register-search"><Search size={16}/><input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search Asset ID, serial number, make or model" /></div>
    {loading ? <div className="table-message">Loading asset register…</div> : assets.length === 0 ? <div className="table-message">No matching asset records.</div> : <div className="table-scroll"><table className="asset-table">
      <thead><tr><th>ASSET ID</th><th>CATEGORY</th><th>MAKE / MODEL</th><th>SERIAL NUMBER</th><th>STATUS</th><th>ASSIGNED TO</th><th>LOCATION</th>{isAdmin && <th>ACTIONS</th>}<th>HISTORY</th><th>QR</th></tr></thead>
      <tbody>{assets.map(asset => <tr key={asset.id} className={selectedAsset?.id === asset.id ? "asset-row-selected" : ""} onClick={() => setSelectedAsset(selectedAsset?.id === asset.id ? null : asset)}>
        <td className="asset-code">{asset.asset_code}</td><td>{asset.category}</td>
        <td><b>{asset.make || "—"}</b><span>{asset.model || "—"}</span></td>
        <td>{asset.serial_number || "—"}</td><td><span className="status-pill">{asset.status}</span></td>
        <td>{asset.assigned_employee_name || "Unassigned"}</td><td>{asset.location || "—"}</td>
        {isAdmin && <td onClick={e => e.stopPropagation()}><button className="qr-button" title="Edit asset details" onClick={() => startEdit(asset)}><Pencil size={15}/></button></td>}
        <td onClick={e => e.stopPropagation()}><button className="qr-button" title="View asset history" onClick={() => void openAssetHistory(asset)}><History size={15}/></button></td>
        <td onClick={e => e.stopPropagation()}><button className="qr-button" title="Open printable QR label" onClick={() => printQr(asset)}><QrCode size={16}/></button></td>
      </tr>)}</tbody>
    </table></div>}
    {selectedAsset && <div className="asset-detail-panel">
      <div className="asset-detail-heading"><div><span>ASSET DETAILS</span><h3>{selectedAsset.asset_code}</h3></div><button className="secondary-button" onClick={() => setSelectedAsset(null)}>Close</button></div>
      <div className="asset-detail-grid">
        <div><span>Category</span><b>{selectedAsset.category}</b></div>
        <div><span>Make / Model</span><b>{[selectedAsset.make,selectedAsset.model].filter(Boolean).join(" · ") || "—"}</b></div>
        <div><span>Serial number</span><b>{selectedAsset.serial_number || "—"}</b></div><div><span>Device name</span><b>{selectedAsset.desktop_name || "—"}</b></div>
        <div><span>Status</span><b>{selectedAsset.status}</b></div><div><span>Assigned employee</span><b>{selectedAsset.assigned_employee_name || "Unassigned"}</b></div>
        <div><span>Employee ID</span><b>{selectedAsset.assigned_employee_id || "—"}</b></div><div><span>Employee email</span><b>{selectedAsset.assigned_employee_email || "—"}</b></div>
        <div><span>Department</span><b>{selectedAsset.department || "—"}</b></div><div><span>Location</span><b>{selectedAsset.location || "—"}</b></div>
        <div><span>Operating system</span><b>{selectedAsset.operating_system || "—"}</b></div><div><span>Encryption</span><b>{selectedAsset.encryption || "—"}</b></div><div><span>Configuration</span><b>{selectedAsset.specification || "—"}</b></div><div><span>Purchase date</span><b>{selectedAsset.purchase_date || "—"}</b></div><div><span>Warranty expiry</span><b>{selectedAsset.warranty_expiry || "—"}</b></div><div><span>Vendor</span><b>{selectedAsset.vendor_name || "—"}</b></div>
      </div>
      <button className="secondary-button asset-history-link" onClick={() => void openAssetHistory(selectedAsset)}><History size={14}/> View change history</button>
    </div>}
    {historyOpen && selectedAsset && <div className="asset-history-panel">
      <div className="asset-detail-heading"><div><span>CHANGE HISTORY</span><h3>{selectedAsset.asset_code}</h3></div><button className="secondary-button" onClick={() => setHistoryOpen(false)}>Close</button></div>
      {historyLoading ? <p>Loading asset history…</p> : assetHistory.length === 0 ? <p>No recorded changes for this asset yet.</p> : assetHistory.map(event => <div className="asset-history-event" key={event.id}>
        <div><b>{event.action.replaceAll("_"," ")}</b><span>{new Date(event.created_at).toLocaleString("en-IN")} · {event.actor_email}</span></div>
        <details><summary>Before / after</summary><pre>{JSON.stringify({before:event.before,after:event.after},null,2)}</pre></details>
      </div>)}
    </div>}
  </section>;
}
