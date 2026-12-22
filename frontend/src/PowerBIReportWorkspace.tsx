import { useEffect, useRef, useState } from "react";
import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { AlertCircle, RefreshCw, ShieldCheck } from "lucide-react";
import { apiFetch } from "./api";
import { factories, models, service } from "powerbi-client";

type EmbedConfig={report_id:string;embed_url:string;embed_token:string;expiration:string|null;token_type:"Embed"};
export default function PowerBIReportWorkspace({instance,account}:{instance:IPublicClientApplication;account:AccountInfo}){
 const host=useRef<HTMLDivElement|null>(null);const [loading,setLoading]=useState(true);const [error,setError]=useState("");const [expires,setExpires]=useState<string|null>(null);
 useEffect(()=>{
  let active=true;let pbi:service.Service|undefined;
  async function load(){setLoading(true);setError("");try{
   const config=await apiFetch<EmbedConfig>(instance,account,"/api/reports/powerbi/embed-config");if(!active)return;
   setExpires(config.expiration);
   if(!host.current) return;
   pbi=new service.Service(factories.hpmFactory,factories.wpmpFactory,factories.routerFactory);
   pbi.embed(host.current,{type:"report",id:config.report_id,embedUrl:config.embed_url,accessToken:config.embed_token,tokenType:models.TokenType.Embed,permissions:models.Permissions.Read,settings:{panes:{filters:{visible:true,expanded:false},pageNavigation:{visible:true}}}});
   setLoading(false);
  }catch(e){if(active){setError((e as Error).message);setLoading(false)}}}
  void load();return()=>{active=false;if(host.current&&pbi)pbi.reset(host.current)};
 },[instance,account]);
 return <section className="powerbi-live-panel"><div className="register-toolbar"><div><h2>Amberstone Power BI report</h2><p>Secure view-only embed using the App Service managed identity and short-lived embed tokens.</p></div><span className="section-tag">POWER BI · VIEW ONLY</span></div>
  <div className="powerbi-security-note"><ShieldCheck size={16}/><span>Report data is delivered by Power BI. The browser receives a short-lived view token; no Power BI password or client secret is stored in the frontend.</span></div>
  {loading&&<div className="table-message"><RefreshCw size={15}/> Connecting to Power BI…</div>}
  {error&&<div className="powerbi-config-error"><AlertCircle size={18}/><div><b>Power BI connection is not ready</b><p>{error}</p><small>Configure POWERBI_WORKSPACE_ID and POWERBI_REPORT_ID, then grant the Asset Portal App Service managed identity access to the Power BI tenant and workspace.</small></div></div>}
  <div ref={host} className="powerbi-embed-host" aria-label="Embedded Power BI report"/>
  {expires&&<p className="register-hint">Embed token expiry: {new Date(expires).toLocaleString("en-IN")}. Reload the report to obtain a new token.</p>}
 </section>;
}
