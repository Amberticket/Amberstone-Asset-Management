import { useEffect, useMemo, useState } from "react";
import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Download, FileBarChart2, Filter, RefreshCw, Search, TrendingUp } from "lucide-react";
import { apiFetch } from "./api";
import type { AssetRecord } from "./api";

const NAVY = "#142643";
const GOLD = "#D4B871";
const PALETTE = [NAVY, GOLD, "#73849B", "#B7A47A", "#AAB4C0", "#52677F"];
type ReportTab = "Overview" | "Asset details";
const normalizeStatus=(value:string)=>value.replaceAll("_"," ").replace(/\b\w/g,x=>x.toUpperCase());
const csvCell=(value:unknown)=>"\"" + String(value??"").replace(/"/g,'""') + "\"";

export default function ReportsWorkspace({instance,account}:{instance:IPublicClientApplication;account:AccountInfo}){
 const accountKey=account.homeAccountId||account.localAccountId||account.username;
 const [assets,setAssets]=useState<AssetRecord[]>([]);
 const [loading,setLoading]=useState(true);
 const [refreshing,setRefreshing]=useState(false);
 const [error,setError]=useState("");
 const [tab,setTab]=useState<ReportTab>("Overview");
 const [search,setSearch]=useState("");
 const [category,setCategory]=useState("All categories");
 const [status,setStatus]=useState("All statuses");
 const [page,setPage]=useState(1);
 const pageSize=12;

 async function load(showRefresh=false){
  if(showRefresh)setRefreshing(true);else setLoading(true);
  setError("");
  try{
   const all:AssetRecord[]=[];let offset=0;
   while(true){
    const batch=await apiFetch<AssetRecord[]>(instance,account,"/api/assets?limit=500&offset="+offset);
    all.push(...batch);if(batch.length<500)break;offset+=batch.length;
   }
   setAssets(all);
  }catch(e){setError((e as Error).message)}
  finally{setLoading(false);setRefreshing(false)}
 }
 useEffect(()=>{void load();},[instance,accountKey]);

 const categories=useMemo(()=>[
  {name:"Laptop",value:assets.filter(a=>a.category.toLowerCase()==="laptop").length},
  {name:"Desktop",value:assets.filter(a=>a.category.toLowerCase()==="desktop").length},
  {name:"Tabs",value:assets.filter(a=>/tablet|tabs/i.test(a.category)).length},
  {name:"Printers",value:assets.filter(a=>/printer|scanner/i.test(a.category)).length},
  {name:"Phone",value:assets.filter(a=>a.category.toLowerCase()==="phone").length},
 ],[assets]);
 const statuses=useMemo(()=>{const map=new Map<string,number>();assets.forEach(a=>{const k=normalizeStatus(a.status);map.set(k,(map.get(k)||0)+1)});return [...map].map(([name,value])=>({name,value})).sort((a,b)=>b.value-a.value)},[assets]);
 const departments=useMemo(()=>{const map=new Map<string,number>();assets.forEach(a=>{const k=a.department?.trim()||"Not recorded";map.set(k,(map.get(k)||0)+1)});return [...map].map(([name,value])=>({name,value})).sort((a,b)=>b.value-a.value).slice(0,8)},[assets]);
 const locations=useMemo(()=>{const map=new Map<string,number>();assets.forEach(a=>{const k=a.location?.trim()||"Not recorded";map.set(k,(map.get(k)||0)+1)});return [...map].map(([name,value])=>({name,value})).sort((a,b)=>b.value-a.value).slice(0,8)},[assets]);
 const assigned=assets.filter(a=>Boolean(a.assigned_employee_name?.trim())).length;
 const repair=assets.filter(a=>/repair/i.test(a.status)).length;
 const available=assets.filter(a=>/stock|available/i.test(a.status)).length;
 const serialExceptions=assets.filter(a=>/^(laptop|desktop|phone)$/i.test(a.category)&&!a.serial_number?.trim()).length;
 const filtered=useMemo(()=>assets.filter(a=>{
  const term=search.trim().toLowerCase();
  const matchesSearch=!term||[a.asset_code,a.name,a.category,a.make,a.model,a.serial_number,a.assigned_employee_name,a.department,a.location].some(v=>v?.toLowerCase().includes(term));
  const matchesCategory=category==="All categories"||a.category.toLowerCase()===category.toLowerCase()||(category==="Tabs"&&/tablet|tabs/i.test(a.category))||(category==="Printers"&&/printer|scanner/i.test(a.category));
  const matchesStatus=status==="All statuses"||normalizeStatus(a.status)===status;
  return matchesSearch&&matchesCategory&&matchesStatus;
 }),[assets,search,category,status]);
 const pageCount=Math.max(1,Math.ceil(filtered.length/pageSize));
 const visible=filtered.slice((page-1)*pageSize,page*pageSize);
 useEffect(()=>setPage(1),[search,category,status]);

 function exportCsv(){
  const headers=["Asset ID","Asset","Category","Make","Model","Serial Number","Status","Assigned Employee","Department","Location","Purchase Date"];
  const rows=filtered.map(a=>[a.asset_code,a.name,a.category,a.make,a.model,a.serial_number,a.status,a.assigned_employee_name,a.department,a.location,a.purchase_date]);
  const csv=[headers,...rows].map(row=>row.map(csvCell).join(",")).join("\r\n");
  const url=URL.createObjectURL(new Blob(["\uFEFF"+csv],{type:"text/csv;charset=utf-8"}));
  const link=document.createElement("a");link.href=url;link.download="amberstone-asset-report-"+new Date().toISOString().slice(0,10)+".csv";link.click();URL.revokeObjectURL(url);
 }
 const chartTooltip={contentStyle:{border:"1px solid #e8e1d4",borderRadius:8,fontSize:11,color:NAVY},labelStyle:{color:NAVY,fontWeight:650}};

 return <section className="reports-v2">
  <header className="reports-hero">
   <div className="reports-hero-copy"><span className="reports-eyebrow"><FileBarChart2 size={13}/> AMBERSTONE PROPERTIES · MANAGEMENT INFORMATION</span><h2>Asset Reports</h2><p>A clear view of technology inventory, allocation and operational status.</p></div>
   <div className="reports-hero-actions"><span className="reports-live-indicator"><i/> LIVE ASSET REGISTER</span><button className="reports-refresh" onClick={()=>void load(true)} disabled={loading||refreshing}><RefreshCw size={14} className={refreshing?"reports-spin":""}/>{refreshing?"Refreshing":"Refresh data"}</button></div>
  </header>
  {error&&<div className="error-banner">{error}</div>}
  {loading?<div className="reports-loading"><RefreshCw size={18} className="reports-spin"/> Loading asset reports…</div>:<>
   <div className="reports-kpi-grid">
    <article className="reports-kpi reports-kpi-primary"><span>Total asset records</span><strong>{assets.length.toLocaleString("en-IN")}</strong><small>Across all registered categories</small><div className="reports-kpi-icon"><FileBarChart2 size={19}/></div></article>
    <article className="reports-kpi"><span>Assigned assets</span><strong>{assigned.toLocaleString("en-IN")}</strong><small>{assets.length?Math.round(assigned/assets.length*100):0}% of asset records</small><div className="reports-kpi-icon"><TrendingUp size={18}/></div></article>
    <article className="reports-kpi"><span>Available stock</span><strong>{available.toLocaleString("en-IN")}</strong><small>Records marked stock or available</small><div className="reports-kpi-icon"><i className="reports-stock-dot"/></div></article>
    <article className="reports-kpi"><span>Under repair</span><strong>{repair.toLocaleString("en-IN")}</strong><small>Current repair status</small><div className="reports-kpi-icon"><i className="reports-repair-dot"/></div></article>
   </div>
   <div className="reports-toolbar"><div className="reports-tabs"><button className={tab==="Overview"?"active":""} onClick={()=>setTab("Overview")}>Overview</button><button className={tab==="Asset details"?"active":""} onClick={()=>setTab("Asset details")}>Asset details</button></div><div className="reports-toolbar-meta"><span>Updated {new Date().toLocaleString("en-IN",{dateStyle:"medium",timeStyle:"short"})}</span><span className="reports-separator"/><span>{assets.length.toLocaleString("en-IN")} records</span></div></div>
   {tab==="Overview"?<>
    <div className="reports-section-heading"><div><span>INVENTORY DISTRIBUTION</span><h3>Asset composition</h3></div><p>Category totals are based on the current Asset Register.</p></div>
    <div className="reports-chart-grid">
     <article className="reports-chart-card"><div className="reports-card-heading"><div><h4>Assets by category</h4><p>Distribution across primary asset types</p></div><span className="reports-card-mark">01</span></div><ResponsiveContainer width="100%" height={250}><BarChart data={categories} margin={{top:10,right:10,left:-18,bottom:0}}><CartesianGrid stroke="#eee9df" strokeDasharray="3 4" vertical={false}/><XAxis dataKey="name" tick={{fontSize:10,fill:"#748093"}} axisLine={false} tickLine={false}/><YAxis allowDecimals={false} tick={{fontSize:10,fill:"#748093"}} axisLine={false} tickLine={false}/><Tooltip {...chartTooltip}/><Bar dataKey="value" name="Assets" fill={NAVY} radius={[5,5,0,0]} barSize={38}/></BarChart></ResponsiveContainer></article>
     <article className="reports-chart-card"><div className="reports-card-heading"><div><h4>Asset status</h4><p>Current operational classification</p></div><span className="reports-card-mark">02</span></div><div className="reports-donut-layout"><ResponsiveContainer width="100%" height={230}><PieChart><Pie data={statuses} dataKey="value" nameKey="name" innerRadius={58} outerRadius={86} paddingAngle={2} stroke="none">{statuses.map((row,i)=><Cell key={row.name} fill={PALETTE[i%PALETTE.length]}/>)}</Pie><Tooltip {...chartTooltip}/></PieChart></ResponsiveContainer><div className="reports-donut-legend">{statuses.map((row,i)=><div key={row.name}><i style={{background:PALETTE[i%PALETTE.length]}}/><span>{row.name}</span><b>{row.value}</b></div>)}</div></div></article>
     <article className="reports-chart-card"><div className="reports-card-heading"><div><h4>Department allocation</h4><p>Top departments by asset count</p></div><span className="reports-card-mark">03</span></div><ResponsiveContainer width="100%" height={260}><BarChart data={departments} layout="vertical" margin={{top:5,right:16,left:15,bottom:0}}><CartesianGrid stroke="#eee9df" strokeDasharray="3 4" horizontal={false}/><XAxis type="number" allowDecimals={false} tick={{fontSize:9,fill:"#748093"}} axisLine={false} tickLine={false}/><YAxis type="category" dataKey="name" width={110} tick={{fontSize:9,fill:"#536177"}} axisLine={false} tickLine={false}/><Tooltip {...chartTooltip}/><Bar dataKey="value" name="Assets" fill={GOLD} radius={[0,5,5,0]} barSize={18}/></BarChart></ResponsiveContainer></article>
     <article className="reports-chart-card"><div className="reports-card-heading"><div><h4>Location distribution</h4><p>Top locations by asset count</p></div><span className="reports-card-mark">04</span></div><ResponsiveContainer width="100%" height={260}><BarChart data={locations} layout="vertical" margin={{top:5,right:16,left:15,bottom:0}}><CartesianGrid stroke="#eee9df" strokeDasharray="3 4" horizontal={false}/><XAxis type="number" allowDecimals={false} tick={{fontSize:9,fill:"#748093"}} axisLine={false} tickLine={false}/><YAxis type="category" dataKey="name" width={110} tick={{fontSize:9,fill:"#536177"}} axisLine={false} tickLine={false}/><Tooltip {...chartTooltip}/><Bar dataKey="value" name="Assets" fill={NAVY} radius={[0,5,5,0]} barSize={18}/></BarChart></ResponsiveContainer></article>
    </div>
    <div className="reports-integrity-strip"><div><span>DATA QUALITY</span><b>{serialExceptions}</b><small>Missing required serial numbers</small></div><p>Serial numbers are required for laptops, desktops and phones. Tabs and printers are exempt under the portal’s inventory rules.</p><button onClick={()=>{setTab("Asset details");setCategory("All categories");setStatus("All statuses");setSearch("");}}>Review asset records <span>→</span></button></div>
   </>:<>
    <div className="reports-section-heading"><div><span>REGISTER EXTRACT</span><h3>Asset-level report</h3></div><p>Search, filter and export the records currently held in the portal.</p></div>
    <div className="reports-filter-panel"><label className="reports-search"><span>Search records</span><div><Search size={15}/><input value={search} onChange={e=>setSearch(e.target.value)} placeholder="Asset ID, serial, model, employee…"/></div></label><label><span>Category</span><select value={category} onChange={e=>setCategory(e.target.value)}><option>All categories</option>{[...new Set(assets.map(a=>a.category))].sort().map(x=><option key={x}>{x}</option>)}<option>Tabs</option><option>Printers</option></select></label><label><span>Status</span><select value={status} onChange={e=>setStatus(e.target.value)}><option>All statuses</option>{statuses.map(x=><option key={x.name}>{x.name}</option>)}</select></label><button className="reports-export" onClick={exportCsv} disabled={!filtered.length}><Download size={14}/> Export CSV</button></div>
    <div className="reports-table-heading"><div><b>Asset records</b><span>{filtered.length.toLocaleString("en-IN")} matching records</span></div><span>READ ONLY</span></div>
    <div className="reports-table-wrap"><table className="reports-table"><thead><tr><th>ASSET ID</th><th>ASSET / MODEL</th><th>CATEGORY</th><th>STATUS</th><th>ASSIGNED TO</th><th>DEPARTMENT</th><th>LOCATION</th></tr></thead><tbody>{visible.map(a=><tr key={a.id}><td><b className="reports-asset-code">{a.asset_code}</b></td><td><b>{a.name}</b><small>{[a.make,a.model].filter(Boolean).join(" · ")||"Model not recorded"}</small></td><td>{a.category}</td><td><span className={"reports-status reports-status-"+a.status.toLowerCase().replace(/[^a-z0-9]+/g,"-")}>{normalizeStatus(a.status)}</span></td><td>{a.assigned_employee_name||"—"}</td><td>{a.department||"—"}</td><td>{a.location||"—"}</td></tr>)}</tbody></table>{!visible.length&&<div className="reports-empty"><Filter size={20}/><b>No matching records</b><span>Adjust the search or filters and try again.</span></div>}</div>
    <div className="reports-pagination"><span>Showing {filtered.length?((page-1)*pageSize+1):0}–{Math.min(page*pageSize,filtered.length)} of {filtered.length}</span><div><button disabled={page<=1} onClick={()=>setPage(p=>p-1)}>Previous</button><b>{page} / {pageCount}</b><button disabled={page>=pageCount} onClick={()=>setPage(p=>p+1)}>Next</button></div></div>
   </>}
   <footer className="reports-footer"><span>AMBERSTONE PROPERTIES</span><span>INTERNAL · CONFIDENTIAL · READ ONLY</span></footer>
  </>}
 </section>;
}
