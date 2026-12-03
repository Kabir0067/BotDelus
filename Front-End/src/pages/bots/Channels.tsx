import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Camera, Check, Copy, CreditCard, ExternalLink, Globe, MessageCircle, RefreshCw, Send, Terminal, Unplug, Users,
} from "lucide-react";
import { type FormEvent, type ReactNode, useEffect, useState } from "react";
import { toast } from "sonner";
import { Guide } from "@/components/Guide";
import { TelegramProfile } from "@/components/TelegramProfile";
import { Badge, Card, confirmAction, Field, Segmented, Spinner, Switch } from "@/components/ui";
import { api } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useT } from "@/lib/i18n";
import { cn, copyText } from "@/lib/utils";
import { useBotContext } from "./BotLayout";

function ChannelCard({ icon, title, text, gradient, status, children }: {
  icon: ReactNode; title: string; text: string; gradient: string; status?: ReactNode; children: ReactNode;
}) {
  return (
    <Card className="flex flex-col">
      <div className="mb-5 flex items-start gap-4">
        <span className={cn("grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-gradient-to-br text-white shadow-glow", gradient)}>{icon}</span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="font-sans text-lg font-semibold text-white">{title}</h3>
            {status}
          </div>
          <p className="mt-1 text-sm text-slate-400">{text}</p>
        </div>
      </div>
      <div className="flex-1">{children}</div>
    </Card>
  );
}

function CopyRow({ label, value }: { label: string; value: string }) {
  const t = useT();
  const [done, setDone] = useState(false);
  return (
    <Field label={label}>
      <div className="flex gap-2">
        <input className="input input-sm font-mono text-xs" readOnly value={value} onFocus={(e) => e.target.select()} />
        <button type="button" className="btn-glass btn-sm shrink-0" onClick={async () => {
          await copyText(value);
          setDone(true);
          toast.success(t("common.copied"));
          setTimeout(() => setDone(false), 1500);
        }}>{done ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}</button>
      </div>
    </Field>
  );
}

function TelegramCard() {
  const t = useT();
  const { bot, refetch } = useBotContext();
  const [token, setToken] = useState("");
  const [busy, setBusy] = useState(false);
  const tg = bot.telegram ?? {};

  const run = async (fn: () => Promise<any>, success?: string) => {
    setBusy(true);
    try {
      await fn();
      if (success) toast.success(success);
      refetch();
    } catch (e) {
      notifyError(e);
    } finally {
      setBusy(false);
    }
  };

  const connect = (e: FormEvent) => {
    e.preventDefault();
    run(async () => { await api.post(`/bots/${bot.id}/telegram/`, { token: token.trim() }); setToken(""); }, t("common.connected"));
  };

  return (
    <ChannelCard icon={<Send className="h-6 w-6" />} title={t("channels.telegram")} text={t("channels.telegramDesc")}
      gradient="from-sky-400 to-blue-600"
      status={tg.connected ? <Badge tone="green">{t("common.connected")}</Badge> : <Badge>{t("common.notConnected")}</Badge>}>
      {tg.connected ? (
        <div className="space-y-4">
          <div className="rounded-2xl border border-white/10 bg-white/[0.04] p-4">
            <div className="font-medium text-white">{t("channels.connectedAs", { name: tg.username })}</div>
            <div className={cn("mt-1 flex items-center gap-2 text-sm", tg.webhook_active ? "text-emerald-300" : "text-amber-200")}>
              <span className={cn("h-2 w-2 rounded-full", tg.webhook_active ? "bg-emerald-400" : "bg-amber-400")} />
              {tg.webhook_active ? t("channels.webhookOk") : t("channels.webhookOff")}
            </div>
            {tg.last_error && <div className="mt-2 text-xs text-rose-300">{tg.last_error}</div>}
          </div>
          <div className="flex flex-wrap gap-2">
            {tg.link && <a className="btn-primary btn-sm" href={tg.link} target="_blank" rel="noreferrer"><ExternalLink className="h-3.5 w-3.5" />{t("bot.openInTelegram")}</a>}
            <button className="btn-glass btn-sm" disabled={busy} onClick={() => run(() => api.post(`/bots/${bot.id}/telegram/refresh-webhook/`, {}), t("common.done"))}>
              <RefreshCw className="h-3.5 w-3.5" />{t("channels.refreshWebhook")}
            </button>
            <button className="btn-danger btn-sm" disabled={busy} onClick={async () => {
              if (await confirmAction(`${t("common.disconnect")} Telegram?`)) run(() => api.del(`/bots/${bot.id}/telegram/`));
            }}><Unplug className="h-3.5 w-3.5" />{t("common.disconnect")}</button>
          </div>
        </div>
      ) : (
        <form onSubmit={connect} className="space-y-3">
          <Guide id="telegram_token" defaultOpen />
          <Field label={t("channels.token")}>
            <input className="input font-mono text-sm" placeholder="123456789:AA..." value={token} onChange={(e) => setToken(e.target.value)} required />
          </Field>
          <button className="btn-primary w-full" disabled={busy || token.trim().length < 20}>{busy ? <Spinner /> : <Send className="h-4 w-4" />}{t("common.connect")}</button>
        </form>
      )}
    </ChannelCard>
  );
}

