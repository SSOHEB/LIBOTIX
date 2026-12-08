import { StrictMode, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { Workbench } from './Workbench'
import { parseSection, parseTheme } from './state'
import type { Section, Theme } from './state'
import './styles.css'
import './workbench.css'
import './tokens.css'
import './refinements.css'

const sections: { id: Section; label: string; icon: string }[] = [
  { id: 'overview', label: 'Overview', icon: '01' },
  { id: 'investigations', label: 'Investigations', icon: '02' },
  { id: 'repositories', label: 'Repositories', icon: '03' },
  { id: 'experiments', label: 'Experiments', icon: '04' },
  { id: 'evidence', label: 'Evidence', icon: '05' },
  { id: 'recovery', label: 'Recovery', icon: '06' },
  { id: 'settings', label: 'Settings', icon: '07' },
]

function NavigationIcon({ name }: { name: Section }) {
  const paths: Record<Section, React.ReactNode> = {
    overview: <><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/></>,
    investigations: <><circle cx="10" cy="10" r="6"/><path d="m15 15 5 5"/></>,
    repositories: <><path d="M5 4h13v16H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2Z"/><path d="M7 4v16M10 8h5"/></>,
    experiments: <><path d="M9 3h6M10 3v6l-5 9a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-9V3M8 15h8"/></>,
    evidence: <><path d="M6 3h8l4 4v14H6zM14 3v5h4M9 12h6M9 16h6"/></>,
    recovery: <><path d="M4 12a8 8 0 1 0 3-6M4 4v5h5"/><path d="M12 8v4l3 2"/></>,
    settings: <><circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M19 5l-2 2M7 17l-2 2"/></>,
  }
  return <svg className="navigation-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[name]}</svg>
}

const unavailable: Record<Exclude<Section, 'overview'>, { title: string; description: string; dependency: string }> = {
  investigations: { title: 'Investigations', description: 'Investigation history and case details will appear here when the application API is connected.', dependency: 'Case service not connected' },
  repositories: { title: 'Repositories', description: 'Authorized repositories and failed CI jobs will appear here after a workspace and source connection are available.', dependency: 'Source connection not configured' },
  experiments: { title: 'Experiments', description: 'Inspect registered B, X, L and N arms, individual attempts and their evidence when a qualified execution boundary is available.', dependency: 'Execution boundary not qualified' },
  evidence: { title: 'Evidence', description: 'Logs, source excerpts, revision differences and provenance will appear here for an authorized investigation.', dependency: 'Evidence service not connected' },
  recovery: { title: 'Recovery', description: 'Review proposed patches, independent verification and eligible exports after the recovery workflow is available.', dependency: 'Recovery workflow not connected' },
  settings: { title: 'Settings', description: 'Workspace access, source connections and resource limits will be managed here when their services are available.', dependency: 'Workspace service not connected' },
}

function initialTheme(): Theme {
  try { return parseTheme(localStorage.getItem('libotix-theme')) } catch { return 'dark' }
}

function App() {
  const [section, setSection] = useState<Section>(() => parseSection(window.location.hash))
  const [theme, setTheme] = useState<Theme>(initialTheme)
  const [collapsed, setCollapsed] = useState(false)
  useEffect(() => {
    const updateRoute = () => setSection(parseSection(window.location.hash))
    window.addEventListener('hashchange', updateRoute)
    return () => window.removeEventListener('hashchange', updateRoute)
  }, [])
  const navigate = (next: Section) => { window.location.hash = next; setSection(next) }
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    try { localStorage.setItem('libotix-theme', theme) } catch { /* Theme still works for this session. */ }
  }, [theme])

  return <div className={`app-shell ${collapsed ? 'nav-collapsed' : ''}`}>
    <a className="skip-link" href="#main" onClick={event => { event.preventDefault(); document.getElementById('main')?.focus() }}>Skip to content</a>
    <aside className="sidebar">
      <div className="brand"><span className="brand-mark" aria-hidden="true"><i /><i /><i /><i /></span><span className="brand-name">LIBOTIX<small>INVESTIGATION SYSTEM</small></span><button className="collapse-nav" onClick={() => setCollapsed(!collapsed)} aria-label={collapsed ? 'Expand navigation' : 'Collapse navigation'} title={collapsed ? 'Expand navigation' : 'Collapse navigation'} aria-expanded={!collapsed}>☰</button></div>
      <div className="workspace-label"><span className="workspace-symbol" aria-hidden="true">L</span><span>Local workspace<small>Not connected</small></span><span className="workspace-dash" aria-hidden="true">—</span></div>
      <p className="nav-label">WORKSPACE</p>
      <nav aria-label="Workspace navigation">
        {sections.slice(0, 6).map(item => <button key={item.id} title={collapsed ? item.label : undefined} aria-label={item.label} className={`nav-item ${section === item.id ? 'active' : ''}`} onClick={() => navigate(item.id)} aria-current={section === item.id ? 'page' : undefined}><NavigationIcon name={item.id}/><span className="nav-text">{item.label}</span></button>)}
      </nav>
      <p className="nav-label system-label">SYSTEM</p>
      <nav aria-label="System navigation"><button title={collapsed ? 'Settings' : undefined} aria-label="Settings" className={`nav-item ${section === 'settings' ? 'active' : ''}`} onClick={() => navigate('settings')} aria-current={section === 'settings' ? 'page' : undefined}><NavigationIcon name="settings"/><span className="nav-text">Settings</span></button></nav>
      <div className="sidebar-bottom"><div className="status-indicator"><span className="status-dot" /> <span>Local foundation</span></div><p>Service connections are not yet configured.</p></div>
    </aside>
    <div className="main-column">
      <header className="topbar"><div className="breadcrumb"><span>WORKSPACE</span><b>/</b><strong>{sections.find(item => item.id === section)?.label}</strong></div><div className="top-actions"><button className="theme-button" onClick={() => setTheme(theme === 'light' ? 'dark' : 'light')} aria-label={`Switch to ${theme === 'light' ? 'dark' : 'light'} theme`}>{theme === 'light' ? 'Dark mode' : 'Light mode'}</button></div></header>
      <main id="main" tabIndex={-1}>{section === 'overview' ? <Workbench /> : section === 'investigations' ? <Overview navigate={navigate} /> : <Unavailable section={section} />}</main>
    </div>
  </div>
}

