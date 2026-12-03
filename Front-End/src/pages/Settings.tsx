import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, LogOut, Settings as SettingsIcon, ShieldCheck, Trash2, User as UserIcon, XCircle } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Avatar, Badge, Card, confirmAction, Field, PageHeader, Segmented, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { fieldErrors, notifyError } from "@/lib/hooks";
import { useLang, useT } from "@/lib/i18n";
import { type Lang, useSession } from "@/lib/store";
import { formatDate } from "@/lib/utils";
import { PasswordInput } from "./auth/AuthShell";

const TIMEZONES = ["Asia/Dushanbe", "Europe/Moscow", "Asia/Tashkent", "Asia/Almaty", "Europe/Kyiv", "Europe/Minsk", "Asia/Bishkek",
  "Europe/London", "Europe/Berlin", "America/New_York", "Asia/Dubai", "UTC"];

function Profile() {
  const t = useT();
  const { setUser, setLang } = useSession();
  const { data: me, refetch } = useQuery({ queryKey: ["me"], queryFn: () => api.get("/auth/me/") });
  const [form, setForm] = useState({ first_name: "", last_name: "", language: "ru", timezone: "UTC" });
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (me) setForm({ first_name: me.first_name ?? "", last_name: me.last_name ?? "", language: me.language ?? "ru", timezone: me.timezone || "UTC" }); }, [me]);

  const save = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const user = await api.patch("/auth/me/", form);
      setUser(user);
      setLang(form.language as Lang);
      toast.success(t("settings.profileSaved"));
      refetch();
    } catch (error) {
      notifyError(error);
    } finally {
      setBusy(false);
    }
  };

  const zones = TIMEZONES.includes(form.timezone) ? TIMEZONES : [form.timezone, ...TIMEZONES];
  return (
    <Card>
      <div className="mb-6 flex items-center gap-4">
        <Avatar name={me?.full_name || me?.email} src={me?.avatar_url || undefined} size={64} />
        <div className="min-w-0">
          <div className="truncate text-lg font-semibold text-white">{me?.full_name || me?.email}</div>
          <div className="flex flex-wrap items-center gap-2 text-sm text-slate-400">
            {me?.email}
            {me?.email_verified && <Badge tone="green">✓ e-mail</Badge>}
            {me?.google_connected && <Badge tone="aqua">Google</Badge>}
          </div>
        </div>
      </div>
      <form onSubmit={save} className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("settings.firstName")}><input className="input" value={form.first_name} onChange={(e) => setForm({ ...form, first_name: e.target.value })} /></Field>
          <Field label={t("settings.lastName")}><input className="input" value={form.last_name} onChange={(e) => setForm({ ...form, last_name: e.target.value })} /></Field>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("settings.language")}>
            <Segmented value={form.language} onChange={(v) => setForm({ ...form, language: v })} options={[{ value: "ru", label: "🇷🇺 Русский" }, { value: "en", label: "🇬🇧 English" }]} />
          </Field>
          <Field label={t("settings.timezone")}>
            <select className="input" value={form.timezone} onChange={(e) => setForm({ ...form, timezone: e.target.value })}>
              {zones.map((z) => <option key={z} value={z}>{z}</option>)}
            </select>
          </Field>
        </div>
        <div className="flex justify-end"><button className="btn-primary" disabled={busy}>{busy && <Spinner />}{t("common.save")}</button></div>
      </form>
    </Card>
  );
}

