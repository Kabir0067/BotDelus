import { Handle, type NodeProps, NodeToolbar, Position, useReactFlow } from "@xyflow/react";
import {
  Bot, Calendar, CalendarClock, CircleHelp, Clock, CreditCard, GitBranch, Globe, Headphones, List, MessageSquare, Play,
  Copy, Sparkles, Square, Tag, Terminal, Trash2, Unlink, UserPlus, Variable,
} from "lucide-react";
import { memo } from "react";
import { useT } from "@/lib/i18n";
import { cn, uid } from "@/lib/utils";

export const NODE_ICONS: Record<string, any> = {
  play: Play, terminal: Terminal, "message-square": MessageSquare, list: List, "help-circle": CircleHelp,
  "git-branch": GitBranch, variable: Variable, sparkles: Sparkles, bot: Bot, globe: Globe, "user-plus": UserPlus,
  headphones: Headphones, clock: Clock, square: Square, "credit-card": CreditCard, tag: Tag,
  "calendar-clock": CalendarClock, calendar: Calendar,
};

const OUTPUT_LABELS: Record<string, Record<string, string>> = {
  ru: { true: "Да", false: "Нет", success: "Успех", error: "Ошибка", paid: "Оплачено", not_paid: "Не оплачено", exit: "Выход" },
  en: { true: "Yes", false: "No", success: "Success", error: "Error", paid: "Paid", not_paid: "Not paid", exit: "Exit" },
  tg: { true: "Ҳа", false: "Не", success: "Муваффақ", error: "Хато", paid: "Пардохт шуд", not_paid: "Пардохт нашуд", exit: "Баромад" },
};
const OUTPUT_COLORS: Record<string, string> = {
  true: "#34d399", false: "#fb7185", success: "#34d399", error: "#fb7185", paid: "#34d399", not_paid: "#fb7185", exit: "#fbbf24",
};

export interface BotNodeData {
  nodeType: string;
  spec?: any;
  lang?: "ru" | "en" | "tg";
  hasError?: boolean;
  [key: string]: any;
}

export function preview(data: BotNodeData): string {
  switch (data.nodeType) {
    case "command": return data.command || "";
    case "condition": return `${data.variable || "?"} ${data.operator || "equals"} ${data.value ?? ""}`;
    case "set_variable": return `${data.variable || "?"} = ${data.value ?? ""}`;
    case "delay": return `⏱ ${data.seconds || 0}s`;
    case "tag": return `${data.action === "remove" ? "−" : "+"} ${(data.tags || []).join(", ")}`;
    case "http_request": return `${data.method || "GET"} ${data.url || ""}`;
    case "payment": return `${data.title || ""} · ${data.amount || 0} ${data.currency || "XTR"}`;
    case "lead": return data.title || (data.fields || []).join(", ");
    case "question": return data.text || "";
    case "ai_reply": return data.prompt || "";
    case "ai_chat": return data.intro_text || data.instructions || "AI";
    default: return data.text || data.prompt || data.title || "";
  }
}

function NodeActions({ id, nodeType }: { id: string; nodeType: string }) {
  const t = useT();
  const { setNodes, setEdges, getNode } = useReactFlow();
  const button = "flex items-center gap-1.5 rounded-xl px-2.5 py-1.5 text-xs font-medium text-slate-200 transition hover:bg-white/10";
  const duplicate = () => {
    const node = getNode(id);
    if (!node) return;
    const copyId = uid(nodeType);
    setNodes((nodes) => [...nodes.map((n) => ({ ...n, selected: false })),
      { ...node, id: copyId, selected: true, position: { x: node.position.x + 40, y: node.position.y + 70 }, data: structuredClone(node.data) }]);
  };
  const disconnect = () => setEdges((edges) => edges.filter((e) => e.source !== id && e.target !== id));
  const remove = () => {
    setNodes((nodes) => nodes.filter((n) => n.id !== id));
    disconnect();
  };
  return (
    <NodeToolbar position={Position.Top} offset={10} className="glass-strong flex items-center gap-0.5 rounded-2xl p-1 shadow-2xl">
      {nodeType !== "start" && <button type="button" className={button} onClick={duplicate}><Copy className="h-3.5 w-3.5" />{t("builder.copyBlock")}</button>}
      <button type="button" className={button} onClick={disconnect}><Unlink className="h-3.5 w-3.5" />{t("builder.disconnectAll")}</button>
      {nodeType !== "start" && <button type="button" className={cn(button, "text-rose-300 hover:bg-rose-500/20")} onClick={remove}><Trash2 className="h-3.5 w-3.5" />{t("common.delete")}</button>}
    </NodeToolbar>
  );
}

function BotNodeComponent({ id, data, selected }: NodeProps) {
  const d = data as BotNodeData;
  const spec = d.spec || {};
  const lang = d.lang || "ru";
  const Icon = NODE_ICONS[spec.icon] || MessageSquare;
  const color = spec.color || "#7c6cff";
  const outputs: { id?: string; label?: string; color?: string }[] =
    spec.outputs === "dynamic:buttons"
      ? (d.buttons || []).map((b: any) => ({ id: b.id, label: b.label || "…" }))
      : (spec.outputs || ["default"]).map((o: string) => (o === "default" ? {} : { id: o, label: (OUTPUT_LABELS[lang] ?? OUTPUT_LABELS.en)[o] || o, color: OUTPUT_COLORS[o] }));
  const isTrigger = d.nodeType === "start" || d.nodeType === "command";
  const text = preview(d);

  return (
    <>
    {selected && <NodeActions id={id} nodeType={d.nodeType} />}
    <div className={cn("w-[250px] rounded-2xl border bg-[#15122f]/90 shadow-glass backdrop-blur-xl transition",
      selected ? "border-aqua-300/70 shadow-glow-aqua" : d.hasError ? "border-rose-400/70" : "border-white/[0.12]")}>
      {!isTrigger && <Handle type="target" position={Position.Left} style={{ background: color, top: 26 }} />}
      <div className="flex items-center gap-2.5 rounded-t-2xl border-b border-white/[0.08] px-3 py-2.5"
        style={{ background: `linear-gradient(90deg, ${color}33, transparent)` }}>
        <span className="grid h-7 w-7 shrink-0 place-items-center rounded-lg text-white" style={{ background: color }}>
          <Icon className="h-4 w-4" />
        </span>
        <span className="truncate text-[13px] font-semibold text-white">{spec.label || d.nodeType}</span>
        {spec.waits_for_input && <span className="ml-auto h-2 w-2 shrink-0 rounded-full bg-amber-300" title="waits for input" />}
      </div>
      {text && <div className="line-clamp-3 whitespace-pre-line px-3 pt-2.5 text-[12px] leading-snug text-slate-300">{text}</div>}
      <div className="space-y-1 px-3 pb-3 pt-2">
        {outputs.map((out, i) => (
          <div key={out.id ?? `default-${i}`} className={cn("relative flex items-center justify-end", out.label ? "min-h-[24px]" : "h-3")}>
            {out.label && (
              <span className="max-w-[200px] truncate rounded-lg bg-white/[0.07] px-2 py-0.5 text-[11px] text-slate-200"
                style={out.color ? { color: out.color } : undefined}>{out.label}</span>
            )}
            <Handle type="source" position={Position.Right} id={out.id} style={{ background: out.color || color, right: -18 }} />
          </div>
        ))}
      </div>
    </div>
    </>
  );
}

export const BotNode = memo(BotNodeComponent);
