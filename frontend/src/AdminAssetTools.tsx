import { useState } from "react";
import type { FormEvent } from "react";
import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { Box, BrainCircuit, FileSpreadsheet, Search, Sparkles } from "lucide-react";
import { apiFetch } from "./api";
import ExcelReconciliation from "./ExcelReconciliation";
import type { AssetRecord } from "./api";

type ToolSection = "Asset Intelligence" | "Excel Reconciliation" | "Technical Asset Profile" | "3D Asset Explorer";

export default function AdminAssetTools({ section, instance, account }: {
  section: ToolSection;
  instance: IPublicClientApplication;
  account: AccountInfo;
}) {
  const [assetCode, setAssetCode] = useState("");
  const [asset, setAsset] = useState<AssetRecord | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function lookupAsset(event: FormEvent) {
    event.preventDefault();
    if (!assetCode.trim()) return;
    setLoading(true); setError(""); setAsset(null);
    try {
      const rows = await apiFetch<AssetRecord[]>(instance, account, `/api/assets?search=${encodeURIComponent(assetCode.trim())}&limit=10`);
      const match = rows.find(row => row.asset_code.toLowerCase() === assetCode.trim().toLowerCase());
      if (!match) throw new Error("No exact Asset ID match found.");
      setAsset(match);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  const descriptions: Record<ToolSection, string> = {
    "Asset Intelligence": "Research the exact manufacturer and model, with source links and a review trail before any data is accepted.",
    "Excel Reconciliation": "Compare source workbook values with verified manufacturer information without overwriting original Excel data.",
    "Technical Asset Profile": "Review structured hardware, operating system, encryption and approved component specifications.",
    "3D Asset Explorer": "Explore a model-specific 3D representation only when the exact product identity and a suitable model are verified.",
  };

  const Icon = section === "Asset Intelligence" ? BrainCircuit : section === "Excel Reconciliation" ? FileSpreadsheet : section === "Technical Asset Profile" ? Sparkles : Box;

  if (section === "Excel Reconciliation") return <ExcelReconciliation instance={instance} account={account} />;

  return <section className="admin-tools-panel">
    <div className="admin-tool-heading"><div className="admin-tool-icon"><Icon size={22}/></div><div><h2>{section}</h2><p>{descriptions[section]}</p></div></div>
    {section === "3D Asset Explorer" ? <div className="admin-tool-placeholder"><Box size={34}/><h3>Model-specific 3D view</h3><p>No 3D model is published yet. A model will be shown only after the exact make/model is matched against the Excel source and a suitable verified 3D asset is available. Generic visuals will be labelled illustrative.</p></div> :
      section === "Excel Reconciliation" ? <div className="admin-tool-placeholder"><FileSpreadsheet size={34}/><h3>Source-first reconciliation</h3><p>Use the SharePoint Excel Import preview and Reconciliation Alerts workspaces to identify missing and duplicate serial numbers. Manufacturer comparison will be added as a separate reviewed layer; source workbook values remain unchanged.</p></div> :
      <><form className="admin-tool-search" onSubmit={lookupAsset}><label>Major Asset ID<input value={assetCode} onChange={e => setAssetCode(e.target.value.toUpperCase())} placeholder="e.g. LAP-0001" required /></label><button className="primary-button" disabled={loading}><Search size={14}/>{loading ? "Searching…" : "Find asset"}</button></form>
      {error && <div className="error-banner">{error}</div>}
      {asset && <div className="technical-profile">
        <div className="profile-id"><span>ASSET ID</span><strong>{asset.asset_code}</strong></div>
        <div className="profile-grid">
          <div><span>Category</span><b>{asset.category}</b></div>
          <div><span>Make</span><b>{asset.make || "Not recorded"}</b></div>
          <div><span>Model</span><b>{asset.model || "Not recorded"}</b></div>
          <div><span>Serial number</span><b>{asset.serial_number || "Missing — reconciliation alert"}</b></div>
          <div><span>Configuration</span><b>{asset.specification || "Not recorded"}</b></div>
          <div><span>Operating system</span><b>{asset.operating_system || "Not recorded"}</b></div>
          <div><span>Encryption</span><b>{asset.encryption || "Not recorded"}</b></div>
        </div>
        <div className="admin-tool-placeholder compact"><h3>{section === "Asset Intelligence" ? "Manufacturer research not yet verified" : "Technical profile from source records"}</h3><p>{section === "Asset Intelligence" ? "Only official manufacturer documentation and traceable sources will be accepted. Research results will remain separate from source values until Global Admin approval." : "This profile currently reflects the portal's approved source fields. Manufacturer-derived component details will be added with citations and confidence labels."}</p></div>
      </div>}
      </>}
  </section>;
}
