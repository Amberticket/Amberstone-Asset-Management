import { useEffect, useMemo, useRef, useState } from "react";
import { useMsal } from "@azure/msal-react";
import {
  AlertTriangle, Boxes, BriefcaseBusiness, FileSpreadsheet, BrainCircuit, Box, Sparkles, History, ScanLine,
  ChartNoAxesCombined, ClipboardList, Clock3, FileBarChart2,
  Keyboard, Laptop, LogOut, Menu, Monitor, Printer, QrCode, Search, Smartphone,
  ShieldCheck, Tablet, Wrench, X,
} from "lucide-react";
import { apiFetch } from "./api";
import type { AssetRecord, CurrentUser, DashboardSummary } from "./api";
import { loginRequest } from "./authConfig";
import IODeviceManager from "./IODeviceManager";
import AssetRegister from "./AssetRegister";
import ReconciliationAlerts from "./ReconciliationAlerts";
import AssignmentManager from "./AssignmentManager";
import ExcelImportManager from "./ExcelImportManager";
import LifecycleWorkspace from "./LifecycleWorkspace";
import QRVerification from "./QRVerification";
import AdminAssetTools from "./AdminAssetTools";
import HistoryWorkspace from "./HistoryWorkspace";
import UserManagement from "./UserManagement";
import ReportsWorkspace from "./ReportsWorkspace";
import InventoryVerification from "./InventoryVerification";

type Category = "Laptop" | "Desktop" | "Tabs" | "Printers" | "Phone";
type AssetStatus = "Active" | "Stock" | "Backup stock" | "Fresh stock" | "Repair" | "Scrap";
type Section = "Dashboard" | "Asset Register" | "I/O Devices" | "Assignments" | "Repairs & Maintenance" | "QR Code Generator" | "Lifecycle & Warranty" | "Reports" | "History" | "Reconciliation Alerts" | "Import & Export" | "Asset Intelligence" | "Excel Reconciliation" | "Technical Asset Profile" | "3D Asset Explorer" | "User Management" | "Inventory Verification";

const nav: { label: Section; icon: typeof Boxes }[] = [
  { label: "Dashboard", icon: ChartNoAxesCombined },
  { label: "User Management", icon: BriefcaseBusiness },
  { label: "Asset Register", icon: Boxes },
  { label: "I/O Devices", icon: Keyboard },
  { label: "Assignments", icon: ClipboardList },
  { label: "Repairs & Maintenance", icon: Wrench },
  { label: "QR Code Generator", icon: QrCode },
  { label: "Inventory Verification", icon: ScanLine },
  { label: "Lifecycle & Warranty", icon: Clock3 },
  { label: "Reports", icon: FileBarChart2 },
  { label: "History", icon: History },
  { label: "Reconciliation Alerts", icon: AlertTriangle },
  { label: "Import & Export", icon: FileSpreadsheet },
  { label: "Asset Intelligence", icon: Sparkles },
  { label: "Excel Reconciliation", icon: FileSpreadsheet },
  { label: "Technical Asset Profile", icon: BrainCircuit },
  { label: "3D Asset Explorer", icon: Box },
];

const categories: { label: Category; icon: typeof Laptop; description: string }[] = [
  { label: "Laptop", icon: Laptop, description: "Portable computers" },
  { label: "Desktop", icon: Monitor, description: "Desktop computers" },
  { label: "Tabs", icon: Tablet, description: "Tablets and handhelds" },
  { label: "Printers", icon: Printer, description: "Printers and scanners" },
  { label: "Phone", icon: Smartphone, description: "Company mobile devices" },
];

const dashboardStatuses: { label: AssetStatus; description: string; tone: string }[] = [
  { label: "Active", description: "Currently assigned and in use", tone: "active" },
  { label: "Stock", description: "Available inventory", tone: "stock" },
  { label: "Backup stock", description: "Reserved replacement devices", tone: "backup" },
  { label: "Fresh stock", description: "Newly purchased inventory", tone: "fresh" },
  { label: "Repair", description: "Under repair or maintenance", tone: "repair" },
  { label: "Scrap", description: "Retired or scrapped assets", tone: "scrap" },
];

