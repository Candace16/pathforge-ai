import { useAuth } from '../../contexts/AuthContext';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import { useLearner } from '../../contexts/LearnerContext';
import {
  LayoutDashboard,
  Brain,
  Star,
  Route,
  GitBranch,
  ClipboardCheck,
  MessageCircle,
  Compass,
  ChevronRight,
  User,
  Menu, X, LogOut,
} from 'lucide-react';
import { useState, useRef, useEffect } from 'react';

const navItems = [
  { to: '/dashboard', icon: LayoutDashboard, label: 'Dashboard' },
  { to: '/skills', icon: Brain, label: 'Skills' },
  { to: '/recommendations', icon: Star, label: 'Recommendations' },
  { to: '/path', icon: Route, label: 'Learning Path' },
  { to: '/insights', icon: Compass, label: 'Domain Insights' },
  { to: '/what-if', icon: GitBranch, label: 'What-If' },
  { to: '/assessments', icon: ClipboardCheck, label: 'Assessments' },
  { to: '/guide', icon: MessageCircle, label: 'AI Guide' },
];

export default function AppShell() {
  const { learner } = useLearner();
  const { signOut } = useAuth();
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const navigate = useNavigate();
  const drawer = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const desktop = window.matchMedia('(min-width: 1024px)');
    const close = () => drawer.current?.close();
    desktop.addEventListener('change', close);
    return () => desktop.removeEventListener('change', close);
  }, []);

  return (
    <div className="flex h-dvh overflow-hidden" style={{ background: 'var(--background)' }}>
      {/* Sidebar — a raised neumorphic panel */}
      <aside
        className="hidden lg:flex flex-col transition-all duration-300 ease-in-out flex-shrink-0 m-4 mr-0 rounded-[20px]"
        style={{
          width: sidebarCollapsed ? '76px' : '252px',
          background: 'var(--surface)',
          boxShadow: 'var(--shadow-out)',
        }}
      >
        {/* Logo */}
        <div className="flex items-center gap-3 px-5 py-6">
          <div
            className="neu-raised-sm w-9 h-9 rounded-[12px] flex items-center justify-center flex-shrink-0"
          >
            <Route size={16} style={{ color: 'var(--accent)' }} />
          </div>
          {!sidebarCollapsed && (
            <span className="text-lg tracking-tight font-semibold" style={{ fontFamily: 'var(--font-display)' }}>
              PathForge
            </span>
          )}
        </div>

        {/* Nav — active item presses INTO the surface */}
        <nav className="flex-1 py-2 px-3 space-y-2 overflow-y-auto">
          {navItems.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `flex items-center gap-3 px-4 py-3 rounded-[14px] transition-all duration-300 ease-in-out text-sm font-medium
                ${isActive ? '' : 'hover:translate-x-0.5'}`
              }
              style={({ isActive }) =>
                isActive
                  ? {
                      boxShadow: 'var(--shadow-in-sm)',
                      color: 'var(--accent-strong)',
                      background: 'var(--surface)',
                    }
                  : { color: 'var(--muted-foreground)' }
              }
              title={sidebarCollapsed ? label : undefined}
            >
              <Icon size={18} className="flex-shrink-0" />
              {!sidebarCollapsed && <span>{label}</span>}
            </NavLink>
          ))}
        </nav>

        {/* Collapse toggle */}
        <button
          onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
          className="neu-circle w-9 h-9 mx-auto mb-5 flex items-center justify-center cursor-pointer"
          aria-label={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          <ChevronRight
            size={16}
            className="text-muted transition-transform duration-300"
            style={{ transform: sidebarCollapsed ? 'rotate(0deg)' : 'rotate(180deg)' }}
          />
        </button>
      </aside>

      {/* Main Content */}
      <main className="flex-1 min-w-0 flex flex-col overflow-hidden">
        {/* Top Bar */}
        <header className="flex items-center justify-between gap-3 px-4 sm:px-6 xl:px-8 py-3 lg:py-5 flex-shrink-0">
          <button className="neu-btn lg:hidden shrink-0 size-11 grid place-items-center rounded-xl"
            aria-label="Open navigation" aria-haspopup="dialog" onClick={() => { setProfileOpen(false); drawer.current?.showModal(); }}>
            <Menu size={21} />
          </button>
          <dialog ref={drawer} aria-label="Navigation" className="mobile-nav"
            onClick={e => { if (e.clientX > e.currentTarget.getBoundingClientRect().right) drawer.current?.close(); }}>
            <div className="flex items-center justify-between mb-4">
              <span className="flex items-center gap-3 font-semibold text-xl"><Route size={20}/> PathForge</span>
              <button className="size-11 grid place-items-center" aria-label="Close navigation" onClick={() => drawer.current?.close()}><X/></button>
            </div>
            <nav className="grid gap-1">
              {navItems.map(({to, icon: Icon, label}) => (
                <NavLink key={to} to={to} onClick={() => drawer.current?.close()}
                  className={({isActive}) => 'flex items-center gap-3 rounded-xl p-3 ' + (isActive ? 'neu-inset font-semibold' : '')}>
                  <Icon size={19}/>{label}
                </NavLink>
              ))}
            </nav>
          </dialog>
          <div className="flex flex-1 items-center gap-3 min-w-0">
            {learner?.active_goal && (
              <span className="text-sm text-muted truncate">
                Goal: <span style={{ color: 'var(--foreground)', fontWeight: 500 }}>{learner.active_goal.title}</span>
                {learner.active_goal.target_role && (
                  <span className="text-muted ml-1">→ {learner.active_goal.target_role}</span>
                )}
              </span>
            )}
          </div>

          {/* Profile */}
          <div className="relative flex-shrink-0">
            <button
              aria-label="Account menu" aria-expanded={profileOpen} onClick={() => setProfileOpen(!profileOpen)}
              className="neu-btn flex items-center gap-2.5 px-4 py-2 rounded-full cursor-pointer"
            >
              <div
                className="w-7 h-7 rounded-full flex items-center justify-center text-xs font-semibold"
                style={{ background: 'var(--accent-soft)', color: 'var(--accent-strong)' }}
              >
                {learner?.profile.display_name?.[0]?.toUpperCase() || 'U'}
              </div>
              {learner?.profile.display_name && (
                <span className="text-sm font-medium hidden sm:inline max-w-40 truncate">{learner.profile.display_name}</span>
              )}
            </button>

            {profileOpen && (
              <div
                className="absolute right-0 top-full mt-3 w-56 rounded-[20px] p-3 z-50 animate-fade-rise"
                style={{ background: 'var(--surface)', boxShadow: 'var(--shadow-out-lg)' }}
              >
                <div className="px-3 py-2 mb-2" style={{ borderBottom: '1px solid var(--border-light)' }}>
                  <p className="text-sm font-semibold">{learner?.profile.display_name}</p>
                  <p className="text-xs text-muted">{learner?.profile.experience_level}</p>
                </div>
                <button
                  className="w-full flex items-center gap-2 px-3 py-2.5 text-sm rounded-[12px] transition-all duration-300 ease-in-out hover:bg-black/[0.03] text-left cursor-pointer"
                  onClick={() => { setProfileOpen(false); navigate('/dashboard'); }}
                >
                  <User size={14} /> Profile
                </button>
                <button
                  className="w-full flex items-center gap-2 px-3 py-2.5 text-sm rounded-[12px] transition-all duration-300 ease-in-out hover:bg-black/[0.03] text-left cursor-pointer text-danger"
                  onClick={async () => { await signOut(); window.location.replace('/onboarding'); }}
                >
                  <LogOut size={14} /> Log out
                </button>
              </div>
            )}
          </div>
        </header>

        {/* Page Content */}
        <div className="page-body flex-1 min-h-0 overflow-y-auto px-4 sm:px-6 xl:px-8 pb-5 lg:pb-8 pt-2">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
