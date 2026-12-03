import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarClock, Megaphone, Plus, Send, Users, X } from "lucide-react";
import { type FormEvent, type KeyboardEvent, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { toast } from "sonner";
import { Badge, EmptyState, Field, Modal, Segmented, Spinner, Switch } from "@/components/ui";
import { api } from "@/lib/api";
import { notifyError, useDebounced } from "@/lib/hooks";
import { useLang, useT } from "@/lib/i18n";
import { cn, formatDate } from "@/lib/utils";
import { channelIcon } from "./BotsList";

const CHANNELS = ["telegram", "whatsapp", "instagram"];
const TONES: Record<string, any> = { scheduled: "aqua", queued: "amber", sending: "brand", done: "green", failed: "red", canceled: "slate" };

function TagInput({ value, onChange }: { value: string[]; onChange: (v: string[]) => void }) {
  const [draft, setDraft] = useState("");
  const add = () => {
    const v = draft.trim();
    if (v && !value.includes(v)) onChange([...value, v]);
    setDraft("");
  };
  return (
    <div className="flex flex-wrap gap-1.5 rounded-2xl border border-white/10 bg-white/[0.04] p-2">
      {value.map((tag) => <span key={tag} className="chip">{tag}<button type="button" onClick={() => onChange(value.filter((x) => x !== tag))}><X className="h-3 w-3" /></button></span>)}
      <input className="min-w-[80px] flex-1 bg-transparent px-1 text-sm outline-none" value={draft} placeholder="+ tag" onChange={(e) => setDraft(e.target.value)} onBlur={add}
        onKeyDown={(e: KeyboardEvent) => { if (e.key === "Enter" || e.key === ",") { e.preventDefault(); add(); } }} />
    </div>
  );
}

function Composer({ botId, open, onClose }: { botId: string; open: boolean; onClose: () => void }) {
  const t = useT();
  const qc = useQueryClient();
  const [text, setText] = useState("");
  const [channels, setChannels] = useState<string[]>(["telegram"]);
  const [tags, setTags] = useState<string[]>([]);
  const [language, setLanguage] = useState<"" | "ru" | "en">("");
  const [days, setDays] = useState<string>("");
  const [scheduled, setScheduled] = useState(false);
  const [when, setWhen] = useState("");
  const [busy, setBusy] = useState(false);
  const [count, setCount] = useState<number | null>(null);

  const segment: Record<string, any> = {};
  if (tags.length) segment.tags_any = tags;
  if (language) segment.language = language;
  if (Number(days) > 0) segment.active_within_days = Number(days);
  const key = useDebounced(JSON.stringify({ channels, segment }), 350);

  useEffect(() => {
    if (!open) return;
    api.post(`/bots/${botId}/broadcasts/audience/`, JSON.parse(key)).then((r) => setCount(r.count)).catch(() => setCount(null));
  }, [key, open, botId]);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      await api.post(`/bots/${botId}/broadcasts/`, {
        text, channels, segment, scheduled_at: scheduled && when ? new Date(when).toISOString() : null,
      });
      toast.success(t("broadcasts.created"));
      qc.invalidateQueries({ queryKey: ["broadcasts", botId] });
      setText("");
      onClose();
    } catch (error) {
      notifyError(error);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal open={open} onClose={onClose} title={t("broadcasts.new")} wide>
      <form onSubmit={submit} className="space-y-5">
        <Field label={t("broadcasts.text")}>
          <textarea className="input min-h-[140px]" value={text} onChange={(e) => setText(e.target.value)} maxLength={4000} required />
          <div className="mt-1 text-right text-xs text-slate-500">{text.length}/4000</div>
        </Field>
        <Field label={t("broadcasts.channels")}>
          <div className="flex flex-wrap gap-2">
            {CHANNELS.map((c) => {
              const Icon = channelIcon[c];
              const on = channels.includes(c);
              return (
                <button key={c} type="button" onClick={() => setChannels(on ? channels.filter((x) => x !== c) : [...channels, c])}
                  className={cn("flex items-center gap-2 rounded-2xl border px-4 py-2 text-sm capitalize transition",
                    on ? "border-brand-400/60 bg-brand-500/15 text-white" : "border-white/10 text-slate-400 hover:bg-white/[0.05]")}>
                  <Icon className="h-4 w-4" />{c}
                </button>
              );
            })}
          </div>
        </Field>
        <div className="grid gap-4 sm:grid-cols-3">
          <Field label={t("broadcasts.tagsAny")} className="sm:col-span-3"><TagInput value={tags} onChange={setTags} /></Field>
          <Field label={t("broadcasts.language")}>
            <Segmented value={language} onChange={setLanguage} options={[{ value: "", label: t("broadcasts.any") }, { value: "ru", label: "RU" }, { value: "en", label: "EN" }]} />
          </Field>
          <Field label={t("broadcasts.activeDays")} className="sm:col-span-2">
            <input className="input input-sm" type="number" min={1} value={days} onChange={(e) => setDays(e.target.value)} placeholder={t("broadcasts.any")} />
          </Field>
        </div>
        <div className="space-y-3 rounded-2xl border border-white/10 bg-white/[0.03] p-4">
          <Switch checked={scheduled} onChange={setScheduled} label={t("broadcasts.schedule")} />
          {scheduled && <input className="input input-sm" type="datetime-local" value={when} onChange={(e) => setWhen(e.target.value)} required />}
        </div>
        <div className="flex flex-col items-center justify-between gap-3 sm:flex-row">
          <div className="flex items-center gap-2 text-sm text-slate-300"><Users className="h-4 w-4 text-brand-300" />
            {count === null ? "…" : t("broadcasts.audience", { n: count })}</div>
          <button className="btn-primary" disabled={busy || !text.trim() || !channels.length || count === 0}>
            {busy ? <Spinner /> : scheduled ? <CalendarClock className="h-4 w-4" /> : <Send className="h-4 w-4" />}
            {scheduled ? t("broadcasts.schedule") : t("broadcasts.sendNow")}
          </button>
        </div>
      </form>
    </Modal>
  );
}