function Overview({ navigate }: { navigate: (section: Section) => void }) {
  return <div className="content">
    <div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-line" /> WORKSPACE / OVERVIEW</div><h1>Investigation overview<span className="heading-period">.</span></h1><p>A clearer path from CI failure to verified cause.</p></div><span className="heading-note">SESSION <strong>NOT CONNECTED</strong></span></div>
    <div className="notice" role="status"><span className="notice-icon" aria-hidden="true">i</span><div><strong>You're viewing the frontend foundation.</strong><span> Live investigations, source connections and execution are not available yet.</span></div><span className="notice-label">LOCAL PREVIEW</span></div>
    <section aria-labelledby="activity-heading" className="activity-section"><div className="section-heading"><div><span className="section-kicker">01 / ACTIVITY</span><h2 id="activity-heading">Investigation activity</h2></div><button className="text-button" onClick={() => navigate('investigations')}>View investigations <span aria-hidden="true">↗</span></button></div>
      <div className="activity-grid"><div className="activity-primary"><div className="panel-top"><span>INVESTIGATIONS</span><span>STATUS</span></div><div className="empty-activity"><div className="empty-symbol" aria-hidden="true"><span /><span /><span /></div><div><h3>No investigation data available</h3><p>When the case service is connected, your investigation history and active work will appear here.</p></div></div><div className="panel-foot"><span><i className="tiny-dot" /> Case service not connected</span><span>—</span></div></div>
      <aside className="scope-panel"><div className="panel-top"><span>WORKSPACE STATUS</span><span>UNAVAILABLE</span></div><div className="scope-row"><span>Source connection</span><strong>Not configured</strong></div><div className="scope-row"><span>AI Gateway</span><strong>Not qualified</strong></div><div className="scope-row"><span>Execution boundary</span><strong>Not qualified</strong></div><div className="scope-row"><span>Artifact storage</span><strong>Not connected</strong></div><div className="scope-caption">Availability is shown only when it can be verified.</div></aside></div>
    </section>
    <section className="method-section" aria-labelledby="method-heading"><div className="section-heading"><div><span className="section-kicker">02 / THE METHOD</span><h2 id="method-heading">From failure to evidence</h2></div><span className="section-aside">HOW LIBOTIX IS DESIGNED TO WORK</span></div><p className="section-description">A structured investigation brings separate signals together without treating a model's suggestion as a verified finding.</p>
      <div className="method-grid"><div className="method-item"><span className="method-number">01</span><div className="method-graphic signal-graphic" aria-hidden="true"><i /><i /><i /></div><h3>Collect the context</h3><p>Bring authorized failures, revisions and evidence into one investigation.</p><span className="method-caption">REPOSITORIES + CI</span></div><div className="method-item"><span className="method-number">02</span><div className="method-graphic hypothesis-graphic" aria-hidden="true"><i /><i /><i /></div><h3>Test explanations</h3><p>Compare candidate factors with controlled experiments and independent checks.</p><span className="method-caption">HYPOTHESES + CONTROLS</span></div><div className="method-item"><span className="method-number">03</span><div className="method-graphic evidence-graphic" aria-hidden="true"><i /><i /><i /></div><h3>Review what holds</h3><p>Inspect scoped findings, uncertainty and recovery proposals alongside their evidence.</p><span className="method-caption">FINDINGS + RECOVERY</span></div></div>
    </section>
    <section className="principle-row" aria-label="Verification principle"><span className="principle-mark" aria-hidden="true">≠</span><div><strong>A proposal is not a verdict.</strong><p>Only the deterministic verifier can determine a finding. Missing or invalid evidence remains unresolved.</p></div><span className="principle-ref">CP-R1 / RP-R1</span></section>
    <footer><span>LIBOTIX <b>/</b> LOCAL FOUNDATION</span><span>Evidence first. Decisions in scope.</span></footer>
  </div>
}

function Unavailable({ section }: { section: Exclude<Section, 'overview'> }) {
  const item = unavailable[section]
  return <div className="content"><div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-line" /> WORKSPACE / {item.title.toUpperCase()}</div><h1>{item.title}<span className="heading-period">.</span></h1><p>Workspace capability</p></div></div><section className="unavailable-panel" aria-labelledby="unavailable-heading"><span className="unavailable-label">NOT AVAILABLE</span><h2 id="unavailable-heading">{item.dependency}</h2><p>{item.description}</p><p className="unavailable-note">This is an S01 frontend foundation. No live service result is being shown.</p></section></div>
}

const root = document.getElementById('root')
if (!root) throw new Error('Application root is missing')
createRoot(root).render(<StrictMode><App /></StrictMode>)
