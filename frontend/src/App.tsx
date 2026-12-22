import { useEffect, useMemo, useState } from "react";
import { useMsal } from "@azure/msal-react";
import {
  Activity, ArrowDownRight, ArrowUpRight, Boxes, BriefcaseBusiness, Building2,
  ChartNoAxesCombined, ChevronDown, ClipboardList, Clock3, FileBarChart2,
  Laptop, LogOut, Menu, Monitor, PackageCheck, Printer, QrCode, Search,
  Settings, ShieldCheck, Tablet, Wrench, X,
} from "lucide-react";
import { apiFetch, CurrentUser } from "./api";
import { loginRequest } from "./authConfig";

type Category = "Laptop" | "Desktop" | "Tabs" | "Printers";
type Section = "Dashboard" | "Asset Register" | "Assignments" | "Asset Movements" | "Repairs & Maintenance" | "QR Verification" | "Lifecycle & Warranty" | "Reports & Power BI" | "Audit Trail" | "Administration";

const nav: { label: Section; icon: typeof Boxes }[] = [
  { label: "Dashboard", icon: ChartNoAxesCombined },
  { label: "Asset Register", icon: Boxes },
  { label: "Assignments", icon: ClipboardList },
  { label: "Asset Movements", icon: Building2 },
  { label: "Repairs & Maintenance", icon: Wrench },
  { label: "QR Verification", icon: QrCode },
  { label: "Lifecycle & Warranty", icon: Clock3 },
  { label: "Reports & Power BI", icon: FileBarChart2 },
  { label: "Audit Trail", icon: Activity },
  { label: "Administration", icon: Settings },
];

const categories: { label: Category; icon: typeof Laptop; description: string }[] = [
  { label: "Laptop", icon: Laptop, description: "Portable computers" },
  { label: "Desktop", icon: Monitor, description: "Desktop computers" },
  { label: "Tabs", icon: Tablet, description: "Tablets and handhelds" },
  { label: "Printers", icon: Printer, description: "Printers and scanners" },
];

export default function App() {
  const { instance, accounts } = useMsal();
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [section, setSection] = useState<Section>("Dashboard");
  const [category, setCategory] = useState<Category | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const account = instance.getActiveAccount() ?? accounts[0] ?? null;
  const isAdmin = user?.role === "global_admin";

  useEffect(() => {
    if (!account) { setLoading(false); return; }
    instance.setActiveAccount(account);
    apiFetch<CurrentUser>(instance, account, "/me")
      .then(setUser)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, [account, instance]);

  const title = useMemo(() => category ? `${category} Assets` : section, [category, section]);

  async function signIn() {
    await instance.loginRedirect(loginRequest);
  }
  async function signOut() {
    await instance.logoutRedirect({ account: account ?? undefined });
  }

  if (!account) {
    return <main className="login-screen"><div className="login-panel">
      <div className="brand-mark">A</div><div className="eyebrow">AMBERSTONE PROPERTIES</div>
      <h1>Asset Management</h1><p>Secure access to the Amberstone asset lifecycle platform.</p>
      {error && <div className="error-banner">{error}</div>}
      <button className="primary-button login-button" onClick={signIn}>Continue with Microsoft 365</button>
      <span className="login-note"><ShieldCheck size={15}/> Protected by Microsoft Entra ID</span>
    </div></main>;
  }

  return <div className="app-shell">
    {sidebarOpen && <button className="mobile-scrim" aria-label="Close navigation" onClick={() => setSidebarOpen(false)} />}
    <aside className={`sidebar ${sidebarOpen ? "sidebar-open" : ""}`}>
      <div className="brand"><div className="brand-symbol">A</div><div><strong>AMBERSTONE</strong><span>ASSET MANAGEMENT</span></div><button className="mobile-close" onClick={() => setSidebarOpen(false)}><X size={18}/></button></div>
      <div className="nav-caption">WORKSPACE</div>
      <nav>{nav.filter(item => item.label !== "Administration" || isAdmin).map(item => {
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
        <div className="top-actions"><button className="icon-button" aria-label="Search"><Search size={18}/></button>
          <div className="profile"><div className="avatar">{(account.name ?? account.username).slice(0,1).toUpperCase()}</div><div className="profile-copy"><b>{account.name ?? account.username}</b><span>{user?.role?.replaceAll("_"," ") ?? "Verifying access"}</span></div><button className="icon-button" onClick={signOut} aria-label="Sign out"><LogOut size={17}/></button></div>
        </div>
      </header>

      <div className="page-content">
        {loading ? <div className="loading-state">Verifying your access…</div> : error ? <div className="access-panel"><ShieldCheck size={28}/><h2>Access could not be verified</h2><p>{error}</p><button className="secondary-button" onClick={() => window.location.reload()}>Try again</button></div> : !user ? <div className="access-panel"><ShieldCheck size={28}/><h2>Access not authorised</h2><p>Your Microsoft account is authenticated, but it does not have an approved Asset Management role.</p></div> : <>
          <div className="page-heading"><div><div className="eyebrow">AMBERSTONE PROPERTIES <span>•</span> ASSET INTELLIGENCE</div><h1>{title}</h1><p>Manage and understand the organisation’s technology assets.</p></div><div className="heading-date">INTERNAL PORTAL <span>•</span> {new Date().toLocaleDateString("en-IN",{day:"2-digit",month:"short",year:"numeric"})}</div></div>

          {section === "Dashboard" && !category ? <>
            <div className="stat-grid">
              <Stat icon={Boxes} label="Total Assets" />
              <Stat icon={BriefcaseBusiness} label="Assigned Assets" />
              <Stat icon={PackageCheck} label="Available Stock" />
              <Stat icon={Wrench} label="Under Repair" />
            </div>
            <div className="section-heading"><div><h2>Asset categories</h2><p>Select a category to explore its asset register and analytics.</p></div><span className="section-tag">4 CATEGORIES</span></div>
            <div className="category-grid">{categories.map(item => <button className="category-card" key={item.label} onClick={() => setCategory(item.label)}>
              <div className="category-icon"><item.icon size={24}/></div><div className="category-copy"><h3>{item.label}</h3><p>{item.description}</p></div><div className="category-arrow">↗</div>
              <div className="category-count">— <span>registered assets</span></div>
            </button>)}</div>
            <div className="analytics-placeholder"><div className="analytics-icon"><ChartNoAxesCombined size={21}/></div><div><h3>Asset analytics</h3><p>Power BI reports will be connected here with interactive category filters.</p></div><span>POWER BI</span></div>
          </> : <div className="content-placeholder">
            <div className="placeholder-icon">{category ? <Laptop size={25}/> : <ClipboardList size={25}/>}</div>
            <h2>{category ? `${category} register` : section}</h2>
            <p>{category ? "The filtered asset register and category analytics will appear here once the secure data API is connected." : "This workspace is included in the approved build scope. Its data workflows will be enabled as the API and database modules are implemented."}</p>
            {category && <button className="secondary-button" onClick={() => setCategory(null)}>Back to overview</button>}
          </div>}
          <footer className="page-footer"><span>AMBERSTONE PROPERTIES</span><span>Confidential • Internal Use Only</span></footer>
        </>}
      </div>
    </main>
  </div>;
}

function Stat({ icon: Icon, label }: { icon: typeof Boxes; label: string }) {
  return <div className="stat-card"><div className="stat-top"><span>{label}</span><div className="stat-icon"><Icon size={18}/></div></div><strong>—</strong><div className="stat-foot">Awaiting verified asset data</div></div>;
}