export default function App() {
  const { instance, accounts } = useMsal();
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [assetRows, setAssetRows] = useState<AssetRecord[]>([]);
  const [assetLoading, setAssetLoading] = useState(false);
  const [assetError, setAssetError] = useState("");
  const [section, setSection] = useState<Section>("Dashboard");
  const [category, setCategory] = useState<Category | null>(null);
  const [dashboardStatus, setDashboardStatus] = useState<AssetStatus | "">("");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [globalSearchOpen, setGlobalSearchOpen] = useState(false);
  const [globalSearch, setGlobalSearch] = useState("");
  const [globalSearchRows, setGlobalSearchRows] = useState<AssetRecord[]>([]);
  const [globalSearchLoading, setGlobalSearchLoading] = useState(false);
  const [globalSearchError, setGlobalSearchError] = useState("");
  const [assetRegisterInitialSearch, setAssetRegisterInitialSearch] = useState("");

  const account = instance.getActiveAccount() ?? accounts[0] ?? null;
  const accountKey = account?.homeAccountId ?? account?.localAccountId ?? account?.username ?? null;
  const accountRef = useRef(account);
  accountRef.current = account;
  const isAdmin = user?.role === "admin";

  useEffect(() => {
    let active = true;
    const currentAccount = accountRef.current;
    if (!currentAccount) { setLoading(false); return () => { active = false; }; }
    instance.setActiveAccount(currentAccount);
    apiFetch<CurrentUser>(instance, currentAccount, "/me")
      .then(async (me) => {
        if (!active) return;
        setUser(me);
        try {
          const data = await apiFetch<DashboardSummary>(instance, currentAccount, "/api/dashboard/summary");
          if (active) setSummary(data);
        } catch (e) {
          if (active) setError((e as Error).message);
        }
      })
      .catch((e: Error) => { if (active) setError(e.message); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [accountKey, instance]);

  useEffect(() => {
    let active = true;
    const currentAccount = accountRef.current;
    if (!currentAccount || !user || !category) return () => { active = false; };
    setAssetLoading(true);
    setAssetError("");
    const query = `/api/assets?category=${encodeURIComponent(category)}&limit=200`;
    apiFetch<AssetRecord[]>(instance, currentAccount, query)
      .then((rows) => { if (active) setAssetRows(rows); })
      .catch((e: Error) => { if (active) setAssetError(e.message); })
      .finally(() => { if (active) setAssetLoading(false); });
    return () => { active = false; };
  }, [category, accountKey, instance, user]);

  const title = useMemo(() => category ? `${category} Assets` : section, [category, section]);

  useEffect(() => {
    let active = true;
    const term = globalSearch.trim();
    const currentAccount = accountRef.current;
    if (!globalSearchOpen || term.length < 2 || !currentAccount || !user) {
      setGlobalSearchRows([]);
      setGlobalSearchLoading(false);
      setGlobalSearchError("");
      return () => { active = false; };
    }
    setGlobalSearchLoading(true);
    setGlobalSearchError("");
    apiFetch<AssetRecord[]>(instance, currentAccount, `/api/assets?search=${encodeURIComponent(term)}&limit=20`)
      .then(rows => { if (active) setGlobalSearchRows(rows); })
      .catch((e: Error) => { if (active) setGlobalSearchError(e.message); })
      .finally(() => { if (active) setGlobalSearchLoading(false); });
    return () => { active = false; };
  }, [globalSearch, globalSearchOpen, accountKey, instance, user]);

  async function signIn() {
    await instance.loginRedirect(loginRequest);
  }
  async function signOut() {
    await instance.logoutRedirect({ account: account ?? undefined });
  }

  if (!account) {
    return <main className="login-screen"><div className="login-panel">
      <img className="brand-mark brand-logo-login" src="/amberstone-official.webp" alt="Amberstone Properties" /><div className="eyebrow">AMBERSTONE PROPERTIES</div>
      <h1>Asset Management</h1><p>Secure access to the Amberstone asset lifecycle platform.</p>
      {error && <div className="error-banner">{error}</div>}
      <button className="primary-button login-button" onClick={signIn}>Continue with Microsoft 365</button>
      <span className="login-note"><ShieldCheck size={15}/> Protected by Microsoft Entra ID</span>
    </div></main>;
  }

  return <div className="app-shell">
    {sidebarOpen && <button className="mobile-scrim" aria-label="Close navigation" onClick={() => setSidebarOpen(false)} />}
    <aside className={`sidebar ${sidebarOpen ? "sidebar-open" : ""}`}>
      <div className="brand"><img className="brand-logo-sidebar" src="/amberstone-official.webp" alt="Amberstone Properties" /><div><strong>AMBERSTONE</strong><span>ASSET MANAGEMENT</span></div><button className="mobile-close" onClick={() => setSidebarOpen(false)}><X size={18}/></button></div>
      <div className="nav-caption">WORKSPACE</div>
      <nav>{nav.filter(item => (!["Administration", "Reconciliation Alerts", "Import & Export", "Asset Intelligence", "Excel Reconciliation", "Technical Asset Profile", "3D Asset Explorer"].includes(item.label)) || isAdmin).map(item => {
        const Icon = item.icon;
        return <button key={item.label} className={`nav-item ${section === item.label && !category ? "active" : ""}`} onClick={() => { setSection(item.label); setCategory(null); setSidebarOpen(false); }}>
          <Icon size={18}/><span>{item.label}</span>
        </button>;
      })}</nav>
      <div className="sidebar-bottom"><div className="secure-note"><ShieldCheck size={16}/><span>Entra ID secured<br/><b>Private workspace</b></span></div></div>
    </aside>

    <main className="main-area">
      <header className="topbar">
        <button className="mobile-menu" onClick={() => setSidebarOpen(true)}><Menu size={20}/></button>
        <div className="breadcrumb">Workspace <span>/</span> <b>{title}</b></div>
        <div className="top-actions"><button className="icon-button" aria-label="Search assets" title="Search assets" onClick={() => { setGlobalSearch(""); setGlobalSearchRows([]); setGlobalSearchError(""); setGlobalSearchOpen(true); }}><Search size={18}/></button>
          <div className="profile"><div className="avatar">{(account.name ?? account.username).slice(0,1).toUpperCase()}</div><div className="profile-copy"><b>{account.name ?? account.username}</b><span>{user?.role?.replaceAll("_"," ") ?? "Verifying access"}</span></div><button className="icon-button" onClick={signOut} aria-label="Sign out"><LogOut size={17}/></button></div>
        </div>
      </header>

      {globalSearchOpen && <div className="global-search-scrim" role="presentation" onMouseDown={event => { if (event.target === event.currentTarget) setGlobalSearchOpen(false); }}><section className="global-search-dialog" role="dialog" aria-modal="true" aria-label="Search assets"><div className="global-search-heading"><div><span className="eyebrow">PORTAL SEARCH</span><h2>Find an asset</h2></div><button className="icon-button" aria-label="Close search" onClick={() => setGlobalSearchOpen(false)}><X size={18}/></button></div><div className="global-search-input"><Search size={17}/><input autoFocus value={globalSearch} onChange={event => setGlobalSearch(event.target.value)} placeholder="Asset ID, serial, make, model or assigned employee" onKeyDown={event => { if (event.key === "Escape") setGlobalSearchOpen(false); }} /></div>{globalSearchError && <div className="error-banner">{globalSearchError}</div>}{globalSearch.trim().length < 2 ? <div className="global-search-hint">Enter at least 2 characters to search the asset register.</div> : globalSearchLoading ? <div className="table-message">Searching assets…</div> : globalSearchRows.length === 0 ? <div className="table-message">No matching assets found.</div> : <div className="global-search-results">{globalSearchRows.map(asset => <button key={asset.id} className="global-search-result" onClick={() => { setAssetRegisterInitialSearch(asset.asset_code); setDashboardStatus(""); setCategory(null); setSection("Asset Register"); setGlobalSearchOpen(false); }}><span className="asset-code">{asset.asset_code}</span><span className="global-search-result-main"><b>{[asset.make, asset.model].filter(Boolean).join(" · ") || asset.category}</b><small>{asset.category}</small></span><span className="global-search-result-meta">{asset.status}</span></button>)}</div>}</section></div>}
      <div className="page-content">
        {loading ? <div className="loading-state">Verifying your access…</div> : error ? <div className="access-panel"><ShieldCheck size={28}/><h2>Access could not be verified</h2><p>{error}</p><button className="secondary-button" onClick={() => window.location.reload()}>Try again</button></div> : !user ? <div className="access-panel"><ShieldCheck size={28}/><h2>Access not authorised</h2><p>This Microsoft 365 account has not yet been granted Asset Portal access.</p></div> : <>
          <div className="page-heading"><div><div className="eyebrow">AMBERSTONE PROPERTIES <span>•</span> ASSET INTELLIGENCE</div><h1>{title}</h1><p>Manage and understand the organisation’s technology assets.</p></div><div className="heading-date">INTERNAL PORTAL <span>•</span> {new Date().toLocaleDateString("en-IN",{day:"2-digit",month:"short",year:"numeric"})}</div></div>

          {section === "User Management" ? <UserManagement instance={instance} account={account} /> : section === "Dashboard" && !category ? <>
            <div className="section-heading"><div><h2>Asset status overview</h2><p>Select a status to open the matching asset register.</p></div><span className="section-tag">LIVE INVENTORY</span></div>
            <div className="category-grid dashboard-status-grid">{dashboardStatuses.map(item => <button type="button" className="category-card dashboard-status-card" key={item.label} onClick={() => { setDashboardStatus(item.label); setAssetRegisterInitialSearch(""); setCategory(null); setSection("Asset Register"); }}>
              <div className={`category-icon status-icon-${item.tone}`}><Boxes size={24}/></div><div className="category-copy"><h3>{item.label}</h3><p>{item.description}</p></div><div className="category-arrow">↗</div>
              <div className="category-count">{summary?.status_counts?.[item.label] ?? "—"} <span>assets</span></div>
            </button>)}</div>
            <div className="dashboard-overview-note"><div className="analytics-icon"><ChartNoAxesCombined size={21}/></div><div><h3>Operational overview</h3><p>Live counts are grouped by asset status. Select any card to review the underlying records.</p></div></div>
            <div className="section-heading category-overview-heading"><div><h2>Inventory by category</h2><p>Open a category to review its registered assets.</p></div><span className="section-tag">ASSET REGISTER</span></div>
            <div className="category-grid">{categories.map(item => <button type="button" className="category-card" key={item.label} onClick={() => { setCategory(item.label); setDashboardStatus(""); setAssetRegisterInitialSearch(""); }}>
              <div className="category-icon"><item.icon size={24}/></div><div className="category-copy"><h3>{item.label}</h3><p>{item.description}</p></div><div className="category-arrow">↗</div>
              <div className="category-count">{summary?.categories?.[item.label] ?? "—"} <span>registered assets</span></div>
            </button>)}</div>
          </> : category ? <section className="asset-list-panel">
            <div className="asset-list-heading"><div><h2>{category} register</h2><p>Filtered records from the verified asset database.</p></div><button className="secondary-button" onClick={() => setCategory(null)}>Back to overview</button></div>
            {assetLoading ? <div className="table-message">Loading asset records…</div> : assetError ? <div className="table-message error-text">{assetError}</div> : assetRows.length === 0 ? <div className="table-message">No asset records are available in this category.</div> :
              <div className="table-scroll"><table className="asset-table"><thead><tr><th>ASSET ID</th><th>ASSET</th><th>STATUS</th><th>ASSIGNED TO</th><th>DEPARTMENT</th><th>LOCATION</th></tr></thead><tbody>
                {assetRows.map((asset) => <tr key={asset.id}><td className="asset-code">{asset.asset_code}</td><td><b>{asset.name}</b><span>{[asset.make, asset.model].filter(Boolean).join(" ")}</span></td><td><span className={`status-pill status-${asset.status.toLowerCase().replaceAll(" ","-")}`}>{asset.status.replaceAll("_"," ")}</span></td><td>{asset.assigned_employee_name || "Unassigned"}</td><td>{asset.department || "—"}</td><td>{asset.location || "—"}</td></tr>)}
              </tbody></table></div>}
          </section> : section === "Reports" && !category ? <>
            <div className="section-heading"><div><h2>Asset analytics</h2><p>Select a category to filter the asset analysis and detailed records.</p></div><span className="section-tag">POWER BI</span></div>
            <div className="category-grid">{categories.map(item => <button className="category-card" key={item.label} onClick={() => setCategory(item.label)}>
              <div className="category-icon"><item.icon size={24}/></div><div className="category-copy"><h3>{item.label}</h3><p>{item.description}</p></div><div className="category-arrow">↗</div>
              <div className="category-count">{summary?.categories?.[item.label] ?? "—"} <span>registered assets</span></div>
            </button>)}</div>
            <ReportsWorkspace instance={instance} account={account} />
          </> : section === "Asset Register" ? <AssetRegister instance={instance} account={account} isAdmin={isAdmin} initialSearch={assetRegisterInitialSearch} initialStatus={dashboardStatus} /> : section === "I/O Devices" ? <IODeviceManager instance={instance} account={account} isAdmin={isAdmin} /> : section === "Assignments" ? <AssignmentManager instance={instance} account={account} isAdmin={isAdmin} /> : section === "Reconciliation Alerts" ? <ReconciliationAlerts instance={instance} account={account} /> : section === "Import & Export" ? <ExcelImportManager instance={instance} account={account} /> : (section === "Asset Intelligence" || section === "Excel Reconciliation" || section === "Technical Asset Profile" || section === "3D Asset Explorer") ? <AdminAssetTools section={section} instance={instance} account={account} /> : section === "QR Code Generator" ? <QRVerification instance={instance} account={account} /> : section === "Inventory Verification" ? <InventoryVerification instance={instance} account={account} /> : section === "History" ? <HistoryWorkspace instance={instance} account={account} /> : (section === "Repairs & Maintenance" || section === "Lifecycle & Warranty") ? <LifecycleWorkspace section={section} instance={instance} account={account} isAdmin={isAdmin} /> : <div className="content-placeholder">
            <div className="placeholder-icon"><ClipboardList size={25}/></div>
            <h2>{section}</h2>
            <p>This workspace is included in the approved build scope. Its data workflows will be enabled as the API and database modules are implemented.</p>
          </div>}
          <footer className="page-footer"><span>AMBERSTONE PROPERTIES</span><span>Confidential • Internal Use Only</span></footer>
        </>}
      </div>
    </main>
  </div>;
}