export default function Broadcasts() {
  const t = useT();
  const lang = useLang();
  const { botId = "" } = useParams();
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const { data } = useQuery({
    queryKey: ["broadcasts", botId], queryFn: () => api.get(`/bots/${botId}/broadcasts/`, { page_size: 50 }),
    refetchInterval: (q) => ((q.state.data as any)?.results ?? []).some((b: any) => ["queued", "sending"].includes(b.status)) ? 3000 : false,
  });
  const list: any[] = data?.results ?? [];

  const cancel = async (id: string) => {
    try {
      await api.post(`/bots/${botId}/broadcasts/${id}/cancel/`, {});
      qc.invalidateQueries({ queryKey: ["broadcasts", botId] });
    } catch (e) {
      notifyError(e);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
        <div>
          <h2 className="text-xl font-bold text-white">{t("broadcasts.title")}</h2>
          <p className="mt-1 text-sm text-slate-400">{t("broadcasts.subtitle")}</p>
        </div>
        <button className="btn-primary" onClick={() => setOpen(true)}><Plus className="h-4 w-4" />{t("broadcasts.new")}</button>
      </div>
      {!list.length && <EmptyState icon={<Megaphone className="h-8 w-8" />} title={t("common.empty")} text={t("broadcasts.subtitle")}
        action={<button className="btn-primary" onClick={() => setOpen(true)}><Plus className="h-4 w-4" />{t("broadcasts.new")}</button>} />}
      <div className="grid gap-4 lg:grid-cols-2">
        {list.map((b) => {
          const pct = b.total ? Math.round(((b.sent + b.failed) / b.total) * 100) : 0;
          return (
            <div key={b.id} className="glass glass-hover p-5">
              <div className="mb-3 flex items-center justify-between gap-3">
                <Badge tone={TONES[b.status]}>{t(`broadcasts.statuses.${b.status}`)}</Badge>
                <span className="text-xs text-slate-500">{formatDate(b.scheduled_at || b.created_at, lang)}</span>
              </div>
              <p className="line-clamp-3 whitespace-pre-line text-sm text-slate-200">{b.text}</p>
              <div className="mt-4">
                <div className="h-1.5 overflow-hidden rounded-full bg-white/10">
                  <div className="h-full rounded-full bg-gradient-to-r from-brand-500 to-aqua-400 transition-all" style={{ width: `${pct}%` }} />
                </div>
                <div className="mt-2 flex items-center justify-between text-xs">
                  <div className="flex gap-3 text-slate-400">
                    <span>{t("common.total")}: <b className="text-white">{b.total}</b></span>
                    <span>{t("broadcasts.sent")}: <b className="text-emerald-300">{b.sent}</b></span>
                    {!!b.failed && <span>{t("broadcasts.failed")}: <b className="text-rose-300">{b.failed}</b></span>}
                  </div>
                  <div className="flex gap-1">{(b.channels ?? []).map((c: string) => { const Icon = channelIcon[c]; return Icon ? <Icon key={c} className="h-3.5 w-3.5 text-slate-400" /> : null; })}</div>
                </div>
              </div>
              {["scheduled", "queued"].includes(b.status) && (
                <button className="btn-ghost btn-sm mt-3 text-rose-300" onClick={() => cancel(b.id)}><X className="h-3.5 w-3.5" />{t("common.cancel")}</button>
              )}
              {b.error && <p className="mt-2 text-xs text-rose-300">{b.error}</p>}
            </div>
          );
        })}
      </div>
      <Composer botId={botId} open={open} onClose={() => setOpen(false)} />
    </div>
  );
}
