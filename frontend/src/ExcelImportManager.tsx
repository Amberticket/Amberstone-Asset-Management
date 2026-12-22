import { useState } from "react";
import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { FileSpreadsheet, RefreshCw, ShieldCheck } from "lucide-react";
import { apiFetch } from "./api";

type Preview = {
  workbook_sha256: string;
  asset_rows: number;
  category_counts: Record<string, number>;
  missing_required_serial_count: number;
  missing_required_serial_rows: { row_number: number; category: string; make: string | null; model: string | null }[];
  duplicate_serial_groups: { serial_number: string; row_numbers: number[]; count: number }[];
  unsupported_category_rows: { row_number: number; category: string | null }[];
  will_not_delete_existing_assets: boolean;
  source_workbook_is_read_only: boolean;
};

type CommitResult = {
  status: string;
  workbook_sha256: string;
  asset_rows: number;
  created: number;
  updated: number;
  unchanged: number;
  unsupported_category_rows: number;
  existing_assets_deleted: number;
};

export default function ExcelImportManager({ instance, account }: {
  instance: IPublicClientApplication;
  account: AccountInfo;
}) {
  const [preview, setPreview] = useState<Preview | null>(null);
  const [result, setResult] = useState<CommitResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function runPreview() {
    setLoading(true); setError(""); setResult(null);
    try {
      setPreview(await apiFetch<Preview>(instance, account, "/api/admin/imports/excel/preview"));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  async function commitImport() {
    if (!preview) return;
    if (!window.confirm("Import the SharePoint workbook into the portal? Existing assets will not be deleted.")) return;
    setLoading(true); setError("");
    try {
      const committed = await apiFetch<CommitResult>(instance, account, "/api/admin/imports/excel/commit", {
        method: "POST",
        body: JSON.stringify({
          expected_workbook_sha256: preview.workbook_sha256,
          expected_asset_rows: preview.asset_rows,
        }),
      });
      setResult(committed);
      setPreview(null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  return <section className="excel-import-panel">
    <div className="register-toolbar">
      <div><h2>SharePoint Excel Import</h2><p>Read the approved workbook, preview reconciliation issues, then import the validated rows.</p></div>
      <button className="primary-button" onClick={runPreview} disabled={loading}><RefreshCw size={14}/> {loading ? "Working…" : "Preview workbook"}</button>
    </div>
    {error && <div className="error-banner">{error}</div>}
    <div className="excel-safety-note"><ShieldCheck size={17}/><span>The workbook is read-only. Original Excel values are preserved in the portal's source record. Existing portal assets are never deleted by this import.</span></div>
    {preview && <>
      <div className="excel-stats">
        <div><span>Rows ready</span><strong>{preview.asset_rows}</strong></div>
        {Object.entries(preview.category_counts).map(([name, count]) => <div key={name}><span>{name}</span><strong>{count}</strong></div>)}
        <div><span>Missing required serial</span><strong>{preview.missing_required_serial_count}</strong></div>
        <div><span>Duplicate serial groups</span><strong>{preview.duplicate_serial_groups.length}</strong></div>
      </div>
      {preview.missing_required_serial_rows.length > 0 && <div className="excel-issue-list"><h3>Missing serial number — excluded from eligible totals</h3>{preview.missing_required_serial_rows.map(row => <div key={row.row_number}>Excel row {row.row_number} · {row.category} · {[row.make, row.model].filter(Boolean).join(" ")}</div>)}</div>}
      {preview.duplicate_serial_groups.length > 0 && <div className="excel-issue-list"><h3>Duplicate serial numbers</h3>{preview.duplicate_serial_groups.map(group => <div key={group.serial_number}>{group.serial_number} · rows {group.row_numbers.join(", ")} · {group.count} records</div>)}</div>}
      {preview.unsupported_category_rows.length > 0 && <div className="excel-issue-list"><h3>Rows needing category mapping</h3>{preview.unsupported_category_rows.map(row => <div key={row.row_number}>Excel row {row.row_number} · {row.category || "Blank category"}</div>)}</div>}
      <div className="excel-commit-bar"><span>Workbook fingerprint: <code>{preview.workbook_sha256.slice(0, 16)}…</code></span><button className="primary-button" onClick={commitImport} disabled={loading}>Import {preview.asset_rows} rows</button></div>
    </>}
    {result && <div className="excel-result"><h3>Import completed</h3><div className="excel-stats">
      <div><span>Created</span><strong>{result.created}</strong></div>
      <div><span>Updated</span><strong>{result.updated}</strong></div>
      <div><span>Unchanged</span><strong>{result.unchanged}</strong></div>
      <div><span>Deleted</span><strong>{result.existing_assets_deleted}</strong></div>
    </div><p>Refresh the Asset Register and Reconciliation Alerts to review the imported data.</p></div>}
    {!preview && !result && <div className="table-message"><FileSpreadsheet size={26}/><p>No workbook preview loaded. Select Preview workbook to read the current SharePoint source.</p></div>}
  </section>;
}
