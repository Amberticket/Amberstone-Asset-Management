import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { Pencil, Plus, QrCode, Search } from "lucide-react";
import { apiFetch, openQrLabel } from "./api";
import type { AssetRecord } from "./api";

type Props = {
  instance: IPublicClientApplication;
  account: AccountInfo;
  isAdmin: boolean;
  initialSearch?: string;
};

type MajorCategory = "Laptop" | "Desktop" | "Tablet" | "Printer" | "Phone";
const categories: MajorCategory[] = ["Laptop", "Desktop", "Tablet", "Printer", "Phone"];
const statuses = ["Active", "Stock", "Backup stock", "Repair", "Scrap"];

function normaliseCategory(value: string): MajorCategory {
  const key = value.toLowerCase();
  if (key.includes("desktop")) return "Desktop";
  if (key.includes("tablet") || key.includes("tab")) return "Tablet";
  if (key.includes("printer") || key.includes("scanner")) return "Printer";
  if (key.includes("phone")) return "Phone";
  return "Laptop";
}

export default function AssetRegister({ instance, account, isAdmin, initialSearch = "" }: Props) {
  const [assets, setAssets] = useState<AssetRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [editing, setEditing] = useState<AssetRecord | null>(null);
  const [saving, setSaving] = useState(false);
  const [category, setCategory] = useState<MajorCategory>("Laptop");
  const [name, setName] = useState("");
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
      const query = `/api/assets?limit=500${search.trim() ? `&search=${encodeURIComponent(search.trim())}` : ""}`;
      setAssets(await apiFetch<AssetRecord[]>(instance, account, query));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { if (initialSearch) setSearch(initialSearch); }, [initialSearch]);
  useEffect(() => { void refresh(); }, [account, instance, search]);

  function resetForm() {
    setEditing(null); setCategory("Laptop"); setName(""); setMake(""); setModel("");
    setSerialNumber(""); setOperatingSystem(""); setEncryption(""); setSpecification(""); setLocation(""); setDepartment("");
    setVendor(""); setPurchaseDate(""); setAssetStatus("Stock");
  }

  function startEdit(asset: AssetRecord) {
    setEditing(asset);
    setCategory(normaliseCategory(asset.category));
    setName(asset.name);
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
      name: name.trim(),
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
        <label>Asset name<input required value={name} onChange={e => setName(e.target.value)} placeholder="e.g. Dell Latitude Laptop" /></label>
        <label>Make<input value={make} onChange={e => setMake(e.target.value)} /></label>
        <label>Model<input value={model} onChange={e => setModel(e.target.value)} /></label>
        <label>Serial number<input value={serialNumber} onChange={e => setSerialNumber(e.target.value)} placeholder="Leave blank to create a reconciliation alert" /></label>
        <label>Operating system<input value={operatingSystem} onChange={e => setOperatingSystem(e.target.value)} /></label>
        <label>Encryption<input value={encryption} onChange={e => setEncryption(e.target.value)} /></label>
        <label>Status<select value={assetStatus} onChange={e => setAssetStatus(e.target.value)}>{statuses.map(item => <option key={item}>{item}</option>)}</select></label>
        <label>Purchase date<input type="date" value={purchaseDate} onChange={e => setPurchaseDate(e.target.value)} /></label>
        <label>Location<input value={location} onChange={e => setLocation(e.target.value)} /></label>
        <label>Department<input value={department} onChange={e => setDepartment(e.target.value)} /></label>
        <label>Vendor<input value={vendor} onChange={e => setVendor(e.target.value)} /></label>
        <label className="register-wide">Technical specifications<textarea rows={2} value={specification} onChange={e => setSpecification(e.target.value)} /></label>
      </div>
      <p className="register-hint">Asset ID is generated automatically and cannot be changed. Laptop, Desktop and Phone records without serial numbers remain in the register but appear in Reconciliation Alerts. Tablets and Printers are exempt.</p>
      <div className="register-form-actions"><button type="button" className="secondary-button" onClick={() => { setShowForm(false); resetForm(); }}>Cancel</button><button className="primary-button" disabled={saving}>{saving ? "Saving…" : editing ? "Save changes" : "Create Asset"}</button></div>
    </form>}
    <div className="register-search"><Search size={16}/><input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search Asset ID, serial number, make or model" /></div>
    {loading ? <div className="table-message">Loading asset register…</div> : assets.length === 0 ? <div className="table-message">No matching asset records.</div> : <div className="table-scroll"><table className="asset-table">
      <thead><tr><th>ASSET ID</th><th>CATEGORY</th><th>MAKE / MODEL</th><th>SERIAL NUMBER</th><th>STATUS</th><th>ASSIGNED TO</th><th>LOCATION</th>{isAdmin && <th>ACTIONS</th>}<th>QR</th></tr></thead>
      <tbody>{assets.map(asset => <tr key={asset.id}>
        <td className="asset-code">{asset.asset_code}</td><td>{asset.category}</td>
        <td><b>{asset.make || "—"}</b><span>{asset.model || asset.name}</span></td>
        <td>{asset.serial_number || "—"}</td><td><span className="status-pill">{asset.status}</span></td>
        <td>{asset.assigned_employee_name || "Unassigned"}</td><td>{asset.location || "—"}</td>
        {isAdmin && <td><button className="qr-button" title="Edit asset details" onClick={() => startEdit(asset)}><Pencil size={15}/></button></td>}
        <td><button className="qr-button" title="Open printable QR label" onClick={() => printQr(asset)}><QrCode size={16}/></button></td>
      </tr>)}</tbody>
    </table></div>}
  </section>;
}
