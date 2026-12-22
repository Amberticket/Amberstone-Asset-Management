import { createElement, useEffect, useState } from "react";
import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { Box, Check, ExternalLink } from "lucide-react";
import { apiFetch, type AssetRecord } from "./api";
import "@google/model-viewer";

type ModelRow={id:string;asset_id:string;make:string;model:string;file_url:string;file_format:string;source_url:string;status:string;reviewed_by:string|null};
export default function Asset3DPanel({instance,account,asset}:{instance:IPublicClientApplication;account:AccountInfo;asset:AssetRecord}){
 const [rows,setRows]=useState<ModelRow[]>([]);const [fileUrl,setFileUrl]=useState("");const [sourceUrl,setSourceUrl]=useState("");const [loading,setLoading]=useState(false);const [error,setError]=useState("");
 async function refresh(){setRows(await apiFetch<ModelRow[]>(instance,account,"/api/admin/assets/"+asset.id+"/3d-models"))}
 useEffect(()=>{void refresh().catch(e=>setError((e as Error).message))},[asset.id]);
 async function submit(e:React.FormEvent){e.preventDefault();setLoading(true);setError("");try{await apiFetch(instance,account,"/api/admin/asset-intelligence/3d-models",{method:"POST",body:JSON.stringify({asset_id:asset.id,file_url:fileUrl,source_url:sourceUrl})});setFileUrl("");setSourceUrl("");await refresh()}catch(e){setError((e as Error).message)}finally{setLoading(false)}}
 async function approve(id:string){setLoading(true);setError("");try{await apiFetch(instance,account,"/api/admin/asset-intelligence/3d-models/"+id+"/approve",{method:"POST"});await refresh()}catch(e){setError((e as Error).message)}finally{setLoading(false)}}
 const approved=rows.filter(r=>r.status==="approved"&&r.make.toLowerCase()===(asset.make||"").toLowerCase()&&r.model.toLowerCase()===(asset.model||"").toLowerCase());
 return <div className="model3d-workspace"><div className="intelligence-asset"><div><span>EXACT ASSET</span><strong>{asset.asset_code}</strong></div><div><span>MAKE / MODEL</span><b>{asset.make||"Missing"} · {asset.model||"Missing"}</b></div></div>
  <div className="intelligence-safety"><Box size={17}/><span>Only GLB/GLTF files linked to this exact make/model are accepted. Models remain hidden until Global Admin approval. Use an approved HTTPS asset-storage URL; do not link unknown or untrusted files.</span></div>
  {error&&<div className="error-banner">{error}</div>}
  {approved.length>0?approved.map(row=><div className="model3d-viewer" key={row.id}>{createElement("model-viewer" as any,{src:row.file_url,alt:asset.make+" "+asset.model+" verified 3D model","camera-controls":true,"auto-rotate":true,ar:true,style:{width:"100%",height:"430px",background:"#fbf9f3"}})}<p>Exact-model file · {row.file_format.toUpperCase()} · <a href={row.source_url} target="_blank" rel="noreferrer">Model source <ExternalLink size={11}/></a></p></div>):<div className="admin-tool-placeholder"><Box size={32}/><h3>No approved exact-model file</h3><p>The viewer will appear when a suitable manufacturer/authorized GLB or GLTF model is obtained, registered and approved.</p></div>}
  <form className="intelligence-form" onSubmit={submit}><h3>Register an exact-model 3D file</h3><label>HTTPS GLB/GLTF file URL<input type="url" value={fileUrl} onChange={e=>setFileUrl(e.target.value)} placeholder="https://approved-storage/.../model.glb" required/></label><label>Official model/source page<input type="url" value={sourceUrl} onChange={e=>setSourceUrl(e.target.value)} placeholder="Manufacturer or authorized source page" required/></label><button className="primary-button" disabled={loading||!asset.make||!asset.model}>{loading?"Saving…":"Submit model for approval"}</button></form>
  {rows.filter(r=>r.status==="pending").map(row=><div className="model3d-pending" key={row.id}><span>{row.file_format.toUpperCase()} · {row.make} {row.model}</span><a href={row.source_url} target="_blank" rel="noreferrer">Source <ExternalLink size={11}/></a><button onClick={()=>void approve(row.id)} disabled={loading}><Check size={13}/> Approve exact match</button></div>)}
 </div>;
}
