import { useEffect, useState } from "react";
import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { Check, ExternalLink, FileText, ShieldCheck, X } from "lucide-react";
import { apiFetch, type AssetRecord } from "./api";

type Evidence = { id:string; source_title:string; source_url:string; source_domain:string; evidence_summary:string; specifications:Record<string,string>; status:string; submitted_by:string; reviewed_by:string|null; review_notes:string|null; created_at:string };
const officialPortals:Record<string,string> = {
  dell:"https://www.dell.com/support/home/en-in", hp:"https://support.hp.com/in-en",
  "hewlett packard":"https://support.hp.com/in-en", lenovo:"https://pcsupport.lenovo.com/in/en",
  apple:"https://support.apple.com/en-in", acer:"https://www.acer.com/in-en/support",
  asus:"https://www.asus.com/in/support", microsoft:"https://support.microsoft.com",
  samsung:"https://www.samsung.com/in/support", brother:"https://www.brother.in/support",
  canon:"https://in.canon/en/support", epson:"https://www.epson.co.in/Support",
  xerox:"https://www.xerox.com/en-in/support", logitech:"https://support.logi.com",
};
const fieldKeys=["processor","memory","storage","graphics","display","operating_system","dimensions","weight","ports","connectivity","camera","battery","power_adapter","warranty","release_year"];

export default function AssetResearchPanel({instance,account,asset}:{instance:IPublicClientApplication;account:AccountInfo;asset:AssetRecord}) {
  const [rows,setRows]=useState<Evidence[]>([]); const [title,setTitle]=useState(""); const [url,setUrl]=useState(""); const [summary,setSummary]=useState(""); const [specs,setSpecs]=useState("{}"); const [loading,setLoading]=useState(false); const [error,setError]=useState(""); const [message,setMessage]=useState("");
  const portal=officialPortals[(asset.make||"").toLowerCase()];
  async function refresh(){const result=await apiFetch<{evidence:Evidence[]}>(instance,account,"/api/admin/assets/"+asset.id+"/intelligence");setRows(result.evidence);}
  useEffect(()=>{void refresh().catch(e=>setError((e as Error).message));},[asset.id]);
  async function submit(e:React.FormEvent){e.preventDefault();setLoading(true);setError("");setMessage("");try{const parsed=JSON.parse(specs);if(!parsed||Array.isArray(parsed)||typeof parsed!=="object")throw new Error("Specifications must be a JSON object.");await apiFetch(instance,account,"/api/admin/asset-intelligence/evidence",{method:"POST",body:JSON.stringify({asset_id:asset.id,source_title:title,source_url:url,evidence_summary:summary,specifications:parsed})});setTitle("");setUrl("");setSummary("");setSpecs("{}");setMessage("Evidence submitted for Global Admin approval.");await refresh();}catch(e){setError((e as Error).message);}finally{setLoading(false);}}
  async function review(id:string,decision:"approved"|"rejected"){setLoading(true);setError("");try{await apiFetch(instance,account,"/api/admin/asset-intelligence/evidence/"+id+"/review",{method:"POST",body:JSON.stringify({decision})});await refresh();}catch(e){setError((e as Error).message);}finally{setLoading(false);}}
  return <div className="intelligence-workspace">
    <div className="intelligence-asset"><div><span>EXACT ASSET MATCH</span><strong>{asset.asset_code}</strong></div><div><span>MAKE / MODEL</span><b>{asset.make||"Missing"} · {asset.model||"Missing"}</b></div>{portal&&<a href={portal} target="_blank" rel="noreferrer">Open official {asset.make} support portal <ExternalLink size={13}/></a>}</div>
    <div className="intelligence-safety"><ShieldCheck size={17}/><span>Only manufacturer-owned domains are accepted. Submitted specifications remain pending until Global Admin approval; approval does not overwrite original Excel/source fields.</span></div>
    <form className="intelligence-form" onSubmit={submit}>
      <h3><FileText size={16}/> Add manufacturer documentation</h3>
      <label>Document title<input value={title} onChange={e=>setTitle(e.target.value)} placeholder="Official product specification / service manual" required/></label>
      <label>Official source URL<input type="url" value={url} onChange={e=>setUrl(e.target.value)} placeholder="https://support.dell.com/..." required/></label>
      <label>Evidence summary<textarea value={summary} onChange={e=>setSummary(e.target.value)} rows={3} placeholder="Record what the official document confirms and the exact model/SKU match." required/></label>
      <label>Verified specifications (JSON)<textarea value={specs} onChange={e=>setSpecs(e.target.value)} rows={7} spellCheck={false}/></label>
      <p className="register-hint">Allowed keys: {fieldKeys.join(", ")}. Enter only values explicitly stated in the linked official document.</p>
      {error&&<div className="error-banner">{error}</div>}{message&&<div className="success-note">{message}</div>}
      <button className="primary-button" disabled={loading||!asset.make||!asset.model}>{loading?"Saving…":"Submit for approval"}</button>
    </form>
    <div className="intelligence-evidence"><h3>Research evidence & approval history</h3>{rows.length===0?<p>No manufacturer evidence has been submitted for this asset.</p>:rows.map(row=><article key={row.id}>
      <div className="evidence-head"><div><b>{row.source_title}</b><span>{row.source_domain} · {new Date(row.created_at).toLocaleString("en-IN")}</span></div><span className={"evidence-status "+row.status}>{row.status}</span></div>
      <a href={row.source_url} target="_blank" rel="noreferrer">Open manufacturer source <ExternalLink size={12}/></a>
      <p>{row.evidence_summary}</p><pre>{JSON.stringify(row.specifications,null,2)}</pre>
      {row.reviewed_by&&<small>Reviewed by {row.reviewed_by}{row.review_notes?" · "+row.review_notes:""}</small>}
      {row.status==="pending"&&<div className="evidence-actions"><button onClick={()=>void review(row.id,"approved")} disabled={loading}><Check size={13}/> Approve</button><button onClick={()=>void review(row.id,"rejected")} disabled={loading}><X size={13}/> Reject</button></div>}
    </article>)}</div>
  </div>;
}