function TelegramExtras() {
  const t = useT();
  const { bot, refetch } = useBotContext();
  const [providerToken, setProviderToken] = useState("");
  const [busy, setBusy] = useState(false);
  const patch = async (body: Record<string, any>, success = t("common.saved")) => {
    setBusy(true);
    try {
      await api.patch(`/bots/${bot.id}/`, body);
      toast.success(success);
      refetch();
    } catch (e) {
      notifyError(e);
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <ChannelCard icon={<Users className="h-6 w-6" />} title={t("channels.groups")} text={t("channels.groupMode")} gradient="from-indigo-400 to-violet-600">
        <Guide id="telegram_groups" className="mb-3" />
        <div className="space-y-2">
          {[["off", t("channels.groupOff")], ["mentions", t("channels.groupMentions")], ["all", t("channels.groupAll")]].map(([value, label]) => (
            <button key={value} disabled={busy} onClick={() => patch({ group_mode: value })}
              className={cn("flex w-full items-center gap-3 rounded-2xl border px-4 py-3 text-left text-sm transition",
                bot.group_mode === value ? "border-brand-400/60 bg-brand-500/15 text-white" : "border-white/10 bg-white/[0.03] text-slate-300 hover:bg-white/[0.06]")}>
              <span className={cn("grid h-4 w-4 place-items-center rounded-full border", bot.group_mode === value ? "border-brand-300" : "border-white/30")}>
                {bot.group_mode === value && <span className="h-2 w-2 rounded-full bg-brand-300" />}
              </span>
              {label}
            </button>
          ))}
        </div>
      </ChannelCard>
      <ChannelCard icon={<CreditCard className="h-6 w-6" />} title={t("channels.payments")} text={t("channels.paymentsDesc")} gradient="from-amber-400 to-orange-600"
        status={bot.telegram_payments_enabled ? <Badge tone="green">{t("channels.paymentsOn")}</Badge> : <Badge tone="aqua">⭐ Stars</Badge>}>
        <Guide id="telegram_payments" className="mb-3" />
        <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); patch({ telegram_payment_token: providerToken.trim() }).then(() => setProviderToken("")); }}>
          <Field label={t("channels.providerToken")}>
            <input className="input font-mono text-sm" placeholder={bot.telegram_payments_enabled ? "••••••••" : "284685063:TEST:..."} value={providerToken} onChange={(e) => setProviderToken(e.target.value)} />
          </Field>
          <div className="flex gap-2">
            <button className="btn-glass flex-1" disabled={busy || !providerToken.trim()}>{t("common.save")}</button>
            {bot.telegram_payments_enabled && <button type="button" className="btn-danger" disabled={busy} onClick={() => patch({ telegram_payment_token: "" })}>{t("common.disconnect")}</button>}
          </div>
        </form>
      </ChannelCard>
    </>
  );
}

