import { useState } from "react";
import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { FileSpreadsheet, RefreshCw } from "lucide-react";
import { apiFetch } from "./api";

type Result = {
  workbook_sha256: string;
  workbook_rows: number;
  new_rows: Array<{ row_number: number; source_key: string; category: string; make: string | null; model: string | null; serial_number: string | null }>;
  changed_rows: Array<{ row_number: number; asset_code: string; source_key: string; differences: Record<string, { workbook: unknown; portal: unknown }> }>;
  unchanged_rows: number;
  portal_source_rows_absent_from_workbook: Array<{ asset_code: string; source_key: string }>;
  missing_required_serial_rows: Array<{ row_number: number; category: string; make: string | null; model: string | null }>;
  duplicate_serial_groups: Array<{ serial_number: string; row_numbers: number[] }>;
  unsupported_category_rows: Array<{ row_number: number; category: string | null }>;
  read_only: boolean;
  changes_committed: boolean;
};

export default function ExcelReconciliation({ instance, account }: { instance: IPublicClientApplication; account: AccountInfo }) {
  const [result, setResult] = useState<Result | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function run() {
    setLoading(true); setError(""); setResult(null);
    try { setResult(await apiFetch<Result>(instance, account, "/api/admin/imports/excel/reconciliation")); }
    catch (e) { setError((e as Error).message); }
    finally { setLoading(false); }
  }

  return <section className="admin-tools-panel">
    <div className="admin-tool-heading"><div className="admin-tool-icon"><FileSpreadsheet size={22}/></div><div><h2>Excel Reconciliation</h2><p>Compare the current SharePoint workbook with imported portal records. This is read-only and never edits the workbook or portal data.</p></div></div>
    <button className="primary-button" onClick={() => void run()} disabled={loading}><RefreshCw size={14}/>{loading ? "Comparing…" : "Run reconciliation"}</button>
    {error && <div className="error-banner">{error}</div>}
    {result && <>
      <div className="excel-stats">
        <div><span>Workbook rows</span><strong>{result.workbook_rows}</strong></div>
        <div><span>New rows</span><strong>{result.new_rows.length}</strong></div>
        <div><span>Changed rows</span><strong>{result.changed_rows.length}</strong></div>
        <div><span>Unchanged rows</span><strong>{result.unchanged_rows}</strong></div>
        <div><span>Portal rows absent from workbook</span><strong>{result.portal_source_rows_absent_from_workbook.length}</strong></div>
      </div>
      {result.new_rows.length > 0 && <div className="excel-issue-list"><h3>Workbook rows not yet imported</h3>{result.new_rows.map(row => <div key={row.source_key}>Row {row.row_number} · {row.category} · {row.make || "Make missing"} {row.model || "Model missing"} · {row.serial_number || "Serial missing"}</div>)}</div>}
      {result.changed_rows.length > 0 && <div className="excel-issue-list"><h3>Differences requiring review</h3>{result.changed_rows.map(row => <div key={row.source_key}><b>{row.asset_code}</b> · Row {row.row_number}: {Object.entries(row.differences).map(([field, values]) => field + ": workbook=" + String(values.workbook ?? "—") + " / portal=" + String(values.portal ?? "—")).join(" · ")}</div>)}</div>}
      {result.portal_source_rows_absent_from_workbook.length > 0 && <div className="excel-issue-list"><h3>Portal records absent from workbook</h3>{result.portal_source_rows_absent_from_workbook.map(row => <div key={row.asset_code}>{row.asset_code} · {row.source_key} · retained; no automatic deletion</div>)}</div>}
      {result.missing_required_serial_rows.length > 0 && <div className="excel-issue-list"><h3>Missing required serial numbers</h3>{result.missing_required_serial_rows.map(row => <div key={row.row_number}>Row {row.row_number} · {row.category} · {row.make || "Make missing"} {row.model || "Model missing"}</div>)}</div>}
      {result.duplicate_serial_groups.length > 0 && <div className="excel-issue-list"><h3>Duplicate serial numbers</h3>{result.duplicate_serial_groups.map(row => <div key={row.serial_number}>{row.serial_number} · rows {row.row_numbers.join(", ")}</div>)}</div>}
      {result.unsupported_category_rows.length > 0 && <div className="excel-issue-list"><h3>Unsupported categories</h3>{result.unsupported_category_rows.map(row => <div key={row.row_number}>Row {row.row_number} · {row.category || "Category missing"}</div>)}</div>}
      <p className="register-hint">Read-only comparison · SHA-256 {result.workbook_sha256} · Changes committed: {result.changes_committed ? "Yes" : "No"}.</p>
    </>}
  </section>;
}
