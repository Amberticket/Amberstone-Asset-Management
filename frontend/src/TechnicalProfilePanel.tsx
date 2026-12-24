import { useEffect, useState } from "react";
import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { ExternalLink, ShieldCheck } from "lucide-react";
import { apiFetch, type AssetRecord } from "./api";

type Profile={asset_code:string;make:string|null;model:string|null;source_record:Record<string,string|null>;verified_specifications:Record<string,Array<{value:string;source_title:string;source_url:string;reviewed_by:string;reviewed_at:string}>>;evidence_count:number;note:string};
export default function TechnicalProfilePanel({instance,account,asset}:{instance:IPublicClientApplication;account:AccountInfo;asset:AssetRecord}){
 const accountKey=account.homeAccountId||account.localAccountId||account.username;
 const [profile,setProfile]=useState<Profile|null>(null);const [error,setError]=useState("");
 useEffect(()=>{let active=true;apiFetch<Profile>(instance,account,"/api/assets/"+asset.id+"/technical-profile").then(v=>{if(active)setProfile(v)}).catch(e=>{if(active)setError((e as Error).message)});return()=>{active=false}},[instance,accountKey,asset.id]);
 return <div className="technical-enrichment">
  <div className="intelligence-asset"><div><span>ASSET</span><strong>{asset.asset_code}</strong></div><div><span>MAKE / MODEL</span><b>{asset.make||"Not recorded"} · {asset.model||"Not recorded"}</b></div></div>
  {error&&<div className="error-banner">{error}</div>}
  {!profile&&!error?<p>Loading verified technical profile…</p>:profile&&<>
   <div className="intelligence-safety"><ShieldCheck size={17}/><span>Original source values and manufacturer-verified specifications are shown separately. Only Global Admin-approved evidence appears below.</span></div>
   <div className="technical-profile"><h3>Original portal / Excel values</h3><div className="profile-grid">{Object.entries(profile.source_record).map(([k,v])=><div key={k}><span>{k.replaceAll("_"," ")}</span><b>{v||"Not recorded"}</b></div>)}</div></div>
   <div className="technical-profile"><h3>Manufacturer-verified specifications</h3>{profile.evidence_count===0?<p>No approved manufacturer evidence yet. Submit official documents in Asset Intelligence.</p>:Object.entries(profile.verified_specifications).map(([key,values])=><div className="verified-spec-row" key={key}><b>{key.replaceAll("_"," ")}</b><div>{values.map((v,i)=><p key={i}>{v.value}<a href={v.source_url} target="_blank" rel="noreferrer">{v.source_title} <ExternalLink size={11}/></a><small>Approved by {v.reviewed_by} · {new Date(v.reviewed_at).toLocaleDateString("en-IN")}</small></p>)}</div></div>)}</div>
   <p className="register-hint">{profile.note}</p>
  </>}
 </div>;
}
