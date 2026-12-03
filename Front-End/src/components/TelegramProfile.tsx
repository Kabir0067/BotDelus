import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowDown, ArrowUp, Bot, ListPlus, Plus, Save, Terminal, Workflow, X } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { Guide } from "@/components/Guide";
import { Card, Field, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useT } from "@/lib/i18n";

interface Command { command: string; description: string }

const PRESETS: { command: string; key: string }[] = [
  { command: "menu", key: "tgProfile.presetMenu" },
  { command: "price", key: "tgProfile.presetPrice" },
  { command: "help", key: "tgProfile.presetHelp" },
  { command: "book", key: "tgProfile.presetBook" },
  { command: "contacts", key: "tgProfile.presetContacts" },
  { command: "faq", key: "tgProfile.presetFaq" },
];

/** Command menu ("/" button) and descriptions of a Telegram bot, with a live preview. */
export function TelegramProfile({ botId, botName, className = "xl:col-span-3" }: { botId: string; botName: string; className?: string }) {
  const t = useT();
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["tg-profile", botId], queryFn: () => api.get(`/bots/${botId}/telegram/profile/`) });
  const [commands, setCommands] = useState<Command[]>([]);
  const [description, setDescription] = useState("");
  const [short, setShort] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!data) return;
    setCommands(data.commands?.length ? data.commands : data.suggested);
    setDescription(data.description || "");
    setShort(data.short_description || "");
  }, [data]);

  const update = (i: number, patch: Partial<Command>) => setCommands((list) => list.map((c, j) => (j === i ? { ...c, ...patch } : c)));
  const move = (i: number, dir: -1 | 1) => setCommands((list) => {
    const j = i + dir;
    if (j < 0 || j >= list.length) return list;
    const copy = [...list];
    [copy[i], copy[j]] = [copy[j], copy[i]];
    return copy;
  });
  const save = async () => {
    setBusy(true);
    try {
      const res = await api.put(`/bots/${botId}/telegram/profile/`, { commands, description, short_description: short });
      if (res.sync?.ok === false) toast.warning(t("tgProfile.syncFailed", { error: res.sync.error }));
      else toast.success(res.sync?.ok ? t("tgProfile.synced") : t("tgProfile.savedLater"));
      qc.invalidateQueries({ queryKey: ["tg-profile", botId] });
    } catch (e) {
      notifyError(e);
    } finally {
      setBusy(false);
    }
  };

  const existing = new Set(commands.map((c) => c.command.trim().toLowerCase()));

  return (
    <Card className={className}>
      <div className="mb-5 flex flex-wrap items-center gap-3">
        <span className="grid h-12 w-12 place-items-center rounded-2xl bg-gradient-to-br from-sky-400 to-indigo-600 text-white shadow-glow"><Terminal className="h-6 w-6" /></span>
        <div className="min-w-0 flex-1">
          <h3 className="font-sans text-lg font-semibold text-white">{t("tgProfile.title")}</h3>
          <p className="text-sm text-slate-400">{t("tgProfile.subtitle")}</p>
        </div>
        <Link to={`/bots/${botId}/builder`} className="btn-glass btn-sm"><Workflow className="h-3.5 w-3.5" />{t("tgProfile.openInBuilder")}</Link>
        <button className="btn-primary" disabled={busy || !data} onClick={save}>{busy ? <Spinner /> : <Save className="h-4 w-4" />}{t("common.save")}</button>
      </div>
      <div className="grid gap-6 lg:grid-cols-[1fr_300px]">
        <div className="space-y-5">
          <Guide id="telegram_commands" />
          <div>
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
              <span className="field-label mb-0">{t("tgProfile.commands")}</span>
              <button type="button" className="btn-ghost btn-sm" onClick={() => setCommands(data?.suggested ?? [])}><ListPlus className="h-3.5 w-3.5" />{t("tgProfile.fromFlow")}</button>
            </div>
            <div className="mb-3 flex flex-wrap items-center gap-1.5">
              <span className="text-xs text-slate-500">{t("tgProfile.presets")}:</span>
              {PRESETS.map((p) => {
                const used = existing.has(p.command);
                return (
                  <button key={p.command} type="button" disabled={used || commands.length >= 50}
                    onClick={() => setCommands((list) => [...list, { command: p.command, description: t(p.key) }])}
                    className="rounded-lg border border-white/10 bg-white/[0.04] px-2 py-1 font-mono text-xs text-sky-300 transition hover:border-sky-400/40 hover:bg-sky-500/10 disabled:cursor-not-allowed disabled:opacity-40">
                    +/{p.command}
                  </button>
                );
              })}
            </div>
            <div className="space-y-2">
              {commands.map((c, i) => (
                <div key={i} className="flex items-center gap-1.5 sm:gap-2">
                  <div className="relative w-36 shrink-0 sm:w-40">
                    <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 font-mono text-sm text-brand-300">/</span>
                    <input className="input input-sm pl-6 font-mono" value={c.command} maxLength={32} placeholder="help"
                      onChange={(e) => update(i, { command: e.target.value.toLowerCase().replace(/[^a-z0-9_]/g, "") })} />
                  </div>
                  <input className="input input-sm" value={c.description} maxLength={256} placeholder={t("tgProfile.descriptionPlaceholder")}
                    onChange={(e) => update(i, { description: e.target.value })} />
                  <button type="button" className="btn-icon btn-ghost shrink-0" disabled={i === 0} onClick={() => move(i, -1)} aria-label="Move up"><ArrowUp className="h-3.5 w-3.5" /></button>
                  <button type="button" className="btn-icon btn-ghost shrink-0" disabled={i === commands.length - 1} onClick={() => move(i, 1)} aria-label="Move down"><ArrowDown className="h-3.5 w-3.5" /></button>
                  <button type="button" className="btn-icon btn-ghost shrink-0" onClick={() => setCommands((list) => list.filter((_, j) => j !== i))} aria-label={t("common.remove")}><X className="h-4 w-4" /></button>
                </div>
              ))}
              <button type="button" className="btn-glass btn-sm w-full" disabled={commands.length >= 50}
                onClick={() => setCommands((list) => [...list, { command: "", description: "" }])}><Plus className="h-3.5 w-3.5" />{t("tgProfile.addCommand")}</button>
            </div>
          </div>
          <Field label={t("tgProfile.description")} hint={`${description.length}/512 · ${t("tgProfile.descriptionHint")}`}>
            <textarea className="input min-h-[90px]" maxLength={512} value={description} onChange={(e) => setDescription(e.target.value)} />
          </Field>
          <Field label={t("tgProfile.short")} hint={`${short.length}/120 · ${t("tgProfile.shortHint")}`}>
            <input className="input" maxLength={120} value={short} onChange={(e) => setShort(e.target.value)} />
          </Field>
        </div>

        {/* live preview */}
        <div className="h-fit overflow-hidden rounded-[1.75rem] border border-white/10 bg-[#0e1621] shadow-2xl">
          <div className="flex items-center gap-2.5 bg-[#17212b] px-4 py-3">
            <span className="grid h-9 w-9 place-items-center rounded-full bg-gradient-to-br from-sky-400 to-brand-500 text-white"><Bot className="h-4 w-4" /></span>
            <div className="min-w-0">
              <div className="truncate text-sm font-semibold text-white">{botName}</div>
              <div className="truncate text-[11px] text-sky-300/80">{short || "bot"}</div>
            </div>
          </div>
          <div className="space-y-3 p-4">
            {description && (
              <div className="rounded-2xl bg-[#182533] p-3 text-center">
                <div className="mb-1 text-xs font-semibold text-sky-300">{t("tgProfile.whatCan")}</div>
                <p className="whitespace-pre-line text-xs leading-relaxed text-slate-200">{description}</p>
              </div>
            )}
            <div className="rounded-2xl bg-[#182533] p-1.5">
              {commands.filter((c) => c.command).slice(0, 7).map((c) => (
                <div key={c.command} className="flex items-baseline gap-2 rounded-xl px-2.5 py-1.5 text-xs">
                  <span className="font-mono font-semibold text-sky-300">/{c.command}</span>
                  <span className="truncate text-slate-400">{c.description}</span>
                </div>
              ))}
              {!commands.some((c) => c.command) && <p className="px-2.5 py-2 text-xs text-slate-500">{t("common.empty")}</p>}
            </div>
            <div className="flex items-center gap-2 rounded-full bg-[#17212b] px-3 py-2 text-xs text-slate-400">
              <span className="rounded-lg bg-sky-500 px-2 py-0.5 font-semibold text-white">≡ {t("tgProfile.menu")}</span>{t("tgProfile.message")}
            </div>
          </div>
        </div>
      </div>
    </Card>
  );
}