function WebWidgetCard() {
  const t = useT();
  const { bot, refetch } = useBotContext();
  const [settings, setSettings] = useState<Record<string, any>>(bot.web_settings ?? {});
  const [busy, setBusy] = useState(false);
  useEffect(() => setSettings(bot.web_settings ?? {}), [bot.web_settings]);
  const save = async (body: Record<string, any>) => {
    setBusy(true);
    try {
      await api.patch(`/bots/${bot.id}/`, body);
      toast.success(t("common.saved"));
      refetch();
    } catch (e) {
      notifyError(e);
    } finally {
      setBusy(false);
    }
  };
  const set = (key: string, value: any) => setSettings((s) => ({ ...s, [key]: value }));
  const color = settings.color || "#7c5cff";

  return (
    <ChannelCard icon={<Globe className="h-6 w-6" />} title={t("channels.web")} text={t("channels.webDesc")} gradient="from-emerald-400 to-teal-600"
      status={bot.web_enabled ? <Badge tone="green">{t("common.enabled")}</Badge> : <Badge>{t("common.disabled")}</Badge>}>
      <div className="grid gap-6 lg:grid-cols-[1fr_260px]">
        <div className="space-y-4">
          <Switch checked={!!bot.web_enabled} disabled={busy} onChange={(v) => save({ web_enabled: v })} label={t("channels.enableWidget")} />
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label={t("channels.widgetTitle")}><input className="input input-sm" value={settings.title ?? ""} onChange={(e) => set("title", e.target.value)} placeholder={bot.name} /></Field>
            <Field label={t("channels.greeting")}><input className="input input-sm" value={settings.subtitle ?? ""} onChange={(e) => set("subtitle", e.target.value)} /></Field>
          </div>
          <Field label={t("channels.color")}>
            <div className="flex items-center gap-2">
              {["#7c5cff", "#06b6d4", "#10b981", "#f59e0b", "#ef4444", "#ec4899", "#0f172a"].map((c) => (
                <button key={c} type="button" onClick={() => set("color", c)} style={{ background: c }}
                  className={cn("h-8 w-8 rounded-full ring-2 ring-offset-2 ring-offset-ink-900 transition", color === c ? "ring-white" : "ring-transparent")} />
              ))}
              <input type="color" value={color} onChange={(e) => set("color", e.target.value)} className="h-8 w-10 cursor-pointer rounded-lg border-0 bg-transparent" />
            </div>
          </Field>
          <button className="btn-glass btn-sm" disabled={busy} onClick={() => save({ web_settings: settings })}>{busy ? <Spinner /> : <Check className="h-3.5 w-3.5" />}{t("common.save")}</button>
          {bot.web_enabled && bot.embed_code && (
            <Field label={t("channels.embed")}>
              <div className="relative">
                <pre className="max-h-40 overflow-auto rounded-2xl border border-white/10 bg-ink-950/80 p-4 font-mono text-[11px] leading-relaxed text-emerald-200">{bot.embed_code}</pre>
                <button className="btn-glass btn-sm absolute right-2 top-2" onClick={async () => { await copyText(bot.embed_code); toast.success(t("common.copied")); }}>
                  <Copy className="h-3.5 w-3.5" />{t("common.copy")}
                </button>
              </div>
            </Field>
          )}
        </div>
        {/* live preview */}
        <div className="relative hidden h-[300px] overflow-hidden rounded-3xl border border-white/10 bg-gradient-to-br from-slate-200/[0.06] to-slate-500/[0.04] lg:block">
          <div className="absolute inset-x-4 top-4 space-y-2 opacity-40">
            <div className="h-3 w-2/3 rounded bg-white/20" /><div className="h-3 w-1/2 rounded bg-white/15" /><div className="h-16 rounded-xl bg-white/10" />
          </div>
          <div className="absolute bottom-16 right-4 w-[200px] overflow-hidden rounded-2xl bg-white text-slate-800 shadow-2xl">
            <div className="px-3 py-2.5 text-white" style={{ background: color }}>
              <div className="text-xs font-semibold">{settings.title || bot.name}</div>
              <div className="text-[10px] opacity-80">{settings.subtitle || t("channels.online")}</div>
            </div>
            <div className="space-y-1.5 p-2.5">
              <div className="w-4/5 rounded-xl rounded-bl-sm bg-slate-100 px-2.5 py-1.5 text-[10px]">{t("channels.previewGreeting")}</div>
              <div className="ml-auto w-3/5 rounded-xl rounded-br-sm px-2.5 py-1.5 text-[10px] text-white" style={{ background: color }}>{t("channels.previewQuestion")}</div>
            </div>
          </div>
          <div className="absolute bottom-4 right-4 grid h-10 w-10 place-items-center rounded-full text-white shadow-xl" style={{ background: color }}><MessageCircle className="h-5 w-5" /></div>
        </div>
      </div>
    </ChannelCard>
  );
}

