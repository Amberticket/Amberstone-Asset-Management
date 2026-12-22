import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { Plus, QrCode, Search } from "lucide-react";
import { apiFetch, openQrLabel } from "./api";
import type { AssetRecord } from "./api";

type Props = {
  instance: IPublicClientApplication;
  account: AccountInfo;
  isAdmin: boolean;
};

type MajorCategory = "Laptop" | "Desktop" | "Tablet" | "Printer" | "Phone";

const categories: MajorCategory[] = ["Laptop", "Desktop", "Tablet", "Printer", "Phone"];

export default function AssetRegister({ instance, account, isAdmin }: Props) {
  const [assets, setAssets] = useState<AssetRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [showCreate, setShowCreate] = useState(false);
  const [saving, setSaving] = useState(false);
  const [category, setCategory] = useState<MajorCategory>("Laptop");
  const [name, setName] = useState("");
  const [make, setMake] = useState("");
  const [model, setModel] = useState("");
  const [serialNumber, setSerialNumber] = useState("");
  const [specification, setSpecification] = useState("");
  const [location, setLocation] = useState("");
  const [department, setDepartment] = useState("");
  const [vendor, setVendor] = useState("");
  const [purchaseDate, setPurchaseDate] = useState("");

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

  useEffect(() => { void refresh(); }, [account, instance, search]);

  async function createAsset(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      await apiFetch<AssetRecord>(instance, account, "/api/assets", {
        method: "POST",
        body: JSON.stringify({
          name: name.trim(),
          category,
          make: make.trim() || null,
          model: model.trim() || null,
          serial_number: serialNumber.trim() || null,
          specification: specification.trim() || null,
          location: location.trim() || null,
          department: department.trim() || null,
          vendor_name: vendor.trim() || null,
          purchase_date: purchaseDate || null,
          status: "stock",
        }),
      });
      setShowCreate(false);
      setName(""); setMake(""); setModel(""); setSerialNumber(""); setSpecification("");
      setLocation(""); setDepartment(""); setVendor(""); setPurchaseDate("");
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
      {isAdmin && <button className="primary-button" onClick={() => setShowCreate(!showCreate)}><Plus size={15}/> Add Asset</button>}
    </div>
    {error && <div className="error-banner">{error}</div>}
    {showCreate && isAdmin && <form className="register-form" onSubmit={createAsset}>
      <h3>Register major asset</h3>
      <div className="register-form-grid">
        <label>Category<select value={category} onChange={e => setCategory(e.target.value as MajorCategory)}>{categories.map(item => <option key={item}>{item}</option>)}</select></label>
        <label>Asset name<input required value={name} onChange={e => setName(e.target.value)} placeholder="e.g. Dell Latitude Laptop" /></label>
        <label>Make<input value={make} onChange={e => setMake(e.target.value)} /></label>
        <label>Model<input value={model} onChange={e => setModel(e.target.value)} /></label>
        <label>Serial number<input value={serialNumber} onChange={e => setSerialNumber(e.target.value)} placeholder="Leave blank to create a reconciliation alert" /></label>
        <label>Purchase date<input type="date" value={purchaseDate} onChange={e => setPurchaseDate(e.target.value)} /></label>
        <label>Location<input value={location} onChange={e => setLocation(e.target.value)} /></label>
        <label>Department<input value={department} onChange={e => setDepartment(e.target.value)} /></label>
        <label>Vendor<input value={vendor} onChange={e => setVendor(e.target.value)} /></label>
        <label className="register-wide">Technical specifications<textarea rows={2} value={specification} onChange={e => setSpecification(e.target.value)} /></label>
      </div>
      <p className="register-hint">Asset ID is generated automatically. Laptop, Desktop and Phone records without serial numbers remain in the register but appear in Reconciliation Alerts. Tablets and Printers are exempt.</p>
      <div className="register-form-actions"><button type="button" className="secondary-button" onClick={() => setShowCreate(false)}>Cancel</button><button className="primary-button" disabled={saving}>{saving ? "Saving…" : "Create Asset"}</button></div>
    </form>}
    <div className="register-search"><Search size={16}/><input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search Asset ID, serial number, make or model" /></div>
    {loading ? <div className="table-message">Loading asset register…</div> : assets.length === 0 ? <div className="table-message">No matching asset records.</div> : <div className="table-scroll"><table className="asset-table">
      <thead><tr><th>ASSET ID</th><th>CATEGORY</th><th>MAKE / MODEL</th><th>SERIAL NUMBER</th><th>STATUS</th><th>ASSIGNED TO</th><th>LOCATION</th><th>QR</th></tr></thead>
      <tbody>{assets.map(asset => <tr key={asset.id}>
        <td className="asset-code">{asset.asset_code}</td><td>{asset.category}</td>
        <td><b>{asset.make || "—"}</b><span>{asset.model || asset.name}</span></td>
        <td>{asset.serial_number || "—"}</td><td><span className="status-pill">{asset.status}</span></td>
        <td>{asset.assigned_employee_name || "Unassigned"}</td><td>{asset.location || "—"}</td>
        <td><button className="qr-button" title="Open printable QR label" onClick={() => printQr(asset)}><QrCode size={16}/></button></td>
      </tr>)}</tbody>
    </table></div>}
  </section>;
}
