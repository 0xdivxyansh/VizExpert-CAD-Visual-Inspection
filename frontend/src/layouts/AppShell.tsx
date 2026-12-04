import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  Activity,
  ChevronLeft,
  ChevronRight,
  Cpu,
  FileBarChart2,
  History,
  Layers,
  LayoutDashboard,
  Menu,
  PlaySquare,
  Settings,
  X,
} from 'lucide-react';
import { Link, NavLink, useLocation } from 'react-router-dom';
import { api } from '../services/api';

const NAV_ITEMS = [
  { to: '/', label: 'Overview', icon: LayoutDashboard },
  { to: '/new', label: 'New Inspection', icon: PlaySquare },
  { to: '/explorer', label: 'Component Explorer', icon: Layers },
  { to: '/history', label: 'Inspection History', icon: History },
  { to: '/reports', label: 'Reports', icon: FileBarChart2 },
  { to: '/architecture', label: 'System Architecture', icon: Cpu },
  { to: '/settings', label: 'Settings', icon: Settings },
];

function getPageMeta(pathname: string): { title: string; crumbs: { label: string; to?: string }[] } {
  if (pathname === '/') return { title: 'Overview Dashboard', crumbs: [{ label: 'VizExpert', to: '/' }, { label: 'Overview' }] };
  if (pathname === '/new') return { title: 'New Inspection', crumbs: [{ label: 'VizExpert', to: '/' }, { label: 'New Inspection' }] };
  if (pathname.startsWith('/inspections/')) {
    const id = pathname.split('/')[2] || '';
    return {
      title: `Inspection Workspace · ${id}`,
      crumbs: [
        { label: 'VizExpert', to: '/' },
        { label: 'History', to: '/history' },
        { label: `Inspection ${id}` },
      ],
    };
  }
  if (pathname === '/explorer') return { title: 'Component Explorer', crumbs: [{ label: 'VizExpert', to: '/' }, { label: 'Component Explorer' }] };
  if (pathname === '/history') return { title: 'Inspection History', crumbs: [{ label: 'VizExpert', to: '/' }, { label: 'Inspection History' }] };
  if (pathname === '/reports') return { title: 'Inspection Reports & Exports', crumbs: [{ label: 'VizExpert', to: '/' }, { label: 'Reports' }] };
  if (pathname === '/architecture') return { title: 'System & Metrology Architecture', crumbs: [{ label: 'VizExpert', to: '/' }, { label: 'System Architecture' }] };
  if (pathname === '/settings') return { title: 'Inspection Settings', crumbs: [{ label: 'VizExpert', to: '/' }, { label: 'Settings' }] };
  return { title: 'VizExpert', crumbs: [{ label: 'VizExpert', to: '/' }] };
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const meta = getPageMeta(location.pathname);

  const healthQuery = useQuery({
    queryKey: ['health'],
    queryFn: api.health,
    refetchInterval: 20000,
    retry: 1,
  });

  const isConnected = healthQuery.data?.status === 'ok';

  return (
    <div className="flex min-h-screen bg-[#F4F6F8] text-[#172532]">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded focus:bg-[#245B78] focus:px-3 focus:py-2 focus:text-sm focus:font-medium focus:text-white"
      >
        Skip to main content
      </a>

      {/* Desktop Sidebar */}
      <aside
        className={`hidden md:flex md:flex-col md:shrink-0 bg-[#152330] text-slate-200 transition-all duration-150 ${
          collapsed ? 'w-16' : 'w-60'
        }`}
      >
        <div className="flex h-14 items-center justify-between border-b border-white/10 px-3">
          <Link to="/" className="flex items-center gap-2.5 overflow-hidden">
            {/* Original Geometric VizExpert Logo */}
            <svg width="28" height="28" viewBox="0 0 28 28" fill="none" aria-hidden="true" className="shrink-0">
              <rect x="2" y="2" width="24" height="24" rx="4" stroke="#60A5FA" strokeWidth="1.75" />
              <polygon points="14,6 21,10 21,18 14,22 7,18 7,10" stroke="#E2E8F0" strokeWidth="1.5" fill="#245B78" fillOpacity="0.45" />
              <circle cx="14" cy="14" r="2.6" fill="#22C55E" />
            </svg>
            {!collapsed && (
              <div className="leading-tight">
                <span className="block text-sm font-semibold tracking-tight text-white">VizExpert</span>
                <span className="block text-[10px] uppercase tracking-wider text-slate-400">CAD Inspection</span>
              </div>
            )}
          </Link>
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            className="rounded p-1 text-slate-400 hover:bg-white/10 hover:text-white"
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        </div>

        <nav aria-label="Primary" className="flex-1 space-y-1 p-2">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                `flex items-center gap-2.5 rounded px-2.5 py-2 text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-[#245B78] text-white'
                    : 'text-slate-300 hover:bg-white/10 hover:text-white'
                }`
              }
              title={collapsed ? label : undefined}
            >
              <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
              {!collapsed && <span className="truncate">{label}</span>}
            </NavLink>
          ))}
        </nav>

        {!collapsed && (
          <div className="border-t border-white/10 px-3 py-2.5 text-[11px] text-slate-400">
            <div>Engine: Hybrid CAD-CV v1.0</div>
            <div className="tabular-nums">Local Workstation Mode</div>
          </div>
        )}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex md:hidden">
          <div className="fixed inset-0 bg-black/50" onClick={() => setMobileOpen(false)} aria-hidden="true" />
          <aside className="relative z-50 flex w-64 flex-col bg-[#152330] text-slate-200">
            <div className="flex h-14 items-center justify-between border-b border-white/10 px-4">
              <span className="text-sm font-semibold text-white">VizExpert</span>
              <button
                type="button"
                onClick={() => setMobileOpen(false)}
                className="rounded p-1 text-slate-300 hover:bg-white/10"
                aria-label="Close navigation menu"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <nav aria-label="Mobile Primary" className="flex-1 space-y-1 p-2">
              {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={to === '/'}
                  onClick={() => setMobileOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-2.5 rounded px-3 py-2 text-sm font-medium ${
                      isActive ? 'bg-[#245B78] text-white' : 'text-slate-300 hover:bg-white/10'
                    }`
                  }
                >
                  <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{label}</span>
                </NavLink>
              ))}
            </nav>
          </aside>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex min-h-14 flex-wrap items-center justify-between gap-2 border-b border-[#DCE3E9] bg-white px-4 py-2">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="rounded border border-[#DCE3E9] p-1.5 text-[#172532] hover:bg-slate-50 md:hidden"
              aria-label="Open navigation menu"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div className="min-w-0">
              <nav aria-label="Breadcrumbs" className="viz-breadcrumb text-xs text-[#64748B]">
                <ol className="flex flex-wrap items-center">
                  {meta.crumbs.map((c, idx) => {
                    const isLast = idx === meta.crumbs.length - 1;
                    return (
                      <li key={c.label}>
                        {isLast ? (
                          <Link to={location.pathname} aria-current="page" className="font-medium text-[#172532]">
                            {c.label}
                          </Link>
                        ) : (
                          <Link to={c.to || '/'} className="hover:text-[#245B78] hover:underline">
                            {c.label}
                          </Link>
                        )}
                      </li>
                    );
                  })}
                </ol>
              </nav>
              <h1 className="truncate text-base font-semibold text-[#172532]">{meta.title}</h1>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <span
              className={`inline-flex items-center gap-1.5 rounded border px-2.5 py-1 text-xs font-medium ${
                isConnected
                  ? 'border-[#15803D]/30 bg-[#ECFDF3] text-[#146C34]'
                  : 'border-[#DC2626]/30 bg-[#FEF2F2] text-[#B91C1C]'
              }`}
            >
              <Activity className="h-3.5 w-3.5" aria-hidden="true" />
              {isConnected ? 'Backend Connected' : 'Backend Offline'}
            </span>
            {location.pathname !== '/new' && (
              <Link
                to="/new"
                className="inline-flex items-center gap-1.5 rounded bg-[#245B78] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#1C4860]"
              >
                <PlaySquare className="h-3.5 w-3.5" aria-hidden="true" />
                Run Inspection
              </Link>
            )}
          </div>
        </header>

        <main id="main-content" tabIndex={-1} className="flex-1 p-4 md:p-5">
          {healthQuery.data?.ephemeral_storage && (
            <div className="mb-4 rounded border border-[#245B78]/25 bg-[#245B78]/5 px-3 py-2 text-xs text-[#172532]">
              <strong>Public Demo Mode:</strong> History and uploaded files are isolated to your browser session on ephemeral storage and may reset when the server restarts.
            </div>
          )}
          {children}
        </main>
      </div>
    </div>
  );
}
