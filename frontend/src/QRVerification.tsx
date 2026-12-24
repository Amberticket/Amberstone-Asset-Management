import { useEffect, useMemo, useRef, useState } from "react";
import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { Download, FileImage, FileText, QrCode, Search } from "lucide-react";
import { apiFetch, downloadAssetQr } from "./api";
import type { AssetRecord } from "./api";

export default function QRVerification({ instance, account }: {
  instance: IPublicClientApplication;
  account: AccountInfo;
}) {
  const accountKey = account.homeAccountId || account.localAccountId || account.username;
  const accountRef = useRef(account);
  accountRef.current = account;
  const [assets, setAssets] = useState<AssetRecord[]>([]);
  const [search, setSearch] = useState("");
  const [selectedId, setSelectedId] = useState("");
  const [loading, setLoading] = useState(true);
  const [downloading, setDownloading] = useState<"png" | "pdf" | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    setLoading(true);
    apiFetch<AssetRecord[]>(instance, accountRef.current, "/api/assets?limit=500")
      .then(rows => { if (active) { setAssets(rows); setSelectedId(current => current || rows[0]?.id || ""); } })
      .catch(e => { if (active) setError((e as Error).message); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [instance, accountKey]);

  const filtered = useMemo(() => {
    const term = search.trim().toLowerCase();
    if (!term) return assets;
    return assets.filter(asset => [asset.asset_code, asset.name, asset.make, asset.model, asset.serial_number, asset.assigned_employee_name]
      .some(value => value?.toLowerCase().includes(term)));
  }, [assets, search]);
  const selected = assets.find(asset => asset.id === selectedId) ?? null;

  async function download(format: "png" | "pdf") {
    if (!selected) return;
    setDownloading(format);
    setError("");
    try {
      await downloadAssetQr(instance, accountRef.current, selected.id, selected.asset_code, format);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setDownloading(null);
    }
  }

  return <section className="qr-verification-panel">
    <div className="qr-verification-icon"><QrCode size={26}/></div>
    <h2>Asset QR Code Generator</h2>
    <p>Select an asset already registered in the database. Its QR code opens the asset's read-only information page when scanned.</p>
    {error && <div className="error-banner">{error}</div>}
    <div className="register-search"><Search size={16}/><input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search Asset ID, serial, make, model or employee" /></div>
    <label>Choose asset
      <select value={selectedId} onChange={e => setSelectedId(e.target.value)} disabled={loading || filtered.length === 0}>
        {filtered.length === 0 ? <option value="">No matching assets</option> : filtered.map(asset =>
          <option key={asset.id} value={asset.id}>{asset.asset_code} · {asset.name}</option>
        )}
      </select>
    </label>
    {loading ? <div className="table-message">Loading registered assets…</div> : selected ? <div className="qr-selected-asset">
      <span className="asset-code">{selected.asset_code}</span>
      <h3>{selected.name}</h3>
      <p>{[selected.make, selected.model, selected.serial_number].filter(Boolean).join(" · ") || selected.category}</p>
      <div className="register-form-actions">
        <button className="primary-button" onClick={() => void download("pdf")} disabled={downloading !== null}>
          <FileText size={15}/>{downloading === "pdf" ? "Preparing PDF…" : "Download print-ready PDF"}
        </button>
        <button className="secondary-button" onClick={() => void download("png")} disabled={downloading !== null}>
          <FileImage size={15}/>{downloading === "png" ? "Preparing image…" : "Download PNG"}
        </button>
      </div>
    </div> : <div className="table-message">No registered assets are available to generate QR codes.</div>}
    <div className="excel-safety-note"><Download size={17}/><span>The PDF is formatted as a compact 90 × 65 mm asset label. Print it and attach it to the corresponding physical asset.</span></div>
  </section>;
}
