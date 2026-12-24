import { Fragment, useEffect, useState } from "react";
import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { ChevronDown, ChevronRight, Filter, History as HistoryIcon, RotateCcw } from "lucide-react";
import { apiFetch } from "./api";

type AuditRecord = {
  id: string;
  actor_email: string;
  action: string;
  entity_type: string;
  entity_id: string;
  before: Record<string, unknown> | null;
  after: Record<string, unknown> | null;
  created_at: string;
};

const entityTypes = ["asset", "employee", "io_device", "repair", "excel_import"];
const valueText = (value: unknown) => value === null || value === undefined || value === "" ? "—" : typeof value === "object" ? JSON.stringify(value) : String(value);
const titleCase = (value: string) => value.replaceAll("_", " ").replaceAll(".", " · ");

export default function HistoryWorkspace({ instance, account }: {
  instance: IPublicClientApplication;
  account: AccountInfo;
}) {
  const accountKey = account.homeAccountId || account.localAccountId || account.username;
  const [events, setEvents] = useState<AuditRecord[]>([]);
  const [hasMore, setHasMore] = useState(false);
  const [search, setSearch] = useState("");
  const [entityType, setEntityType] = useState("");
  const [action, setAction] = useState("");
  const [actor, setActor] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [expanded, setExpanded] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function refresh() {
    setLoading(true);
    setError("");
    try {
      const params = new URLSearchParams({ limit: "500" });
      if (search.trim()) params.set("search", search.trim());
      if (entityType) params.set("entity_type", entityType);
      if (action.trim()) params.set("action", action.trim());
      if (actor.trim()) params.set("actor", actor.trim());
      if (dateFrom) params.set("date_from", new Date(dateFrom + "T00:00:00").toISOString());
      if (dateTo) params.set("date_to", new Date(dateTo + "T23:59:59").toISOString());
      params.set("offset", "0");
      const rows = await apiFetch<AuditRecord[]>(instance, account, `/api/audit-events?${params.toString()}`);
      setEvents(rows);
      setHasMore(rows.length === 500);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { void refresh(); }, [instance, accountKey]);

  async function clearFilters() {
    setSearch(""); setEntityType(""); setAction(""); setActor(""); setDateFrom(""); setDateTo("");
    setExpanded(null);
    setLoading(true); setError("");
    try {
      const rows = await apiFetch<AuditRecord[]>(instance, account, "/api/audit-events?limit=500&offset=0");
      setEvents(rows);
      setHasMore(rows.length === 500);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  async function loadMore() {
    setLoading(true); setError("");
    try {
      const params = new URLSearchParams({ limit: "500", offset: String(events.length) });
      if (search.trim()) params.set("search", search.trim());
      if (entityType) params.set("entity_type", entityType);
      if (action.trim()) params.set("action", action.trim());
      if (actor.trim()) params.set("actor", actor.trim());
      if (dateFrom) params.set("date_from", new Date(dateFrom + "T00:00:00").toISOString());
      if (dateTo) params.set("date_to", new Date(dateTo + "T23:59:59").toISOString());
      const rows = await apiFetch<AuditRecord[]>(instance, account, `/api/audit-events?${params.toString()}`);
      setEvents(current => [...current, ...rows]);
      setHasMore(rows.length === 500);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  return <section className="history-panel">
    <div className="register-toolbar">
      <div><h2>Change History</h2><p>Read-only record of asset, employee, I/O device, assignment, lifecycle and import changes.</p></div>
      <span className="history-total"><HistoryIcon size={15}/> {events.length} records</span>
    </div>
    <div className="history-filter-panel">
      <label className="history-search">Search records<input value={search} onChange={e => setSearch(e.target.value)} onKeyDown={e => { if (e.key === "Enter") void refresh(); }} placeholder="Asset ID, employee, action, or changed value"/></label>
      <label>Record type<select value={entityType} onChange={e => setEntityType(e.target.value)}><option value="">All record types</option>{entityTypes.map(type => <option key={type} value={type}>{titleCase(type)}</option>)}</select></label>
      <label>Action contains<input value={action} onChange={e => setAction(e.target.value)} placeholder="e.g. assigned, updated"/></label>
      <label>Changed by<input value={actor} onChange={e => setActor(e.target.value)} placeholder="User email"/></label>
      <label>From<input type="date" value={dateFrom} onChange={e => setDateFrom(e.target.value)}/></label>
      <label>To<input type="date" value={dateTo} onChange={e => setDateTo(e.target.value)}/></label>
      <div className="history-filter-actions"><button className="primary-button" onClick={() => void refresh()} disabled={loading}><Filter size={14}/> Apply filters</button><button className="secondary-button" onClick={() => void clearFilters()}><RotateCcw size={14}/> Clear</button></div>
    </div>
    {error && <div className="error-banner">{error}</div>}
    {loading ? <div className="table-message">Loading change history…</div> : events.length === 0 ? <div className="table-message">No changes match these filters.</div> : <div className="table-scroll"><table className="asset-table history-table">
      <thead><tr><th>DATE &amp; TIME</th><th>CHANGED BY</th><th>RECORD TYPE</th><th>ACTION</th><th>RECORD / EMPLOYEE DETAILS</th><th>DETAILS</th></tr></thead>
      <tbody>{events.map(event => {
        const snapshot = event.after || event.before || {};
        const label = valueText(snapshot.asset_code || snapshot.employee_name || snapshot.employee_email || event.entity_id);
        return <Fragment key={event.id}><tr>
          <td>{new Date(event.created_at).toLocaleString("en-IN")}</td>
          <td>{event.actor_email}</td>
          <td><span className="history-type">{titleCase(event.entity_type)}</span></td>
          <td>{titleCase(event.action)}</td>
          <td><b>{label}</b><small className="history-subtext">{event.entity_id}</small></td>
          <td><button className="history-detail-button" onClick={() => setExpanded(expanded === event.id ? null : event.id)}>{expanded === event.id ? <ChevronDown size={14}/> : <ChevronRight size={14}/>} {expanded === event.id ? "Hide" : "View"} changes</button></td>
        </tr>
        {expanded === event.id && <tr key={event.id + "-detail"}><td colSpan={6}><div className="history-diff">
          <div><h4>Before</h4>{event.before ? Object.entries(event.before).map(([key,value]) => <p key={key}><span>{titleCase(key)}</span><b>{valueText(value)}</b></p>) : <p className="history-empty">No previous record — created event.</p>}</div>
          <div><h4>After</h4>{event.after ? Object.entries(event.after).map(([key,value]) => <p key={key}><span>{titleCase(key)}</span><b>{valueText(value)}</b></p>) : <p className="history-empty">No current value — record cleared or removed.</p>}</div>
        </div></td></tr>}
        </Fragment>;
      })}</tbody>
    </table></div>}
    {hasMore && !loading && <div className="history-load-more"><button className="secondary-button" onClick={() => void loadMore()}>Load more history</button></div>}
    <div className="assignment-note"><HistoryIcon size={15}/> History is read-only. Each saved change is recorded by the backend with the signed-in administrator identity and timestamp.</div>
  </section>;
}
