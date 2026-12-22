import { useState } from "react";
import type { FormEvent } from "react";
import { ExternalLink, QrCode } from "lucide-react";
import { openPublicAssetPage } from "./api";

export default function QRVerification() {
  const [assetCode, setAssetCode] = useState("");
  const [error, setError] = useState("");

  function openPage(event: FormEvent) {
    event.preventDefault();
    if (!assetCode.trim()) return;
    try {
      setError("");
      openPublicAssetPage(assetCode);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return <section className="qr-verification-panel">
    <div className="qr-verification-icon"><QrCode size={26}/></div>
    <h2>QR Asset Verification</h2>
    <p>Open the public, read-only static asset page using an Asset ID. Assigned-user details and asset status are never displayed on this page.</p>
    <form onSubmit={openPage}>
      <label>Asset ID<input value={assetCode} onChange={e => setAssetCode(e.target.value.toUpperCase())} placeholder="e.g. LAP-0001" required /></label>
      <button className="primary-button"><ExternalLink size={15}/> Open public asset page</button>
    </form>
    {error && <div className="error-banner">{error}</div>}
  </section>;
}
