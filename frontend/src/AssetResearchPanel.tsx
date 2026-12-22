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

type SourceSuggestion={title:string;url:string;note:string};
const exactSources:Array<{test:RegExp;title:string;url:string;note:string}>=[
 {test:/inspiron 14.?5440/i,title:"Dell Inspiron 14 5440 — Ports and Specifications",url:"https://www.dell.com/support/kbdoc/en-gn/000222516/dell-inspiron-14-5440-usage-and-troubleshooting-guide",note:"Dell technical specifications; verify the exact service-tag configuration."},
 {test:/inspiron 15 3530/i,title:"Dell Inspiron 15 3530 — Official Product Support",url:"https://www.dell.com/support/product-details/en-us/product/inspiron-15-3530-laptop",note:"Official manuals and model-specific 3D guides; confirm configuration by service tag."},
 {test:/latitude 5410/i,title:"Dell Latitude 5410 — Setup and Specifications",url:"https://www.dell.com/support/product-details/en-in/product/latitude-14-5410-laptop/resources/manuals",note:"Official setup/specification guide and service manual."},
 {test:/latitude 3420/i,title:"Dell Latitude 3420 — Setup and Specifications",url:"https://www.dell.com/support/product-details/en-in/product/latitude-14-3420-laptop/resources/manuals",note:"Official setup/specification guide and service manual."},
 {test:/latitude 5420/i,title:"Dell Latitude 5420 — Setup and Specifications",url:"https://www.dell.com/support/product-details/en-ap/product/latitude-5420-laptop/resources/manuals",note:"Official setup/specification guide; confirm the 11th Gen configuration against service tag."},
 {test:/latitude 3410/i,title:"Dell Latitude 3410 — Setup and Specifications",url:"https://www.dell.com/support/product-details/en-ed/product/latitude-14-3410-laptop/resources/manuals",note:"Official setup/specification guide and service manual."},
 {test:/e5450/i,title:"Dell Latitude E5450/5450 — Manuals and Specifications",url:"https://www.dell.com/support/product-details/en-in/product/latitude-e5450-laptop/resources/manuals",note:"Official manual set; distinguish E5450 from newer Latitude 5450."},

 {test:/b560m ds3h ac/i,title:"GIGABYTE B560M DS3H AC — Official Specifications",url:"https://www.gigabyte.com/in/Motherboard/B560M-DS3H-AC-rev-1x/sp",note:"Official motherboard specifications. This describes the board, not the full assembled desktop build."},
 {test:/latitude 3460/i,title:"Dell Latitude 3460 — Official Manuals",url:"https://www.dell.com/support/product-details/en-in/product/latitude-3460-laptop/resources/manuals",note:"Official manual set; the 5th Gen processor and configuration vary by build."},
 {test:/latitude 7410/i,title:"Dell Latitude 7410 — Setup and Specifications",url:"https://www.dell.com/support/product-details/en-in/product/latitude-14-7410-2-in-1-laptop/resources/manuals",note:"Official setup/specification guide; 2-in-1 and standard variants must be distinguished."},
 {test:/optiplex 5060/i,title:"Dell OptiPlex 5060 — Setup and Specifications",url:"https://www.dell.com/support/product-details/en-in/product/optiplex-5060-desktop/resources/manuals",note:"Official tower/SFF manuals; verify chassis type and service tag."},
 {test:/optiplex 7070/i,title:"Dell OptiPlex 7070 — Setup and Specifications",url:"https://www.dell.com/support/product-details/en-in/product/optiplex-7070-desktop/resources/manuals",note:"Official tower manuals; verify chassis type and exact configuration."},
 {test:/latitude 5450/i,title:"Dell Latitude 5450 — Official Product Specifications",url:"https://www.dell.com/en-in/shop/cty/latitude-5450-laptop/spd/latitude-14-5450-laptop",note:"Official product specifications; reconcile the recorded CPU generation to the service tag."},
 {test:/vostro 3681/i,title:"Dell Vostro 3681 — Setup and Specifications",url:"https://www.dell.com/support/product-details/en-us/product/vostro-3681-desktop/resources/manuals",note:"Official setup/specification and service manuals."},
 {test:/optiplex 3060/i,title:"Dell OptiPlex 3060 — Technical Specification Sheet",url:"https://i.dell.com/sites/doccontent/shared-content/data-sheets/en/Documents/OptiPlex_3060_Spec_Sheet.pdf",note:"Official Dell spec sheet; several chassis and configuration options exist."},
 {test:/pro slim essential qvs1260/i,title:"Dell Pro Slim Essential QVS1260 — Official Manuals",url:"https://www.dell.com/support/product-details/en-in/product/dell-pro-qvs1260-slim-desktop/resources/manuals",note:"Official owner manual and re-imaging guide."},
 {test:/macbook pro a2992/i,title:"Apple MacBook Pro 14-inch M3 Pro/M3 Max — Technical Specifications",url:"https://support.apple.com/en-in/117736",note:"Apple technical specifications; confirm A-number and ordered configuration."},
 {test:/imac 24/i,title:"Apple iMac 24-inch M3 — Technical Specifications",url:"https://support.apple.com/en-in/117733",note:"Apple M3 iMac specifications."},
 {test:/thinkpad l14 gen ?2/i,title:"Lenovo ThinkPad L14 Gen 2 — Official Product Support",url:"https://pcsupport.lenovo.com/us/en/products/laptops-and-netbooks/thinkpad-l-series-laptops/thinkpad-l14-gen-2-type-20x5-20x6",note:"Official support, manuals and parts; confirm machine type/model."},
 {test:/thinkpad t14 gen ?1/i,title:"Lenovo ThinkPad T14 Gen 1 — Official Product Support",url:"https://pcsupport.lenovo.com/in/en/products/laptops-and-netbooks/thinkpad-t-series-laptops/thinkpad-t14-type-20s0-20s1",note:"Official support, manuals and machine-type-specific parts."},
 {test:/thinkpad l470/i,title:"Lenovo ThinkPad L470 — Official Product Support",url:"https://pcsupport.lenovo.com/in/en/products/laptops-and-netbooks/thinkpad-l-series-laptops/thinkpad-l470",note:"Official manuals and support; confirm type 20J4/20J5."}
];

