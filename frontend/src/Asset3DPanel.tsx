import { useEffect, useState } from "react";
import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { Box, Check, ExternalLink } from "lucide-react";
import { apiFetch, type AssetRecord } from "./api";

type ModelRow={id:string;asset_id:string;make:string;model:string;file_url:string;file_format:string;source_url:string;status:string;reviewed_by:string|null};
export default function Asset3DPanel({instance,account,asset}:{instance:IPublicClientApplication;account:AccountInfo;asset:AssetRecord}){
 const [rows,setRows]=useState<ModelRow[]>([]);
 const [fileUrl,setFileUrl]=useState("");
 const [sourceUrl,setSourceUrl]=useState("");
 const [loading,setLoading]=useState(false);
 const [error,setError]=useState("");
 async function refresh(){setRows(await apiFetch<ModelRow[]>(instance,account,"/api/admin/assets/"+asset.id+"/3d-models"))}
 useEffect(()=>{void refresh().catch(e=>setError((e as Error).message))},[asset.id]);
 async function submit(e:React.FormEvent){e.preventDefault();setLoading(true);setError("");try{await apiFetch(instance,account,"/api/admin/asset-intelligence/3d-models",{method:"POST",body:JSON.stringify({asset_id:asset.id,file_url:fileUrl,source_url:sourceUrl})});setFileUrl("");setSourceUrl("");await refresh()}catch(e){setError((e as Error).message)}finally{setLoading(false)}}
 async function approve(id:string){setLoading(true);setError("");try{await apiFetch(instance,account,"/api/admin/asset-intelligence/3d-models/"+id+"/approve",{method:"POST"});await refresh()}catch(e){setError((e as Error).message)}finally{setLoading(false)}}
 const exactRows=rows.filter(r=>r.make.toLowerCase()===(asset.make||"").toLowerCase()&&r.model.toLowerCase()===(asset.model||"").toLowerCase());
 return <div className="model3d-workspace">
  <div className="intelligence-asset"><div><span>EXACT ASSET</span><strong>{asset.asset_code}</strong></div><div><span>MAKE / MODEL</span><b>{asset.make||"Missing"} · {asset.model||"Missing"}</b></div></div>
  <div className="intelligence-safety"><Box size={17}/><span>The 3D viewer is deliberately deferred. Amberstone must first obtain an exact-model GLB/GLTF file and verify its manufacturer/source and model identity. No generic or substitute model will be displayed.</span></div>
  {error&&<div className="error-banner">{error}</div>}
  {exactRows.length>0?<div className="intelligence-evidence"><h3>Exact-model files on record</h3>{exactRows.map(row=><article key={row.id}><div className="evidence-head"><div><b>{row.make} {row.model}</b><span>{row.file_format.toUpperCase()} · {row.status.toUpperCase()}</span></div><span className={"evidence-status "+row.status}>{row.status}</span></div><p>Model file: <a href={row.file_url} target="_blank" rel="noreferrer">Open GLB/GLTF file <ExternalLink size={11}/></a></p><p>Source: <a href={row.source_url} target="_blank" rel="noreferrer">Manufacturer/source page <ExternalLink size={11}/></a></p>{row.status==="pending"&&<div className="evidence-actions"><button onClick={()=>void approve(row.id)} disabled={loading}><Check size={13}/> Approve exact model</button></div>}</article>)}</div>:<div className="admin-tool-placeholder"><Box size={32}/><h3>Exact-model 3D file not yet obtained</h3><p>Once the correct GLB/GLTF asset and its official source are available, register them here. The viewer will be developed only after that verification.</p></div>}
  <form className="intelligence-form" onSubmit={submit}><h3>Register an obtained exact-model file</h3><label>HTTPS GLB/GLTF file URL<input type="url" value={fileUrl} onChange={e=>setFileUrl(e.target.value)} placeholder="https://approved-storage/.../model.glb" required/></label><label>Official model/source page<input type="url" value={sourceUrl} onChange={e=>setSourceUrl(e.target.value)} placeholder="Manufacturer or authorized source page" required/></label><button className="primary-button" disabled={loading||!asset.make||!asset.model}>{loading?"Saving…":"Submit file for verification"}</button></form>
 </div>;
}
