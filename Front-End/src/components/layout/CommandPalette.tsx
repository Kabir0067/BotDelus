import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import { Bot, BotMessageSquare, CornerDownLeft, Plus, Search } from "lucide-react";
import { type KeyboardEvent, type ReactNode, useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useNavigate } from "react-router-dom";
import { api } from "@/lib/api";
import { useT } from "@/lib/i18n";
import { cn } from "@/lib/utils";

export interface PaletteLink { to: string; label: string; icon: any }

interface Item { id: string; group: string; label: string; hint?: string; icon: ReactNode; to: string }

/** Ctrl/⌘+K: jump to any page, bot or action from the keyboard. */
export function CommandPalette({ open, onClose, links }: { open: boolean; onClose: () => void; links: PaletteLink[] }) {
  const t = useT();
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const { data: bots } = useQuery({ queryKey: ["bots", "palette"], queryFn: () => api.get("/bots/", { page_size: 50 }), enabled: open });

  useEffect(() => {
    if (open) {
      setQuery("");
      setActive(0);
      setTimeout(() => input.current?.focus(), 30);
    }
  }, [open]);

  const items = useMemo<Item[]>(() => {
    const actions: Item[] = [
      { id: "a-agent", group: t("palette.actions"), label: t("palette.agent"), icon: <BotMessageSquare className="h-4 w-4 text-brand-300" />, to: "/ai/agent" },
      { id: "a-new", group: t("palette.actions"), label: t("bots.create"), icon: <Plus className="h-4 w-4 text-aqua-300" />, to: "/bots/new" },
    ];
    const pages: Item[] = links.map((l) => ({ id: `p-${l.to}`, group: t("palette.pages"), label: l.label, icon: <l.icon className="h-4 w-4" />, to: l.to }));
    const botItems: Item[] = (bots?.results ?? []).flatMap((b: any) => [
      { id: `b-${b.id}`, group: t("palette.bots"), label: b.name, hint: t(`bots.status.${b.status}`), icon: <Bot className="h-4 w-4 text-emerald-300" />, to: `/bots/${b.id}` },
      { id: `bb-${b.id}`, group: t("palette.bots"), label: `${b.name} · ${t("bot.builder")}`, icon: <Bot className="h-4 w-4 text-slate-400" />, to: `/bots/${b.id}/builder` },
    ]);
    const all = [...actions, ...pages, ...botItems];
    const q = query.trim().toLowerCase();
    return q ? all.filter((i) => `${i.label} ${i.hint ?? ""}`.toLowerCase().includes(q)) : all.filter((i) => !i.id.startsWith("bb-"));
  }, [links, bots, query, t]);

  useEffect(() => { setActive(0); }, [query]);
  useEffect(() => {
    list.current?.querySelector(`[data-index="${active}"]`)?.scrollIntoView({ block: "nearest" });
  }, [active]);

  const go = (item?: Item) => {
    if (!item) return;
    onClose();
    navigate(item.to);
  };

  const onKey = (e: KeyboardEvent) => {
    if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(items.length - 1, a + 1)); }
    if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(0, a - 1)); }
    if (e.key === "Enter") { e.preventDefault(); go(items[active]); }
    if (e.key === "Escape") onClose();
  };

  let lastGroup = "";
  return createPortal(
    <AnimatePresence>
      {open && (
        <motion.div className="fixed inset-0 z-[80] flex items-start justify-center px-4 pt-[12vh]" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
          <div className="absolute inset-0 bg-ink-950/70 backdrop-blur-sm" onClick={onClose} />
          <motion.div initial={{ opacity: 0, y: -12, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: -8 }}
            transition={{ type: "spring", damping: 28, stiffness: 380 }}
            className="glass-strong glass-shine relative w-full max-w-xl overflow-hidden" onKeyDown={onKey}>
            <div className="flex items-center gap-3 border-b border-white/[0.08] px-4">
              <Search className="h-5 w-5 text-slate-400" />
              <input ref={input} value={query} onChange={(e) => setQuery(e.target.value)} placeholder={t("palette.placeholder")}
                className="h-14 flex-1 bg-transparent text-[15px] text-white outline-none placeholder:text-slate-500" />
              <kbd className="rounded-lg border border-white/15 px-1.5 py-0.5 text-[10px] text-slate-400">Esc</kbd>
            </div>
            <div ref={list} className="max-h-[50vh] overflow-y-auto p-2">
              {!items.length && <p className="px-3 py-10 text-center text-sm text-slate-500">{t("palette.empty")}</p>}
              {items.map((item, index) => {
                const header = item.group !== lastGroup ? item.group : null;
                lastGroup = item.group;
                return (
                  <div key={item.id}>
                    {header && <div className="px-3 pb-1 pt-3 text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-500">{header}</div>}
                    <button data-index={index} onMouseEnter={() => setActive(index)} onClick={() => go(item)}
                      className={cn("flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm transition",
                        index === active ? "bg-gradient-to-r from-brand-500/25 to-aqua-500/10 text-white" : "text-slate-300")}>
                      <span className="grid h-8 w-8 place-items-center rounded-lg bg-white/[0.06]">{item.icon}</span>
                      <span className="flex-1 truncate">{item.label}</span>
                      {item.hint && <span className="text-xs text-slate-500">{item.hint}</span>}
                      {index === active && <CornerDownLeft className="h-3.5 w-3.5 text-slate-400" />}
                    </button>
                  </div>
                );
              })}
            </div>
            <div className="border-t border-white/[0.08] px-4 py-2 text-[11px] text-slate-500">{t("palette.hint")}</div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>,
    document.body,
  );
}
