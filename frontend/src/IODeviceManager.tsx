import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { HardDrive, Keyboard, Mouse, Plus, Usb } from "lucide-react";
import { apiFetch, openPrintPage } from "./api";
import type { IODeviceRecord } from "./api";

type Props = {
  instance: IPublicClientApplication;
  account: AccountInfo;
  isAdmin: boolean;
};

type DeviceCategory = "keyboard" | "mouse" | "pendrive" | "harddisk";

const categories: { value: DeviceCategory; label: string }[] = [
  { value: "keyboard", label: "Keyboard" },
  { value: "mouse", label: "Mouse" },
  { value: "pendrive", label: "Pendrive" },
  { value: "harddisk", label: "Harddisk" },
];

export default function IODeviceManager({ instance, account, isAdmin }: Props) {
  const [devices, setDevices] = useState<IODeviceRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [showCreate, setShowCreate] = useState(false);
  const [assigning, setAssigning] = useState<IODeviceRecord | null>(null);
  const [category, setCategory] = useState<DeviceCategory>("keyboard");
  const [model, setModel] = useState("");
  const [connectionType, setConnectionType] = useState<"Wired" | "Wireless">("Wired");
  const [make, setMake] = useState("");
  const [storage, setStorage] = useState("");
  const [location, setLocation] = useState("");
  const [department, setDepartment] = useState("");
  const [employeeName, setEmployeeName] = useState("");
  const [employeeId, setEmployeeId] = useState("");
  const [employeeEmail, setEmployeeEmail] = useState("");
  const [majorAssetCode, setMajorAssetCode] = useState("");
  const [saving, setSaving] = useState(false);
  const [lastFormAssetCode, setLastFormAssetCode] = useState("");

  async function refresh() {
    setLoading(true);
    setError("");
    try {
      const rows = await apiFetch<IODeviceRecord[]>(instance, account, "/api/io-devices");
      setDevices(rows);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { void refresh(); }, [account, instance]);

  async function createDevice(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setError("");
    const payload: Record<string, string> = {
      device_category: category,
      model: model.trim(),
      ...(location.trim() ? { location: location.trim() } : {}),
      ...(department.trim() ? { department: department.trim() } : {}),
    };
    if (category === "keyboard" || category === "mouse") {
      payload.connection_type = connectionType;
    } else {
      payload.make = make.trim();
      payload.storage_capacity = storage.trim();
    }
    try {
      await apiFetch<IODeviceRecord>(instance, account, "/api/io-devices", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setShowCreate(false);
      setModel(""); setMake(""); setStorage(""); setLocation(""); setDepartment("");
      await refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSaving(false);
    }
  }

  async function assignDevice(event: React.FormEvent) {
    event.preventDefault();
    if (!assigning) return;
    setSaving(true);
    setError("");
    try {
      await apiFetch(instance, account, `/api/io-devices/${assigning.id}/assign`, {
        method: "POST",
        body: JSON.stringify({
          employee_name: employeeName.trim(),
          employee_id: employeeId.trim() || null,
          employee_email: employeeEmail.trim() || null,
          department: department.trim() || null,
          major_asset_code: majorAssetCode.trim() || null,
        }),
      });
      setLastFormAssetCode(majorAssetCode.trim());
      setAssigning(null);
      setEmployeeName(""); setEmployeeId(""); setEmployeeEmail(""); setMajorAssetCode("");
      await refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSaving(false);
    }
  }

  async function returnDevice(device: IODeviceRecord) {
    if (!window.confirm(`Record return of ${device.asset_code}?`)) return;
    setSaving(true);
    setError("");
    try {
      await apiFetch(instance, account, `/api/io-devices/${device.id}/return`, { method: "POST" });
      await refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSaving(false);
    }
  }

  async function printForm(formType: "assign" | "return" | "surrender", code = lastFormAssetCode) {
    if (!code) {
      setError("Enter or assign an I/O device to a major Asset ID before printing its forms.");
      return;
    }
    try {
      await openPrintPage(instance, account, `/api/io-devices/print/asset/${encodeURIComponent(code)}?form_type=${formType}`);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  const detail = (device: IODeviceRecord) => {
    if (device.device_category === "keyboard" || device.device_category === "mouse") {
      return device.model + (device.connection_type ? ` · ${device.connection_type}` : "");
    }
    return [device.storage_capacity, device.make, device.model].filter(Boolean).join(" · ");
  };

  const Icon = ({ type }: { type: string }) => {
    if (type === "keyboard") return <Keyboard size={17}/>;
    if (type === "mouse") return <Mouse size={17}/>;
    if (type === "pendrive") return <Usb size={17}/>;
    return <HardDrive size={17}/>;
  };

  return <section className="io-manager">
    <div className="io-toolbar">
      <div><h2>I/O Device Inventory</h2><p>Individually identified devices with assignment and return history.</p></div>
      {isAdmin && <button className="primary-button" onClick={() => setShowCreate(!showCreate)}><Plus size={15}/> Add I/O Device</button>}
    </div>
    {error && <div className="error-banner io-error">{error}</div>}
    {showCreate && isAdmin && <form className="io-form-panel" onSubmit={createDevice}>
      <div className="io-form-title">Register I/O device</div>
      <div className="io-form-grid">
        <label>Device category<select value={category} onChange={e => setCategory(e.target.value as DeviceCategory)}>{categories.map(c => <option key={c.value} value={c.value}>{c.label}</option>)}</select></label>
        <label>Model<input required value={model} onChange={e => setModel(e.target.value)} /></label>
        {(category === "keyboard" || category === "mouse") ? <label>Type<select value={connectionType} onChange={e => setConnectionType(e.target.value as "Wired" | "Wireless")}><option>Wired</option><option>Wireless</option></select></label> : <>
          <label>Storage capacity<input required placeholder="e.g. 64 GB / 1 TB" value={storage} onChange={e => setStorage(e.target.value)} /></label>
          <label>Make<input required value={make} onChange={e => setMake(e.target.value)} /></label>
        </>}
        <label>Location (optional)<input value={location} onChange={e => setLocation(e.target.value)} /></label>
        <label>Department (optional)<input value={department} onChange={e => setDepartment(e.target.value)} /></label>
      </div>
      <div className="io-form-actions"><button type="button" className="secondary-button" onClick={() => setShowCreate(false)}>Cancel</button><button className="primary-button" disabled={saving}>{saving ? "Saving…" : "Create Asset ID"}</button></div>
    </form>}
    {assigning && <form className="io-form-panel" onSubmit={assignDevice}>
      <div className="io-form-title">Assign {assigning.asset_code}</div>
      <div className="io-form-grid">
        <label>Employee name<input required value={employeeName} onChange={e => setEmployeeName(e.target.value)} /></label>
        <label>Employee ID<input value={employeeId} onChange={e => setEmployeeId(e.target.value)} /></label>
        <label>Employee email<input type="email" value={employeeEmail} onChange={e => setEmployeeEmail(e.target.value)} /></label>
        <label>Major Asset ID (optional)<input placeholder="e.g. LAP-0001" value={majorAssetCode} onChange={e => setMajorAssetCode(e.target.value)} /></label>
      </div>
      <div className="io-form-actions"><button type="button" className="secondary-button" onClick={() => setAssigning(null)}>Cancel</button><button className="primary-button" disabled={saving}>{saving ? "Saving…" : "Assign device"}</button></div>
    </form>}
    {lastFormAssetCode && <div className="io-print-actions"><span>Forms for {lastFormAssetCode}</span><button onClick={() => printForm("assign")}>Print Assign</button><button onClick={() => printForm("return")}>Print Return</button><button onClick={() => printForm("surrender")}>Print Surrender</button></div>}
    {loading ? <div className="table-message">Loading I/O devices…</div> : devices.length === 0 ? <div className="table-message">No I/O devices registered yet.</div> : <div className="table-scroll"><table className="asset-table io-table">
      <thead><tr><th>ASSET ID</th><th>DEVICE</th><th>DETAILS</th><th>STATUS</th><th>LOCATION</th>{isAdmin && <th>ACTIONS</th>}</tr></thead>
      <tbody>{devices.map(device => <tr key={device.id}>
        <td className="asset-code">{device.asset_code}</td>
        <td><span className="io-device-name"><Icon type={device.device_category}/>{device.device_category}</span></td>
        <td>{detail(device)}</td>
        <td><span className="status-pill">{device.status}</span></td>
        <td>{device.location || "—"}</td>
        {isAdmin && <td className="io-actions">{device.status === "assigned" ? <button onClick={() => returnDevice(device)} disabled={saving}>Record return</button> : <button onClick={() => { setAssigning(device); setDepartment(device.department || ""); }}>Assign</button>}</td>}
      </tr>)}</tbody>
    </table></div>}
  </section>;
}
