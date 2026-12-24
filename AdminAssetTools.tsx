import { useState } from "react";
import type { FormEvent } from "react";
import type { AccountInfo, IPublicClientApplication } from "@azure/msal-browser";
import { Box, BrainCircuit, FileSpreadsheet, Search, Sparkles } from "lucide-react";
import { apiFetch, type AssetRecord } from "./api";
import ExcelReconciliation from "./ExcelReconciliation";
import AssetResearchPanel from "./AssetResearchPanel";
import TechnicalProfilePanel from "./TechnicalProfilePanel";
import Asset3DPanel from "./Asset3DPanel";

type ToolSection = "Asset Intelligence" | "Excel Reconciliation" | "Technical Asset Profile" | "3D Asset Explorer";
export default function AdminAssetTools({section,instance,account}:{section:ToolSection;instance:IPublicClientApplication;account:AccountInfo}){
 const [assetCode,setAssetCode]=useState("");const [asset,setAsset]=useState<AssetRecord|null>(null);const [loading,setLoading]=useState(false);const [error,setError]=useState("");
 async function lookupAsset(event:FormEvent){event.preventDefault();if(!assetCode.trim())return;setLoading(true);setError("");setAsset(null);try{const rows=await apiFetch<AssetRecord[]>(instance,account,"/api/assets?search="+encodeURIComponent(assetCode.trim())+"&limit=10");const match=rows.find(row=>row.asset_code.toLowerCase()===assetCode.trim().toLowerCase());if(!match)throw new Error("No exact Asset ID match found.");setAsset(match);}catch(e){setError((e as Error).message)}finally{setLoading(false)}}
 if(section==="Excel Reconciliation")return <ExcelReconciliation instance={instance} account={account}/>;
 const Icon=section==="Asset Intelligence"?BrainCircuit:section==="Technical Asset Profile"?Sparkles:Box;
 const descriptions:Record<ToolSection,string>={"Asset Intelligence":"Capture official manufacturer documentation for the exact asset model, preserve source links and require Global Admin approval.","Excel Reconciliation":"Compare the source workbook with imported portal records.","Technical Asset Profile":"Review original asset data alongside model-specific specifications supported by approved manufacturer evidence.","3D Asset Explorer":"View an exact-model GLB/GLTF file only after its source and identity have been approved."};
 return <section className="admin-tools-panel">
  <div className="admin-tool-heading"><div className="admin-tool-icon"><Icon size={22}/></div><div><h2>{section}</h2><p>{descriptions[section]}</p></div></div>
  <form className="admin-tool-search" onSubmit={lookupAsset}><label>Major Asset ID<input value={assetCode} onChange={e=>setAssetCode(e.target.value.toUpperCase())} placeholder="e.g. LAP-0001" required/></label><button className="primary-button" disabled={loading}><Search size={14}/>{loading?"Searching…":"Find exact asset"}</button></form>
  {error&&<div className="error-banner">{error}</div>}
  {asset&&<>
   <div className="technical-profile"><div className="profile-id"><span>EXACT ASSET ID</span><strong>{asset.asset_code}</strong></div><div className="profile-grid"><div><span>Category</span><b>{asset.category}</b></div><div><span>Make</span><b>{asset.make||"Not recorded"}</b></div><div><span>Model</span><b>{asset.model||"Not recorded"}</b></div><div><span>Serial number</span><b>{asset.serial_number||"Missing — reconciliation alert"}</b></div></div></div>
   {section==="Asset Intelligence"?<AssetResearchPanel instance={instance} account={account} asset={asset}/>:section==="Technical Asset Profile"?<TechnicalProfilePanel instance={instance} account={account} asset={asset}/>:<Asset3DPanel instance={instance} account={account} asset={asset}/>}
  </>}
  {!asset&&<div className="admin-tool-placeholder"><FileSpreadsheet size={30}/><h3>Start with an exact Asset ID</h3><p>Research and technical data must match a specific make/model. No generic model or assumed specification will be accepted.</p></div>}
 </section>;
}