function Security() {
  const t = useT();
  const lang = useLang();
  const navigate = useNavigate();
  const { setTokens, logout } = useSession();
  const { data: me, refetch } = useQuery({ queryKey: ["me"], queryFn: () => api.get("/auth/me/") });
  const { data: events } = useQuery({ queryKey: ["security-events"], queryFn: () => api.get("/auth/me/security-events/", { page_size: 10 }) });
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [errors, setErrors] = useState<Record<string, string[]>>({});
  const [busy, setBusy] = useState(false);
  const hasPassword = me?.has_password !== false;

  const change = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErrors({});
    try {
      const res = await api.post("/auth/password/change/", { current_password: hasPassword ? current : "", new_password: next });
      if (res.tokens) setTokens(res.tokens.access, res.tokens.refresh);
      toast.success(t("settings.passwordChanged"));
      setCurrent(""); setNext("");
      refetch();
    } catch (error) {
      setErrors(fieldErrors(error));
      notifyError(error);
    } finally {
      setBusy(false);
    }
  };

  const logoutAll = async () => {
    if (!(await confirmAction(`${t("settings.logoutAll")}?`))) return;
    try {
      await api.post("/auth/logout-all/", {});
      logout();
      navigate("/auth/login");
    } catch (error) {
      notifyError(error);
    }
  };

  const list: any[] = Array.isArray(events) ? events : events?.results ?? [];
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Card>
        <h3 className="mb-1 font-sans text-base font-semibold text-white">{hasPassword ? t("settings.changePassword") : t("settings.setPassword")}</h3>
        {!hasPassword && <p className="mb-4 text-sm text-slate-400">{t("settings.noPassword")}</p>}
        <form onSubmit={change} className="mt-4 space-y-4">
          {hasPassword && <Field label={t("settings.currentPassword")} error={errors.current_password}><PasswordInput value={current} onChange={setCurrent} autoComplete="current-password" /></Field>}
          <Field label={t("settings.newPassword")} error={errors.new_password}><PasswordInput value={next} onChange={setNext} showStrength autoComplete="new-password" /></Field>
          <button className="btn-primary w-full" disabled={busy || next.length < 8}>{busy && <Spinner />}{t("common.save")}</button>
        </form>
        <div className="mt-6 border-t border-white/[0.08] pt-5">
          <button className="btn-glass w-full" onClick={logoutAll}><LogOut className="h-4 w-4" />{t("settings.logoutAll")}</button>
        </div>
      </Card>
      <Card>
        <h3 className="mb-4 font-sans text-base font-semibold text-white">{t("settings.events")}</h3>
        <div className="space-y-2">
          {list.map((ev) => (
            <div key={ev.id} className="flex items-start gap-3 rounded-2xl bg-white/[0.03] px-3 py-2.5">
              {ev.success ? <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" /> : <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />}
              <div className="min-w-0 flex-1">
                <div className="text-sm text-slate-200">{ev.event.replace(/_/g, " ")}</div>
                <div className="truncate text-xs text-slate-500">{formatDate(ev.created_at, lang)} · {ev.ip || "—"}</div>
              </div>
            </div>
          ))}
          {!list.length && <p className="text-sm text-slate-500">{t("common.empty")}</p>}
        </div>
      </Card>
    </div>
  );
}

function Danger() {
  const t = useT();
  const navigate = useNavigate();
  const { logout } = useSession();
  const { data: me } = useQuery({ queryKey: ["me"], queryFn: () => api.get("/auth/me/") });
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const remove = async () => {
    if (!(await confirmAction(t("settings.deleteText")))) return;
    setBusy(true);
    try {
      await api.del("/auth/me/", { password, confirm: true });
      logout();
      navigate("/");
    } catch (error) {
      notifyError(error);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="rounded-3xl border border-rose-500/25 bg-rose-500/[0.05] p-6">
      <h3 className="font-sans text-base font-semibold text-rose-200">{t("settings.danger")}</h3>
      <p className="mt-1 text-sm text-slate-400">{t("settings.deleteText")}</p>
      <div className="mt-4 flex flex-col gap-3 sm:flex-row">
        {me?.has_password && <PasswordInput value={password} onChange={setPassword} placeholder={t("settings.currentPassword")} autoComplete="current-password" />}
        <button className="btn-danger shrink-0" disabled={busy || (me?.has_password && !password)} onClick={remove}>{busy ? <Spinner /> : <Trash2 className="h-4 w-4" />}{t("settings.deleteAccount")}</button>
      </div>
    </div>
  );
}

export default function Settings() {
  const t = useT();
  const [tab, setTab] = useState<"profile" | "security">("profile");
  return (
    <div className="max-w-5xl">
      <PageHeader icon={<SettingsIcon className="h-6 w-6" />} title={t("settings.title")}
        actions={<Segmented value={tab} onChange={setTab} options={[
          { value: "profile", label: <span className="flex items-center gap-1.5"><UserIcon className="h-3.5 w-3.5" />{t("settings.profile")}</span> },
          { value: "security", label: <span className="flex items-center gap-1.5"><ShieldCheck className="h-3.5 w-3.5" />{t("settings.security")}</span> },
        ]} />} />
      {tab === "profile" ? <div className="space-y-6"><Profile /><Danger /></div> : <Security />}
    </div>
  );
}
