import { useEffect, useRef, useState } from 'react';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import {
  BarChart3, Bot, BookOpen, ChevronDown, Gauge, History, LayoutDashboard, LogOut, Menu,
  PanelLeftClose, PanelLeftOpen, Plus, Radar, Repeat, Settings, Sparkles, Ticket, Users, X, Check,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { NAV, ROLE_LABELS } from '../../utils/constants';
import { initials } from '../../utils/format';
import GlobalSearch from '../navigation/GlobalSearch';

const ICONS = { LayoutDashboard, Sparkles, Ticket, Users, Bot, Repeat, Radar, BookOpen, Gauge, BarChart3, History, Settings };

function Dropdown({ label, icon, children, align = 'right' }) {
  const [open, setOpen] = useState(false);
  const ref = useRef(null);
  useEffect(() => {
    const close = (e) => { if (ref.current && !ref.current.contains(e.target)) setOpen(false); };
    const esc = (e) => e.key === 'Escape' && setOpen(false);
    document.addEventListener('mousedown', close);
    document.addEventListener('keydown', esc);
    return () => { document.removeEventListener('mousedown', close); document.removeEventListener('keydown', esc); };
  }, []);
  return (
    <div className="menu" ref={ref}>
      <button className="btn secondary" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
        {icon}{label}<ChevronDown size={14} />
      </button>
      {open && <div className="menu-panel" role="menu" style={align === 'left' ? { left: 0, right: 'auto' } : undefined} onClick={() => setOpen(false)}>{children}</div>}
    </div>
  );
}

export default function AppLayout() {
  const { user, logout, isManager } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem('riq_collapsed') === '1');
  const [drawer, setDrawer] = useState(false);

  useEffect(() => { setDrawer(false); }, [location.pathname]);
  const toggleCollapse = () => setCollapsed((c) => { localStorage.setItem('riq_collapsed', c ? '0' : '1'); return !c; });

  const sections = NAV.map((s) => ({ ...s, items: s.items.filter((i) => !i.roles || i.roles.includes(user.role)) }))
    .filter((s) => s.items.length);

  return (
    <div className="app">
      <div className={`scrim ${drawer ? 'show' : ''}`} onClick={() => setDrawer(false)} />
      <aside className={`sidebar ${collapsed ? 'collapsed' : ''} ${drawer ? 'open' : ''}`} aria-label="Primary navigation">
        <div className="brand">
          <div className="brand-mark"><Check size={20} color="#fff" strokeWidth={3} /></div>
          <div className="brand-text">
            <div className="brand-name">Resolve<span>IQ</span></div>
            <div className="brand-tag">Intelligent Support.</div>
          </div>
          <button className="icon-btn mobile-only" style={{ marginLeft: 'auto', background: 'transparent', border: 0, color: '#fff' }}
            onClick={() => setDrawer(false)} aria-label="Close navigation"><X size={18} /></button>
        </div>
        <nav className="nav">
          {sections.map((section) => (
            <div key={section.section}>
              <div className="nav-section">{section.section}</div>
              {section.items.map((item) => {
                const Icon = ICONS[item.icon];
                return (
                  <NavLink key={item.to} to={item.to} end={item.end} title={collapsed ? item.label : undefined}
                    className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
                    <Icon size={18} /><span className="nav-label">{item.label}</span>
                  </NavLink>
                );
              })}
            </div>
          ))}
          <button className="nav-link" onClick={() => { logout(); navigate('/login'); }} title={collapsed ? 'Log out' : undefined}>
            <LogOut size={18} /><span className="nav-label">Log out</span>
          </button>
        </nav>
        <div className="sidebar-foot">
          <div className="avatar" aria-hidden="true">{initials(user.name)}</div>
          <div className="user-meta">
            <div className="user-name">{user.name}</div>
            <div className="user-role">{ROLE_LABELS[user.role]}</div>
          </div>
          <button className="icon-btn desktop-only" style={{ marginLeft: 'auto', background: 'transparent', border: '1px solid #2b3d85', color: '#cbd5e1' }}
            onClick={toggleCollapse} aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}>
            {collapsed ? <PanelLeftOpen size={16} /> : <PanelLeftClose size={16} />}
          </button>
        </div>
      </aside>

      <div className="main">
        <header className="topbar">
          <button className="icon-btn mobile-only" onClick={() => setDrawer(true)} aria-label="Open navigation"><Menu size={18} /></button>
          <GlobalSearch />
          <div className="row" style={{ marginLeft: 'auto' }}>
            <Dropdown label="Create" icon={<Plus size={15} />}>
              <button className="menu-item" role="menuitem" onClick={() => navigate('/tickets/new')}><Ticket size={15} /> New ticket</button>
              {isManager && <button className="menu-item" role="menuitem" onClick={() => navigate('/customers?new=1')}><Users size={15} /> New customer</button>}
              <button className="menu-item" role="menuitem" onClick={() => navigate('/knowledge?new=1')}><BookOpen size={15} /> New article</button>
            </Dropdown>
            <Dropdown label={<span className="desktop-only">{user.name}</span>} icon={<span className="avatar" style={{ width: 24, height: 24, fontSize: 11 }}>{initials(user.name)}</span>}>
              <div style={{ padding: '8px 10px' }}>
                <div style={{ fontWeight: 600 }}>{user.name}</div>
                <div className="muted" style={{ fontSize: 12.5 }}>{ROLE_LABELS[user.role]}</div>
              </div>
              <button className="menu-item" role="menuitem" onClick={() => navigate('/settings')}><Settings size={15} /> Profile & settings</button>
              <button className="menu-item" role="menuitem" onClick={() => { logout(); navigate('/login'); }}><LogOut size={15} /> Log out</button>
            </Dropdown>
          </div>
        </header>
        <main className="content" id="main-content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