const fieldKeys=["processor","memory","storage","graphics","display","operating_system","dimensions","weight","ports","connectivity","camera","battery","power_adapter","warranty","release_year"];

export default function AssetResearchPanel({instance,account,asset}:{instance:IPublicClientApplication;account:AccountInfo;asset:AssetRecord}) {
  const [rows,setRows]=useState<Evidence[]>([]); const [title,setTitle]=useState(""); const [url,setUrl]=useState(""); const [summary,setSummary]=useState(""); const [specs,setSpecs]=useState("{}"); const [loading,setLoading]=useState(false); const [error,setError]=useState(""); const [message,setMessage]=useState("");
  const portal=officialPortals[(asset.make||"").toLowerCase()];
  const modelText=(asset.model||"")+" "+(asset.name||"");
  const suggestions=exactSources.filter(item=>item.test.test(modelText));
  async function refresh(){const result=await apiFetch<{evidence:Evidence[]}>(instance,account,"/api/admin/assets/"+asset.id+"/intelligence");setRows(result.evidence);}
  useEffect(()=>{void refresh().catch(e=>setError((e as Error).message));},[asset.id]);
  async function submit(e:React.FormEvent){e.preventDefault();setLoading(true);setError("");setMessage("");try{const parsed=JSON.parse(specs);if(!parsed||Array.isArray(parsed)||typeof parsed!=="object")throw new Error("Specifications must be a JSON object.");await apiFetch(instance,account,"/api/admin/asset-intelligence/evidence",{method:"POST",body:JSON.stringify({asset_id:asset.id,source_title:title,source_url:url,evidence_summary:summary,specifications:parsed})});setTitle("");setUrl("");setSummary("");setSpecs("{}");setMessage("Evidence submitted for Global Admin approval.");await refresh();}catch(e){setError((e as Error).message);}finally{setLoading(false);}}
  async function review(id:string,decision:"approved"|"rejected"){setLoading(true);setError("");try{await apiFetch(instance,account,"/api/admin/asset-intelligence/evidence/"+id+"/review",{method:"POST",body:JSON.stringify({decision})});await refresh();}catch(e){setError((e as Error).message);}finally{setLoading(false);}}
  return <div className="intelligence-workspace">
    <div className="intelligence-asset"><div><span>EXACT ASSET MATCH</span><strong>{asset.asset_code}</strong></div><div><span>MAKE / MODEL</span><b>{asset.make||"Missing"} · {asset.model||"Missing"}</b></div>{portal&&<a href={portal} target="_blank" rel="noreferrer">Open official {asset.make} support portal <ExternalLink size={13}/></a>}</div>
    <div className="intelligence-safety"><ShieldCheck size={17}/><span>Only manufacturer-owned domains are accepted. Submitted specifications remain pending until Global Admin approval; approval does not overwrite original Excel/source fields.</span></div>
    {suggestions.length>0&&<div className="manufacturer-source-suggestions"><h3>Official documentation matches for this model</h3>{suggestions.map(item=><article key={item.url}><div><b>{item.title}</b><p>{item.note}</p><a href={item.url} target="_blank" rel="noreferrer">Open official document <ExternalLink size={11}/></a></div><button type="button" onClick={()=>{setTitle(item.title);setUrl(item.url);}}>Use source</button></article>)}</div>}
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
