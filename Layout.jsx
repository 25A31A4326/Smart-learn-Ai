import React, { useEffect, useState } from 'react';
import {
  LayoutDashboard,
  BrainCircuit,
  Route,
  Zap,
  MessageSquare,
  User,
  Bell,
  Menu,
  X,
  Sparkles,
  CheckCheck,
  ChevronLeft,
  ChevronRight,
  AlertTriangle,
} from 'lucide-react';
import { api } from '../api';

export const PRIMARY_NAV_ITEMS = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'diagnose', label: 'Diagnose My Knowledge', icon: BrainCircuit },
  { id: 'learning-path', label: 'My Learning Path', icon: Route },
  { id: 'daily-challenge', label: 'Daily Smart Challenge', icon: Zap },
  { id: 'chatbot', label: 'AI Chatbot', icon: MessageSquare },
];

export const PROFILE_NAV_ITEM = {
  id: 'profile',
  label: 'My Profile',
  icon: User,
};

export default function Layout({
  activePage,
  onNavigate,
  user,
  notificationRefreshKey,
  fullHeight = false,
  children,
}) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);

  const loadNotifications = async () => {
    try {
      const res = await api.getNotifications();
      setNotifications(res.notifications || []);
      setUnreadCount(
        typeof res.unread_count === 'number'
          ? res.unread_count
          : (res.notifications || []).filter((n) => !n.is_read).length
      );
    } catch {
      // ignore silently
    }
  };

  useEffect(() => {
    if (user?.id) {
      loadNotifications();
    }
  }, [user?.id, notificationRefreshKey]);

  const handleMarkAllRead = async () => {
    try {
      await api.readAllNotifications();
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: 1 })));
      setUnreadCount(0);
    } catch {
      // ignore
    }
  };

  const initials = (user?.full_name || 'Rahul')
    .split(' ')
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  const handleNav = (id) => {
    onNavigate(id);
    setMobileOpen(false);
  };

  const activeLabel =
    activePage === PROFILE_NAV_ITEM.id
      ? PROFILE_NAV_ITEM.label
      : PRIMARY_NAV_ITEMS.find((i) => i.id === activePage)?.label || 'Dashboard';

  const ProfileIcon = PROFILE_NAV_ITEM.icon;
  const profileActive = activePage === PROFILE_NAV_ITEM.id;

  return (
    <div className="min-h-screen bg-navy-900 text-slate-100 flex">
      {/* Mobile Sidebar Backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/60 backdrop-blur-sm lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Fixed Left Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 flex flex-col bg-navy-850 border-r border-slate-800/80 transition-all duration-200
          ${collapsed ? 'w-[76px]' : 'w-64'}
          ${mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'}`}
      >
        {/* Brand */}
        <div className="flex items-center justify-between h-16 px-4 border-b border-slate-800/80 shrink-0">
          <button
            type="button"
            onClick={() => handleNav('dashboard')}
            className="flex items-center gap-2.5 text-left min-w-0"
          >
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-brand-purple/20 border border-brand-purple/35 text-brand-lavender">
              <Sparkles className="h-5 w-5" />
            </div>
            {!collapsed && (
              <div className="min-w-0">
                <p className="text-sm font-semibold text-white tracking-tight truncate">
                  SmartLearn <span className="text-brand-lavender">AI</span>
                </p>
                <p className="text-[10px] text-slate-400 truncate">Personalised Learning</p>
              </div>
            )}
          </button>

          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="lg:hidden rounded-lg p-1.5 text-slate-400 hover:bg-navy-700 hover:text-white"
            aria-label="Close sidebar"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Primary Navigation Options */}
        <nav className="flex-1 px-3 py-5 space-y-1.5 overflow-y-auto" aria-label="Main navigation">
          {PRIMARY_NAV_ITEMS.map(({ id, label, icon: Icon }) => {
            const active = activePage === id;
            return (
              <button
                key={id}
                type="button"
                onClick={() => handleNav(id)}
                title={collapsed ? label : undefined}
                aria-current={active ? 'page' : undefined}
                className={`w-full flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all duration-150
                  ${
                    active
                      ? 'bg-brand-purple/20 text-brand-lavender border border-brand-purple/35 shadow-sm'
                      : 'text-slate-400 hover:text-slate-100 hover:bg-navy-700/70 border border-transparent'
                  }
                  ${collapsed ? 'justify-center px-2' : ''}`}
              >
                <Icon
                  className={`h-[18px] w-[18px] shrink-0 ${
                    active ? 'text-brand-lavender' : 'text-slate-400'
                  }`}
                />
                {!collapsed && <span className="truncate">{label}</span>}
              </button>
            );
          })}
        </nav>

        {/* Pinned Bottom Section: My Profile + Collapse/Expand */}
        <div className="p-3 border-t border-slate-800/80 space-y-1.5 shrink-0">
          <button
            type="button"
            onClick={() => handleNav(PROFILE_NAV_ITEM.id)}
            title={collapsed ? PROFILE_NAV_ITEM.label : undefined}
            aria-current={profileActive ? 'page' : undefined}
            className={`w-full flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all duration-150
              ${
                profileActive
                  ? 'bg-brand-purple/20 text-brand-lavender border border-brand-purple/35 shadow-sm'
                  : 'text-slate-300 hover:text-white hover:bg-navy-700/70 border border-transparent'
              }
              ${collapsed ? 'justify-center px-2' : ''}`}
          >
            <ProfileIcon
              className={`h-[18px] w-[18px] shrink-0 ${
                profileActive ? 'text-brand-lavender' : 'text-slate-400'
              }`}
            />
            {!collapsed && <span className="truncate">{PROFILE_NAV_ITEM.label}</span>}
          </button>

          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            className="hidden lg:flex w-full items-center justify-center gap-2 rounded-xl py-2 text-xs text-slate-400 hover:text-slate-200 hover:bg-navy-700/70 transition-colors"
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsed ? (
              <ChevronRight className="h-4 w-4" />
            ) : (
              <>
                <ChevronLeft className="h-4 w-4" />
                <span>Collapse</span>
              </>
            )}
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <div
        className={`flex-1 flex flex-col min-w-0 transition-all duration-200 ${
          fullHeight ? 'h-screen overflow-hidden' : 'min-h-screen'
        } ${collapsed ? 'lg:pl-[76px]' : 'lg:pl-64'}`}
      >
        {/* Top Header */}
        <header className="sticky top-0 z-30 h-16 shrink-0 bg-navy-900/90 backdrop-blur-md border-b border-slate-800/80 px-4 sm:px-6 lg:px-8 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="lg:hidden rounded-xl p-2 text-slate-300 hover:bg-navy-700 border border-slate-800"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>

            <div className="flex items-center gap-2 lg:hidden">
              <Sparkles className="h-4 w-4 text-brand-lavender" />
              <span className="text-sm font-semibold text-white">SmartLearn AI</span>
            </div>

            <div className="hidden lg:flex items-center gap-2 text-xs font-medium text-slate-400">
              <span>{activeLabel}</span>
            </div>
          </div>

          {/* Right side: Notification Icon & Student Profile Shortcut */}
          <div className="flex items-center gap-2.5">
            {/* Notification Bell */}
            <div className="relative">
              <button
                type="button"
                onClick={() => {
                  const next = !notifOpen;
                  setNotifOpen(next);
                  if (next) loadNotifications();
                }}
                className="relative flex h-9 w-9 items-center justify-center rounded-xl bg-navy-750 border border-slate-800 text-slate-300 hover:text-white hover:border-brand-purple/40 transition-colors"
                aria-label="Notifications"
              >
                <Bell className="h-4 w-4" />
                {unreadCount > 0 && (
                  <span className="absolute top-1.5 right-1.5 h-2 w-2 rounded-full bg-brand-lavender" />
                )}
              </button>

              {notifOpen && (
                <>
                  <div className="fixed inset-0 z-40" onClick={() => setNotifOpen(false)} />
                  <div className="absolute right-0 mt-2 w-80 z-50 rounded-2xl bg-navy-750 border border-slate-700/80 shadow-soft p-3">
                    <div className="flex items-center justify-between px-2 pb-2 mb-2 border-b border-slate-800">
                      <span className="text-xs font-semibold text-white">Notifications</span>
                      {unreadCount > 0 && (
                        <button
                          type="button"
                          onClick={handleMarkAllRead}
                          className="inline-flex items-center gap-1 text-[11px] text-brand-lavender hover:text-white"
                        >
                          <CheckCheck className="h-3.5 w-3.5" />
                          Mark all read
                        </button>
                      )}
                    </div>
                    <div className="space-y-2 max-h-72 overflow-y-auto">
                      {notifications.length === 0 ? (
                        <p className="text-xs text-slate-400 px-2 py-4 text-center">
                          You&apos;re all caught up.
                        </p>
                      ) : (
                        notifications.map((n) => (
                          <div
                            key={n.id}
                            className={`rounded-xl border p-2.5 flex items-start gap-2.5 ${
                              n.is_read
                                ? 'bg-navy-850/60 border-slate-800/70'
                                : 'bg-navy-850 border-brand-purple/30'
                            }`}
                          >
                            {n.category === 'warning' ? (
                              <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
                            ) : (
                              <Sparkles className="h-4 w-4 text-brand-lavender shrink-0 mt-0.5" />
                            )}
                            <div className="min-w-0">
                              <p className="text-xs font-medium text-slate-100">{n.title}</p>
                              <p className="text-[11px] text-slate-400 mt-0.5 leading-relaxed">
                                {n.message}
                              </p>
                            </div>
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                </>
              )}
            </div>

            {/* Profile Shortcut */}
            <button
              type="button"
              onClick={() => handleNav('profile')}
              className="flex items-center gap-2.5 rounded-xl bg-navy-750 border border-slate-800 hover:border-brand-purple/40 pl-1.5 pr-3 py-1 transition-colors"
              title="Open My Profile"
            >
              {user?.avatar_data ? (
                <img
                  src={user.avatar_data}
                  alt={user.full_name}
                  className="h-7 w-7 rounded-lg object-cover"
                />
              ) : (
                <div className="h-7 w-7 rounded-lg bg-brand-purple/25 border border-brand-purple/35 text-brand-lavender flex items-center justify-center text-xs font-semibold">
                  {initials}
                </div>
              )}
              <span className="hidden sm:inline text-xs font-medium text-slate-200 max-w-[130px] truncate">
                {user?.full_name || 'Student'}
              </span>
            </button>
          </div>
        </header>

        {/* Page Body */}
        <main
          className={
            fullHeight
              ? 'flex-1 min-h-0 flex flex-col overflow-hidden'
              : 'flex-1 w-full px-4 sm:px-6 lg:px-8 py-7 md:py-8'
          }
        >
          {children}
        </main>
      </div>
    </div>
  );
}
