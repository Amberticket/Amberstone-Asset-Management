import { useEffect, useMemo, useState } from "react";
import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiFetch } from "./api";
import type { AssetRecord } from "./api";

const NAVY = "#142643";
const GOLD = "#D4B871";
const OTHER = "#9AA4B2";

export default function ReportsWorkspace({ instance, account }: { instance: IPublicClientApplication; account: AccountInfo }) {
  const [assets, setAssets] = useState<AssetRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    apiFetch<AssetRecord[]>(instance, account, "/api/assets?limit=500")
      .then(rows => { if (active) setAssets(rows); })
      .catch(e => { if (active) setError((e as Error).message); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [instance, account]);

  const categories = useMemo(() => {
    const labels = ["Laptop", "Desktop", "Tablet", "Printer"];
    return labels.map(label => ({ name: label === "Tablet" ? "Tabs" : label === "Printer" ? "Printers" : label,
      assets: assets.filter(asset => label === "Tablet" ? /tablet|tab/i.test(asset.category) : label === "Printer" ? /printer|scanner/i.test(asset.category) : asset.category.toLowerCase() === label.toLowerCase()).length }));
  }, [assets]);
  const statuses = useMemo(() => {
    const counts = new Map<string, number>();
    assets.forEach(asset => { const key = asset.status.replaceAll("_", " ").replace(/\b\w/g, x => x.toUpperCase()); counts.set(key, (counts.get(key) ?? 0) + 1); });
    return [...counts.entries()].map(([name, value]) => ({ name, value }));
  }, [assets]);
  const departments = useMemo(() => {
    const counts = new Map<string, number>();
    assets.forEach(asset => { const key = asset.department?.trim() || "Not recorded"; counts.set(key, (counts.get(key) ?? 0) + 1); });
    return [...counts.entries()].map(([name, assets]) => ({ name, assets })).sort((a,b) => b.assets-a.assets).slice(0,8);
  }, [assets]);
  const locations = useMemo(() => {
    const counts = new Map<string, number>();
    assets.forEach(asset => { const key = asset.location?.trim() || "Not recorded"; counts.set(key, (counts.get(key) ?? 0) + 1); });
    return [...counts.entries()].map(([name, assets]) => ({ name, assets })).sort((a,b) => b.assets-a.assets).slice(0,8);
  }, [assets]);

  return <section className="reports-panel">
    <div className="register-toolbar"><div><h2>Asset Analytics</h2><p>Interactive charts based on the live Asset Register.</p></div><span className="section-tag">LIVE PORTAL DATA</span></div>
    {error && <div className="error-banner">{error}</div>}
    {loading ? <div className="table-message">Loading report data…</div> : <>
      <div className="report-summary"><div><span>Records loaded</span><strong>{assets.length}</strong></div><div><span>Assigned</span><strong>{assets.filter(a => a.assigned_employee_name).length}</strong></div><div><span>Missing serial (required categories)</span><strong>{assets.filter(a => /laptop|desktop|phone/i.test(a.category) && !a.serial_number?.trim()).length}</strong></div><div><span>Under repair</span><strong>{assets.filter(a => a.status.toLowerCase().includes("repair")).length}</strong></div></div>
      <div className="report-chart-grid">
        <div className="report-chart-card"><h3>Assets by category</h3><ResponsiveContainer width="100%" height={240}><BarChart data={categories} margin={{top:8,right:12,left:-16,bottom:4}}><CartesianGrid strokeDasharray="3 3" vertical={false}/><XAxis dataKey="name" tick={{fontSize:10}}/><YAxis allowDecimals={false} tick={{fontSize:10}}/><Tooltip/><Bar dataKey="assets" fill={NAVY} radius={[5,5,0,0]}/></BarChart></ResponsiveContainer></div>
        <div className="report-chart-card"><h3>Asset status</h3><ResponsiveContainer width="100%" height={240}><PieChart><Pie data={statuses} dataKey="value" nameKey="name" innerRadius={54} outerRadius={86} paddingAngle={3}>{statuses.map((row,index)=><Cell key={row.name} fill={index===0?NAVY:index===1?GOLD:OTHER}/>)}</Pie><Tooltip/></PieChart></ResponsiveContainer><div className="report-legend">{statuses.map((row,index)=><span key={row.name}><i style={{background:index===0?NAVY:index===1?GOLD:OTHER}}/>{row.name}: {row.value}</span>)}</div></div>
        <div className="report-chart-card"><h3>Department allocation</h3><ResponsiveContainer width="100%" height={260}><BarChart data={departments} layout="vertical" margin={{top:6,right:12,left:24,bottom:4}}><CartesianGrid strokeDasharray="3 3" horizontal={false}/><XAxis type="number" allowDecimals={false} tick={{fontSize:10}}/><YAxis type="category" dataKey="name" width={110} tick={{fontSize:9}}/><Tooltip/><Bar dataKey="assets" fill={GOLD} radius={[0,5,5,0]}/></BarChart></ResponsiveContainer></div>
        <div className="report-chart-card"><h3>Location-wise assets</h3><ResponsiveContainer width="100%" height={260}><BarChart data={locations} layout="vertical" margin={{top:6,right:12,left:24,bottom:4}}><CartesianGrid strokeDasharray="3 3" horizontal={false}/><XAxis type="number" allowDecimals={false} tick={{fontSize:10}}/><YAxis type="category" dataKey="name" width={110} tick={{fontSize:9}}/><Tooltip/><Bar dataKey="assets" fill={NAVY} radius={[0,5,5,0]}/></BarChart></ResponsiveContainer></div>
      </div>
      <div className="report-connection-note"><b>Power BI embedding</b><span>Live portal analytics are active. A Power BI report embed still requires Amberstone's approved Power BI workspace/report and secure embed configuration; no credentials are stored in the browser.</span></div>
    </>}
  </section>;
}