function MetaCard({ kind }: { kind: "whatsapp" | "instagram" }) {
  const t = useT();
  const { bot } = useBotContext();
  const qc = useQueryClient();
  const { data: list = [] } = useQuery<any[]>({ queryKey: ["channels", bot.id], queryFn: () => api.get(`/bots/${bot.id}/channels/`) });
  const connection = list.find((c) => c.kind === kind);
  const [form, setForm] = useState({ external_id: "", access_token: "", app_secret: "" });
  const [busy, setBusy] = useState(false);
  const refresh = () => qc.invalidateQueries({ queryKey: ["channels", bot.id] });

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      await api.post(`/bots/${bot.id}/channels/`, { kind, ...form });
      setForm({ external_id: "", access_token: "", app_secret: "" });
      toast.success(t("common.connected"));
      refresh();
    } catch (error) {
      notifyError(error);
    } finally {
      setBusy(false);
    }
  };

  const isWa = kind === "whatsapp";
  return (
    <ChannelCard icon={isWa ? <MessageCircle className="h-6 w-6" /> : <Camera className="h-6 w-6" />}
      title={t(`channels.${kind}`)} text={t(`channels.${kind}Desc`)}
      gradient={isWa ? "from-green-400 to-emerald-600" : "from-pink-500 via-fuchsia-500 to-amber-400"}
      status={connection ? <Badge tone="green">{t("common.connected")}</Badge> : <Badge>{t("common.notConnected")}</Badge>}>
      {connection ? (
        <div className="space-y-3">
          <div className="text-sm text-slate-300">{connection.display_name || connection.external_id}</div>
          <CopyRow label={t("channels.webhookUrl")} value={connection.webhook_url} />
          <CopyRow label={t("channels.verifyToken")} value={connection.verify_token} />
          <p className="text-xs text-slate-500">{t("channels.metaHelp")}</p>
          {connection.last_error && <p className="text-xs text-rose-300">{connection.last_error}</p>}
          <button className="btn-danger btn-sm" onClick={async () => {
            if (await confirmAction(`${t("common.disconnect")}?`)) { await api.del(`/bots/${bot.id}/channels/${connection.id}/`); refresh(); }
          }}><Unplug className="h-3.5 w-3.5" />{t("common.disconnect")}</button>
        </div>
      ) : (
        <form onSubmit={submit} className="space-y-3">
          <Guide id={kind} defaultOpen />
          {isWa && <Field label={t("channels.phoneId")}><input className="input input-sm font-mono" value={form.external_id} onChange={(e) => setForm({ ...form, external_id: e.target.value })} required /></Field>}
          <Field label={t("channels.accessToken")}><input className="input input-sm font-mono" type="password" value={form.access_token} onChange={(e) => setForm({ ...form, access_token: e.target.value })} required /></Field>
          <Field label={t("channels.appSecret")}><input className="input input-sm font-mono" type="password" value={form.app_secret} onChange={(e) => setForm({ ...form, app_secret: e.target.value })} required /></Field>
          <button className="btn-primary w-full" disabled={busy}>{busy ? <Spinner /> : null}{t("common.connect")}</button>
        </form>
      )}
    </ChannelCard>
  );
}

export default function Channels() {
  const [tab, setTab] = useState<"telegram" | "commands" | "web" | "meta">("telegram");
  const t = useT();
  const { bot } = useBotContext();
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Segmented value={tab} onChange={setTab} options={[
          { value: "telegram", label: <span className="flex items-center gap-1.5"><Send className="h-3.5 w-3.5" />Telegram</span> },
          { value: "commands", label: <span className="flex items-center gap-1.5"><Terminal className="h-3.5 w-3.5" />{t("channels.commands")}</span> },
          { value: "web", label: <span className="flex items-center gap-1.5"><Globe className="h-3.5 w-3.5" />{t("channels.web")}</span> },
          { value: "meta", label: <span className="flex items-center gap-1.5"><MessageCircle className="h-3.5 w-3.5" />WhatsApp · Instagram</span> },
        ]} />
        {tab === "telegram" && (
          <button type="button" className="btn-glass btn-sm text-sky-300" onClick={() => setTab("commands")}>
            <Terminal className="h-3.5 w-3.5" />{t("channels.openCommands")}
          </button>
        )}
      </div>
      {tab === "telegram" && <div className="grid gap-6 xl:grid-cols-2"><TelegramCard /><TelegramExtras /></div>}
      {tab === "commands" && <TelegramProfile botId={bot.id} botName={bot.name} className="" />}
      {tab === "web" && <div className="space-y-4"><Guide id="web_widget" /><WebWidgetCard /></div>}
      {tab === "meta" && <div className="grid gap-6 lg:grid-cols-2"><MetaCard kind="whatsapp" /><MetaCard kind="instagram" /></div>}
    </div>
  );
}
