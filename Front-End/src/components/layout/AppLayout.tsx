import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import {
  Bell, BookOpenCheck, Bot, BotMessageSquare, Coins, ChevronDown, ChevronsLeft, ChevronsRight, CreditCard, GraduationCap, LayoutDashboard,
  Lightbulb, LogOut, Menu, Plug, Search, Settings, Shield, Sparkles, Users, Wallet as WalletIcon, Wand2, X, Zap,
} from "lucide-react";
import { type ReactNode, Suspense, useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { Avatar, LanguageSwitcher, Logo, PageLoader } from "@/components/ui";
import { api } from "@/lib/api";
import { useSubscription } from "@/lib/hooks";
import { useLang, useT } from "@/lib/i18n";
import { useSession } from "@/lib/store";
import { cn, timeAgo } from "@/lib/utils";
import { ErrorBoundary } from "@/components/ErrorBoundary";
import { CommandPalette } from "./CommandPalette";

const NAV: { section: string; items: { to: string; icon: any; label: string; highlight?: boolean }[] }[] = [
  { section: "nav.build", items: [
    { to: "/ai/agent", icon: BotMessageSquare, label: "nav.agent", highlight: true },
    { to: "/dashboard", icon: LayoutDashboard, label: "nav.dashboard" },
    { to: "/bots", icon: Bot, label: "nav.bots" },
  ] },
  { section: "nav.grow", items: [
    { to: "/ai/assistant", icon: Sparkles, label: "nav.assistant" },
    { to: "/ai/ideas", icon: Lightbulb, label: "nav.ideas" },
    { to: "/ai/tools", icon: Wand2, label: "nav.tools" },
    { to: "/academy", icon: GraduationCap, label: "nav.academy" },
    { to: "/guides", icon: BookOpenCheck, label: "nav.guides" },
  ] },
  { section: "nav.account", items: [
    { to: "/integrations", icon: Plug, label: "nav.integrations" },
    { to: "/team", icon: Users, label: "nav.team" },
    { to: "/wallet", icon: WalletIcon, label: "nav.wallet" },
    { to: "/billing", icon: CreditCard, label: "nav.billing" },
    { to: "/settings", icon: Settings, label: "nav.settings" },
  ] },
];

function Sidebar({ onNavigate, collapsed = false, onToggle }: { onNavigate?: () => void; collapsed?: boolean; onToggle?: () => void }) {
  const t = useT();
  const user = useSession((s) => s.user);
  const { data: sub } = useSubscription();
  const trialDays = sub?.status === "trialing" && sub?.trial_ends_at
    ? Math.max(0, Math.ceil((new Date(sub.trial_ends_at).getTime() - Date.now()) / 86400000)) : null;
  return (
    <div className="flex h-full flex-col">
      <div className={cn("flex items-center pb-6 pt-2", collapsed ? "justify-center" : "justify-between px-3")}>
        <Link to="/dashboard" onClick={onNavigate}><Logo compact={collapsed} /></Link>
        {onToggle && !collapsed && (
          <button className="grid h-8 w-8 place-items-center rounded-xl text-slate-400 transition hover:bg-white/10 hover:text-white" onClick={onToggle} title={t("nav.collapse")}>
            <ChevronsLeft className="h-4 w-4" />
          </button>
        )}
      </div>
      <nav className="flex-1 space-y-6 overflow-y-auto overflow-x-hidden pr-1">
        {NAV.map((group) => (
          <div key={group.section}>
            {collapsed ? <div className="mx-auto mb-2 h-px w-8 bg-white/10" />
              : <div className="mb-2 px-3 text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-500">{t(group.section)}</div>}
            <div className="space-y-1">
              {group.items.map(({ to, icon: Icon, label, highlight }) => (
                <NavLink key={to} to={to} onClick={onNavigate} title={collapsed ? t(label) : undefined}
                  className={({ isActive }) => cn("nav-link", collapsed && "justify-center px-0", isActive && "active",
                    highlight && !isActive && "border border-brand-400/30 bg-gradient-to-r from-brand-500/15 to-aqua-500/10 text-white")}>
                  <Icon className={cn("h-[18px] w-[18px] shrink-0", highlight && "text-brand-200")} />
                  {!collapsed && <span className="flex-1 truncate">{t(label)}</span>}
                  {!collapsed && highlight && <span className="rounded-full bg-gradient-to-r from-brand-500 to-aqua-500 px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wider text-white">{t("nav.new")}</span>}
                </NavLink>
              ))}
              {group.section === "nav.account" && user?.is_staff && (
                <NavLink to="/staff" onClick={onNavigate} title={collapsed ? t("nav.staff") : undefined}
                  className={({ isActive }) => cn("nav-link", collapsed && "justify-center px-0", isActive && "active")}>
                  <Shield className="h-[18px] w-[18px] shrink-0 text-amber-300" />
                  {!collapsed && <span className="flex-1 truncate">{t("nav.staff")}</span>}
                </NavLink>
              )}
            </div>
          </div>
        ))}
      </nav>
      {collapsed ? (
        <div className="mt-4 flex flex-col items-center gap-2">
          {sub && <Link to="/billing" title={sub.plan?.name} className="grid h-10 w-10 place-items-center rounded-2xl bg-amber-300/10 text-amber-300"><Zap className="h-4 w-4" /></Link>}
          {onToggle && (
            <button className="grid h-10 w-10 place-items-center rounded-2xl text-slate-400 transition hover:bg-white/10 hover:text-white" onClick={onToggle} title={t("nav.expand")}>
              <ChevronsRight className="h-4 w-4" />
            </button>
          )}
        </div>
      ) : sub && (
        <Link to="/billing" onClick={onNavigate}
          className="glass glass-hover mt-4 block overflow-hidden p-4">
          <div className="absolute -right-6 -top-6 h-20 w-20 rounded-full bg-brand-500/30 blur-2xl" />
          <div className="flex items-center gap-2 text-sm font-semibold text-white">
            <Zap className="h-4 w-4 text-amber-300" /> {sub.plan?.name}
          </div>
          <div className="mt-1 text-xs text-slate-400">
            {trialDays !== null ? t("nav.trialDays", { n: trialDays }) : t("nav.upgrade")}
          </div>
          <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-white/10">
            <div className="h-full rounded-full bg-gradient-to-r from-brand-400 to-aqua-400"
              style={{ width: `${Math.min(100, (sub.usage.messages.used / Math.max(1, sub.usage.messages.limit)) * 100)}%` }} />
          </div>
        </Link>
      )}
    </div>
  );
}

function Notifications() {
  const t = useT();
  const lang = useLang();
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const { data: count } = useQuery({ queryKey: ["unread"], queryFn: () => api.get("/notifications/unread-count/"), refetchInterval: 60_000 });
  const { data: list } = useQuery({ queryKey: ["notifications"], queryFn: () => api.get("/notifications/"), enabled: open });
  const readAll = async () => {
    await api.post("/notifications/read-all/");
    qc.invalidateQueries({ queryKey: ["unread"] });
    qc.invalidateQueries({ queryKey: ["notifications"] });
  };
  return (
    <div className="relative">
      <button className="btn-glass btn-icon relative" onClick={() => setOpen((v) => !v)} aria-label={t("nav.notifications")}>
        <Bell className="h-4 w-4" />
        {!!count?.unread && (
          <span className="absolute -right-1 -top-1 grid h-5 min-w-5 place-items-center rounded-full bg-gradient-to-r from-fuchsia-500 to-rose-500 px-1 text-[10px] font-bold text-white">
            {count.unread > 9 ? "9+" : count.unread}
          </span>
        )}
      </button>
      <AnimatePresence>
        {open && (
          <>
            <div className="fixed inset-0 z-30" onClick={() => setOpen(false)} />
            <motion.div initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }}
              className="glass-strong absolute right-0 z-40 mt-2 w-[340px] max-w-[90vw] p-2">
              <div className="flex items-center justify-between px-3 py-2">
                <span className="font-semibold text-white">{t("nav.notifications")}</span>
                <button className="text-xs text-brand-300 hover:text-brand-200" onClick={readAll}>{t("nav.markAllRead")}</button>
              </div>
              <div className="max-h-96 overflow-y-auto">
                {(list?.results ?? []).length === 0 && <p className="px-3 py-8 text-center text-sm text-slate-500">{t("nav.noNotifications")}</p>}
                {(list?.results ?? []).map((n: any) => (
                  <div key={n.id} className={cn("rounded-2xl px-3 py-2.5", !n.is_read && "bg-white/[0.05]")}>
                    <div className="flex items-start gap-2">
                      {!n.is_read && <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-aqua-400" />}
                      <div className="min-w-0">
                        <div className="text-sm font-medium text-white">{n.title}</div>
                        {n.body && <div className="truncate text-xs text-slate-400">{n.body}</div>}
                        <div className="mt-0.5 text-[11px] text-slate-500">{timeAgo(n.created_at, lang)}</div>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </motion.div>
          </>
        )}
      </AnimatePresence>
    </div>
  );
}

function UserMenu() {
  const t = useT();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const { user, refresh, logout } = useSession();
  const [open, setOpen] = useState(false);
  const doLogout = async () => {
    try {
      if (refresh) await api.post("/auth/logout/", { refresh });
    } catch { /* already expired */ }
    logout();
    qc.clear();
    navigate("/");
  };
  return (
    <div className="relative">
      <button className="flex items-center gap-2 rounded-2xl p-1 pr-2 transition hover:bg-white/[0.06]" onClick={() => setOpen((v) => !v)}>
        <Avatar name={user?.full_name || user?.email} src={user?.avatar_url} size={34} />
        <ChevronDown className="hidden h-4 w-4 text-slate-400 sm:block" />
      </button>
      <AnimatePresence>
        {open && (
          <>
            <div className="fixed inset-0 z-30" onClick={() => setOpen(false)} />
            <motion.div initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }}
              className="glass-strong absolute right-0 z-40 mt-2 w-64 p-2">
              <div className="px-3 py-2.5">
                <div className="truncate font-semibold text-white">{user?.full_name || user?.email}</div>
                <div className="truncate text-xs text-slate-400">{user?.email}</div>
              </div>
              <div className="my-1 h-px bg-white/10" />
              <Link to="/settings" onClick={() => setOpen(false)} className="nav-link"><Settings className="h-4 w-4" />{t("nav.settings")}</Link>
              <Link to="/billing" onClick={() => setOpen(false)} className="nav-link"><CreditCard className="h-4 w-4" />{t("nav.billing")}</Link>
              <button onClick={doLogout} className="nav-link w-full text-rose-300 hover:text-rose-200"><LogOut className="h-4 w-4" />{t("nav.logout")}</button>
            </motion.div>
          </>
        )}
      </AnimatePresence>
    </div>
  );
}

function WorkspaceSwitcher() {
  const qc = useQueryClient();
  const { workspaceId, setWorkspace } = useSession();
  const { data } = useQuery({ queryKey: ["workspaces"], queryFn: () => api.get("/workspaces/") });
  const list: any[] = Array.isArray(data) ? data : [];
  useEffect(() => {
    if (list.length && !list.some((w) => w.id === workspaceId)) setWorkspace(list[0].id);
  }, [list, workspaceId, setWorkspace]);
  if (list.length < 2) return <span className="hidden truncate text-sm font-medium text-slate-300 md:block">{list[0]?.name}</span>;
  return (
    <select className="input input-sm hidden w-56 md:block" value={workspaceId ?? ""}
      onChange={(e) => { setWorkspace(e.target.value); qc.invalidateQueries(); }}>
      {list.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
    </select>
  );
}

/** Money and coins at a glance — one click to the wallet. */
function BalanceChip() {
  const { data } = useQuery({ queryKey: ["wallet"], queryFn: () => api.get("/wallet/"), refetchInterval: 60_000 });
  if (!data) return null;
  return (
    <Link to="/wallet" className="hidden items-center gap-2 rounded-2xl border border-white/10 bg-white/[0.04] px-3 py-1.5 text-xs font-semibold text-white transition hover:border-emerald-400/40 lg:flex">
      <span className="text-emerald-300">{data.balance} {data.currency}</span>
      <span className="h-3 w-px bg-white/15" />
      <span className="flex items-center gap-1 text-amber-300"><Coins className="h-3.5 w-3.5" />{data.coins}</span>
    </Link>
  );
}

function readCollapsed() {
  try {
    return localStorage.getItem("bg-sidebar-collapsed") === "1";
  } catch {
    return false;
  }
}

export default function AppLayout({ children }: { children?: ReactNode }) {
  const t = useT();
  const [mobile, setMobile] = useState(false);
  const [palette, setPalette] = useState(false);
  const [collapsed, setCollapsed] = useState(readCollapsed);
  const location = useLocation();
  const { setUser, lang } = useSession();
  const { data: me } = useQuery({ queryKey: ["me"], queryFn: () => api.get("/auth/me/") });
  useEffect(() => { if (me) setUser(me); }, [me, setUser]);
  const saveLang = (l: string) => { api.patch("/auth/me/", { language: l }).catch(() => undefined); };
  const toggleCollapsed = () => setCollapsed((v) => {
    try { localStorage.setItem("bg-sidebar-collapsed", v ? "0" : "1"); } catch { /* storage unavailable */ }
    return !v;
  });

  useEffect(() => {
    const onKey = (e: globalThis.KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPalette((v) => !v);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const links = NAV.flatMap((g) => g.items).map((i) => ({ to: i.to, icon: i.icon, label: t(i.label) }));
  const wide = /\/bots\/[^/]+\/builder/.test(location.pathname);

  return (
    <div className={cn("min-h-screen transition-[padding] duration-300", collapsed ? "lg:pl-[100px]" : "lg:pl-[284px]")}>
      <aside className={cn("fixed inset-y-3 left-3 z-30 hidden transition-[width] duration-300 lg:block", collapsed ? "w-[84px]" : "w-[268px]")}>
        <div className={cn("glass h-full", collapsed ? "p-3" : "p-4")}><Sidebar collapsed={collapsed} onToggle={toggleCollapsed} /></div>
      </aside>
      <AnimatePresence>
        {mobile && (
          <motion.div className="fixed inset-0 z-40 lg:hidden" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
            <div className="absolute inset-0 bg-ink-950/70 backdrop-blur-sm" onClick={() => setMobile(false)} />
            <motion.aside initial={{ x: -300 }} animate={{ x: 0 }} exit={{ x: -300 }} transition={{ type: "spring", damping: 28, stiffness: 300 }}
              className="glass-strong absolute inset-y-3 left-3 w-[268px] p-4">
              <button className="btn-icon btn-ghost absolute right-3 top-3" onClick={() => setMobile(false)}><X className="h-4 w-4" /></button>
              <Sidebar onNavigate={() => setMobile(false)} />
            </motion.aside>
          </motion.div>
        )}
      </AnimatePresence>

      <header className="sticky top-0 z-20 px-3 pt-3 lg:px-6">
        <div className="glass flex h-16 items-center gap-3 rounded-2xl px-3 sm:px-4">
          <button className="btn-icon btn-ghost lg:hidden" onClick={() => setMobile(true)}><Menu className="h-5 w-5" /></button>
          <div className="lg:hidden"><Logo compact /></div>
          <WorkspaceSwitcher />
          <button onClick={() => setPalette(true)}
            className="ml-2 hidden h-10 min-w-[240px] items-center gap-2.5 rounded-2xl border border-white/10 bg-white/[0.04] px-3 text-sm text-slate-400 transition hover:border-white/20 hover:text-slate-200 md:flex">
            <Search className="h-4 w-4" />{t("palette.search")}
            <kbd className="ml-auto rounded-md border border-white/15 px-1.5 py-0.5 font-sans text-[10px]">Ctrl K</kbd>
          </button>
          <div className="ml-auto flex items-center gap-2">
            <button className="btn-glass btn-icon md:hidden" onClick={() => setPalette(true)} aria-label={t("palette.search")}><Search className="h-4 w-4" /></button>
            <BalanceChip />
            <Link to="/ai/agent" className="btn-primary btn-sm hidden sm:inline-flex"><Sparkles className="h-4 w-4" />{t("nav.agent")}</Link>
            <LanguageSwitcher compact onChange={saveLang} />
            <Notifications />
            <UserMenu />
          </div>
        </div>
      </header>

      <main className="px-3 pb-16 pt-6 lg:px-6">
        {/* CSS keyframes (not JS) so a suspending lazy page can never freeze the fade-in half way */}
        <div key={location.pathname.split("/").slice(0, 3).join("/") + lang} className={cn("mx-auto animate-page-in", wide ? "max-w-none" : "max-w-[1400px]")}>
          <ErrorBoundary resetKey={location.pathname}><Suspense fallback={<PageLoader />}>{children ?? <Outlet />}</Suspense></ErrorBoundary>
        </div>
      </main>
      <CommandPalette open={palette} onClose={() => setPalette(false)} links={links} />
    </div>
  );
}
