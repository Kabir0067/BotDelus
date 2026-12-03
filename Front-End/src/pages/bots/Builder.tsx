import { useQuery } from "@tanstack/react-query";
import {
  addEdge, Background, reconnectEdge, BackgroundVariant, type Connection, Controls, type Edge, MiniMap, type Node, ReactFlow,
  ReactFlowProvider, useEdgesState, useNodesInitialized, useNodesState, useReactFlow,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import {
  AlertTriangle, Check, CheckCircle2, Expand, FlaskConical, LayoutTemplate, Loader2, Maximize, MousePointerClick, PanelLeftClose,
  PanelLeftOpen, PanelRightClose, PanelRightOpen, Plus, Redo2, Search, ShieldCheck, Shrink, Sparkles, Terminal, Undo2, Wand,
} from "lucide-react";
import { type DragEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { toast } from "sonner";
import { BotNode, NODE_ICONS } from "@/components/builder/BotNode";
import { DeletableEdge } from "@/components/builder/DeletableEdge";
import { PropertiesPanel } from "@/components/builder/PropertiesPanel";
import { confirmAction, Modal, Skeleton, Spinner } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { notifyError } from "@/lib/hooks";
import { useLang, useT } from "@/lib/i18n";
import { cn, uid } from "@/lib/utils";
import { useBotContext } from "./BotLayout";

const nodeTypes = { botNode: BotNode };
const edgeTypes = { deletable: DeletableEdge };
const CLIPBOARD = "bd-builder-clipboard";
const DND_TYPE = "application/botdelus-node";

function toFlow(graph: any, specs: Record<string, any>, lang: string): { nodes: Node[]; edges: Edge[] } {
  const nodes = (graph?.nodes ?? []).map((n: any) => {
    const nodeType = n.data?.nodeType || n.type;
    return { id: String(n.id), type: "botNode", position: n.position || { x: 0, y: 0 },
      data: { ...(n.data || {}), nodeType, spec: specs[nodeType], lang } };
  });
  const seen = new Set<string>();
  const edges = (graph?.edges ?? []).map((e: any) => ({
    id: String(e.id || `e_${e.source}_${e.sourceHandle || "d"}_${e.target}`), source: String(e.source), target: String(e.target),
    sourceHandle: e.sourceHandle ?? null, type: "deletable", animated: true,
  })).filter((e: Edge) => (seen.has(e.id) ? false : (seen.add(e.id), true))); // older flows may contain duplicates
  return { nodes, edges };
}

function toGraph(nodes: Node[], edges: Edge[], viewport?: any) {
  return {
    nodes: nodes.map((n) => {
      const { spec, lang, hasError, ...data } = n.data as any;
      return { id: n.id, type: data.nodeType, position: { x: Math.round(n.position.x), y: Math.round(n.position.y) }, data };
    }),
    edges: edges.map((e) => ({ id: e.id, source: e.source, target: e.target, ...(e.sourceHandle ? { sourceHandle: e.sourceHandle } : {}) })),
    ...(viewport ? { viewport } : {}),
  };
}

function defaultData(spec: any, lang: string) {
  const data: Record<string, any> = { nodeType: spec.type };
  for (const f of spec.fields ?? []) if (f.default !== undefined) data[f.name] = f.default;
  if (spec.type === "buttons") data.buttons = [{ id: uid("btn"), label: lang === "ru" ? "Вариант 1" : lang === "tg" ? "Варианти 1" : "Option 1" }];
  if (spec.type === "message" || spec.type === "buttons" || spec.type === "question") data.text = "";
  return data;
}

function readFlag(key: string, fallback: boolean) {
  try {
    const value = localStorage.getItem(key);
    return value === null ? fallback : value === "1";
  } catch {
    return fallback;
  }
}

function writeFlag(key: string, value: boolean) {
  try {
    localStorage.setItem(key, value ? "1" : "0");
  } catch {
    /* storage unavailable (private mode) */
  }
}

function Canvas({ botId }: { botId: string }) {
  const t = useT();
  const lang = useLang();
  const flow = useReactFlow();
  const wrapper = useRef<HTMLDivElement>(null);
  const { data: catalog } = useQuery({ queryKey: ["node-types", lang], queryFn: () => api.get("/flows/node-types/") });
  const { data: sequencesPage } = useQuery({ queryKey: ["sequences", botId], queryFn: () => api.get(`/bots/${botId}/sequences/`) });
  const { data: templates } = useQuery({ queryKey: ["templates", lang], queryFn: () => api.get("/flows/templates/") });
  const specs = useMemo(() => Object.fromEntries((catalog?.nodes ?? []).map((n: any) => [n.type, n])), [catalog]);
  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);
  const [revision, setRevision] = useState<number | null>(null);
  const [status, setStatus] = useState<"saved" | "saving" | "dirty" | "conflict">("saved");
  const [report, setReport] = useState<any>(null);
  const [validating, setValidating] = useState(false);
  const [showTemplates, setShowTemplates] = useState(false);
  const [showCommands, setShowCommands] = useState(false);
  const [blockQuery, setBlockQuery] = useState("");
  const [newCmd, setNewCmd] = useState("");
  const [newCmdReply, setNewCmdReply] = useState("");
  const [syncingCmds, setSyncingCmds] = useState(false);
  const lastSaved = useRef<string>("");
  const loaded = useRef(false);
  const { bot } = useBotContext();
  const [full, setFull] = useState(false);
  const [rail, setRail] = useState(() => readFlag("bd-builder-rail", false));
  const [showProps, setShowProps] = useState(() => readFlag("bd-builder-props", true));
  const native = useRef(false);
  const focus = useRef<{ id: string }[] | null>(null);
  const past = useRef<string[]>([]);
  const future = useRef<string[]>([]);
  const committed = useRef<string | null>(null);
  const restoring = useRef(false);
  const [, setHistoryTick] = useState(0);
  const nodesReady = useNodesInitialized();

  const load = useCallback(async () => {
    const res = await api.get(`/bots/${botId}/flow/`);
    const converted = toFlow(res.graph, specs, lang);
    setNodes(converted.nodes);
    setEdges(converted.edges);
    setRevision(res.revision);
    lastSaved.current = JSON.stringify(toGraph(converted.nodes, converted.edges));
    loaded.current = true;
    setStatus("saved");
    // Open on the beginning of the scenario at a readable zoom; "Fit view" still shows the whole map.
    const minX = Math.min(...converted.nodes.map((n: any) => n.position.x));
    focus.current = converted.nodes.filter((n: any) => n.position.x < minX + 520).map((n: any) => ({ id: n.id }));
    past.current = [];
    future.current = [];
    committed.current = null;
    setHistoryTick((v) => v + 1);
  }, [botId, specs, lang, setNodes, setEdges]);

  // Zoom only after React Flow has measured the blocks, otherwise the fit is computed on empty sizes.
  useEffect(() => {
    if (!nodesReady || !focus.current) return;
    const head = focus.current;
    focus.current = null;
    requestAnimationFrame(() => flow.fitView({ nodes: head.length ? head : undefined, padding: 0.3, minZoom: 0.55, maxZoom: 1, duration: 300 }));
  }, [nodesReady, flow]);

  useEffect(() => {
    if (catalog) load().catch(notifyError);
  }, [catalog]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    setNodes((ns) => ns.map((n) => ({ ...n, data: { ...n.data, spec: specs[(n.data as any).nodeType], lang } })));
  }, [specs, lang, setNodes]);

  const serialized = useMemo(() => JSON.stringify(toGraph(nodes, edges)), [nodes, edges]);

  useEffect(() => {
    if (!loaded.current || status === "conflict" || serialized === lastSaved.current) return;
    setStatus("dirty");
    const timer = setTimeout(async () => {
      setStatus("saving");
      try {
        const res = await api.put(`/bots/${botId}/flow/`, { graph: { ...JSON.parse(serialized), viewport: flow.getViewport() }, revision });
        setRevision(res.revision);
        lastSaved.current = serialized;
        setStatus("saved");
      } catch (e) {
        if (e instanceof ApiError && e.status === 409) {
          setStatus("conflict");
          toast.error(t("builder.conflict"));
        } else {
          setStatus("dirty");
          notifyError(e);
        }
      }
    }, 1200);
    return () => clearTimeout(timer);
  }, [serialized]); // eslint-disable-line react-hooks/exhaustive-deps

  // ---- undo / redo: snapshots are committed after a short pause, so one drag = one step
  useEffect(() => {
    if (!loaded.current) return;
    if (restoring.current) {
      restoring.current = false;
      committed.current = serialized;
      return;
    }
    if (committed.current === null) {
      committed.current = serialized;
      return;
    }
    const timer = setTimeout(() => {
      if (committed.current !== null && committed.current !== serialized) {
        past.current.push(committed.current);
        if (past.current.length > 100) past.current.shift();
        future.current = [];
        committed.current = serialized;
        setHistoryTick((v) => v + 1);
      }
    }, 450);
    return () => clearTimeout(timer);
  }, [serialized]); // eslint-disable-line react-hooks/exhaustive-deps

  const restore = (snapshot: string) => {
    const graph = JSON.parse(snapshot);
    const converted = toFlow(graph, specs, lang);
    restoring.current = true;
    committed.current = snapshot;
    setNodes(converted.nodes);
    setEdges(converted.edges);
    setHistoryTick((v) => v + 1);
  };

  const undo = () => {
    if (committed.current !== null && committed.current !== serialized) {
      future.current.push(serialized);
      restore(committed.current);
      return;
    }
    const previous = past.current.pop();
    if (!previous) return;
    future.current.push(serialized);
    restore(previous);
  };

  const redo = () => {
    const next = future.current.pop();
    if (!next) return;
    past.current.push(serialized);
    restore(next);
  };

  const canUndo = past.current.length > 0 || (committed.current !== null && committed.current !== serialized);
  const canRedo = future.current.length > 0;

  const selected = nodes.find((n) => n.selected);

  const onConnect = useCallback((connection: Connection) => {
    if (connection.source === connection.target) return; // a block can never point at itself
    setEdges((eds) => addEdge({ ...connection, id: `e_${uid()}`, type: "deletable", animated: true },
      eds.filter((e) => !(e.source === connection.source && (e.sourceHandle ?? null) === (connection.sourceHandle ?? null)))));
  }, [setEdges]);

  const addNode = (type: string, position?: { x: number; y: number }) => {
    const spec = specs[type];
    if (!spec) return;
    if (type === "start" && nodes.some((n) => (n.data as any).nodeType === "start")) return;
    const rect = wrapper.current?.getBoundingClientRect();
    const pos = position ?? flow.screenToFlowPosition({ x: (rect?.left ?? 0) + (rect?.width ?? 800) / 2, y: (rect?.top ?? 0) + (rect?.height ?? 600) / 2 });
    const id = uid(type);
    setNodes((ns) => [...ns.map((n) => ({ ...n, selected: false })),
      { id, type: "botNode", position: { x: pos.x - 125, y: pos.y - 40 }, selected: true, data: { ...defaultData(spec, lang), spec, lang } }]);
  };

  const onDrop = (event: DragEvent) => {
    event.preventDefault();
    const type = event.dataTransfer.getData(DND_TYPE);
    if (type) addNode(type, flow.screenToFlowPosition({ x: event.clientX, y: event.clientY }));
  };

  const updateSelected = (patch: Record<string, any>) => {
    if (!selected) return;
    setNodes((ns) => ns.map((n) => (n.id === selected.id ? { ...n, data: { ...n.data, ...patch } } : n)));
  };

  const deleteSelected = () => {
    if (!selected) return;
    setNodes((ns) => ns.filter((n) => n.id !== selected.id));
    setEdges((es) => es.filter((e) => e.source !== selected.id && e.target !== selected.id));
  };

  const duplicateSelected = () => {
    if (!selected || (selected.data as any).nodeType === "start") return;
    const id = uid((selected.data as any).nodeType);
    const data = JSON.parse(JSON.stringify(selected.data));
    setNodes((ns) => [...ns.map((n) => ({ ...n, selected: false })),
      { ...selected, id, selected: true, position: { x: selected.position.x + 40, y: selected.position.y + 60 }, data: { ...data, spec: specs[data.nodeType], lang } }]);
  };

  /** Copy selected blocks (and the links between them) — paste works in any bot, even after reload. */
  const copySelection = () => {
    const chosen = nodes.filter((n) => n.selected && (n.data as any).nodeType !== "start");
    if (!chosen.length) return;
    const ids = new Set(chosen.map((n) => n.id));
    const payload = JSON.stringify({ nodes: toGraph(chosen, []).nodes, edges: edges.filter((e) => ids.has(e.source) && ids.has(e.target)) });
    try { localStorage.setItem(CLIPBOARD, payload); } catch { /* storage unavailable */ }
    toast.success(t("builder.copied", { n: chosen.length }));
  };

  const pasteSelection = () => {
    let clip: any = null;
    try { clip = JSON.parse(localStorage.getItem(CLIPBOARD) || "null"); } catch { clip = null; }
    if (!clip?.nodes?.length) return;
    const map = new Map<string, string>();
    const pasted = clip.nodes.map((n: any) => {
      const id = uid(n.type);
      map.set(n.id, id);
      return { id, type: "botNode", selected: true, position: { x: n.position.x + 80, y: n.position.y + 80 },
        data: { ...n.data, spec: specs[n.data.nodeType], lang } };
    });
    const links = (clip.edges ?? []).map((e: any) => ({ ...e, id: `e_${uid()}`, source: map.get(e.source)!, target: map.get(e.target)!, type: "deletable", animated: true }));
    setNodes((ns) => [...ns.map((n) => ({ ...n, selected: false })), ...pasted]);
    setEdges((es) => [...es, ...links]);
  };

  /** Tidy layout: columns by distance from the start, rows inside each column. */
  const arrange = () => {
    const children = new Map<string, string[]>();
    edges.forEach((e) => children.set(e.source, [...(children.get(e.source) ?? []), e.target]));
    const roots = nodes.filter((n) => ["start", "command"].includes((n.data as any).nodeType)).map((n) => n.id);
    const depth = new Map<string, number>();
    const queue: [string, number][] = (roots.length ? roots : nodes.slice(0, 1).map((n) => n.id)).map((id) => [id, 0]);
    while (queue.length) {
      const [id, d] = queue.shift()!;
      if (depth.has(id)) continue;
      depth.set(id, d);
      (children.get(id) ?? []).forEach((child) => { if (!depth.has(child)) queue.push([child, d + 1]); });
    }
    const maxDepth = Math.max(0, ...depth.values());
    const rows = new Map<number, number>();
    setNodes((ns) => ns.map((n) => {
      const d = depth.get(n.id) ?? maxDepth + 1;
      const row = rows.get(d) ?? 0;
      rows.set(d, row + 1);
      return { ...n, position: { x: 80 + d * 340, y: 80 + row * 230 } };
    }));
    setTimeout(() => flow.fitView({ padding: 0.2, duration: 500 }), 60);
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (target && (["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName) || target.isContentEditable)) return;
      if (!(e.ctrlKey || e.metaKey)) return;
      const key = e.key.toLowerCase();
      if (key === "z" && !e.shiftKey) { e.preventDefault(); undo(); }
      else if (key === "y" || (key === "z" && e.shiftKey)) { e.preventDefault(); redo(); }
      else if (key === "d") { e.preventDefault(); duplicateSelected(); }
      else if (key === "c") copySelection();
      else if (key === "v") { e.preventDefault(); pasteSelection(); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  const validate = async () => {
    setValidating(true);
    try {
      const res = await api.post(`/bots/${botId}/flow/validate/`, { graph: JSON.parse(serialized) });
      setReport(res);
      const bad = new Set((res.errors ?? []).map((e: any) => e.node_id).filter(Boolean));
      setNodes((ns) => ns.map((n) => ({ ...n, data: { ...n.data, hasError: bad.has(n.id) } })));
      if (res.valid) toast.success(t("builder.valid"));
    } catch (e) {
      notifyError(e);
    } finally {
      setValidating(false);
    }
  };

  const applyTemplate = async (slug: string) => {
    if (!(await confirmAction(t("builder.applyTemplate")))) return;
    try {
      await api.post(`/bots/${botId}/flow/apply-template/`, { template: slug, language: lang });
      setShowTemplates(false);
      await load();
    } catch (e) {
      notifyError(e);
    }
  };

  const focusNode = (nodeId: string) => {
    const node = nodes.find((n) => n.id === nodeId);
    if (!node) return;
    setNodes((ns) => ns.map((n) => ({ ...n, selected: n.id === nodeId })));
    flow.setCenter(node.position.x + 125, node.position.y + 60, { zoom: 1.1, duration: 500 });
  };

  const flowCommands = useMemo(
    () => nodes.filter((n) => (n.data as any).nodeType === "command"),
    [nodes],
  );

  const createCommandBlock = () => {
    const clean = newCmd.trim().toLowerCase().replace(/^\/+/, "").replace(/[^a-z0-9_]/g, "");
    if (!clean || !specs.command || !specs.message) return;
    const maxY = nodes.reduce((m, n) => Math.max(m, n.position.y), 60);
    const y = maxY + 210;
    const cmdId = uid("command");
    const msgId = uid("message");
    const cmdNode: Node = {
      id: cmdId, type: "botNode", position: { x: 80, y }, selected: true,
      data: { ...defaultData(specs.command, lang), nodeType: "command", command: clean, spec: specs.command, lang },
    };
    const msgNode: Node = {
      id: msgId, type: "botNode", position: { x: 420, y }, selected: false,
      data: { ...defaultData(specs.message, lang), nodeType: "message", text: newCmdReply.trim() || `/${clean}`, spec: specs.message, lang },
    };
    setNodes((ns) => [...ns.map((n) => ({ ...n, selected: false })), cmdNode, msgNode]);
    setEdges((es) => [...es, { id: `e_${uid()}`, source: cmdId, target: msgId, type: "deletable", animated: true }]);
    setNewCmd("");
    setNewCmdReply("");
    setShowCommands(false);
    setTimeout(() => flow.setCenter(250, y + 40, { zoom: 0.95, duration: 400 }), 80);
  };

  const syncCommandsToTelegram = async () => {
    setSyncingCmds(true);
    try {
      const profile = await api.get(`/bots/${botId}/telegram/profile/`);
      const byCmd = new Map<string, string>((profile.commands ?? []).map((c: any) => [String(c.command).toLowerCase(), String(c.description || "")]));
      flowCommands.forEach((n) => {
        const cmd = String((n.data as any).command || "").toLowerCase().replace(/^\/+/, "");
        if (cmd && !byCmd.has(cmd)) byCmd.set(cmd, String((n.data as any).description || cmd));
      });
      const merged = Array.from(byCmd.entries()).map(([command, description]) => ({ command, description }));
      const res = await api.put(`/bots/${botId}/telegram/profile/`, {
        commands: merged, description: profile.description || "", short_description: profile.short_description || "",
      });
      if (res.sync?.ok === false) toast.warning(t("tgProfile.syncFailed", { error: res.sync.error }));
      else toast.success(res.sync?.ok ? t("tgProfile.synced") : t("tgProfile.savedLater"));
    } catch (e) {
      notifyError(e);
    } finally {
      setSyncingCmds(false);
    }
  };

  const toggleFull = async () => {
    if (!full) {
      setFull(true);
      try {
        await document.documentElement.requestFullscreen?.();
        native.current = !!document.fullscreenElement;
      } catch {
        native.current = false;
      }
    } else {
      setFull(false);
      if (document.fullscreenElement) await document.exitFullscreen().catch(() => undefined);
      native.current = false;
    }
  };

  useEffect(() => {
    const onChange = () => {
      if (!document.fullscreenElement && native.current) {
        native.current = false;
        setFull(false);
      }
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && full && !native.current) setFull(false);
    };
    document.addEventListener("fullscreenchange", onChange);
    window.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("fullscreenchange", onChange);
      window.removeEventListener("keydown", onKey);
    };
  }, [full]);

  useEffect(() => {
    document.body.style.overflow = full ? "hidden" : "";
    return () => {
      document.body.style.overflow = "";
    };
  }, [full]);

  useEffect(() => () => {
    if (document.fullscreenElement) document.exitFullscreen().catch(() => undefined);
  }, []);

  const toggleRail = () => setRail((v) => { writeFlag("bd-builder-rail", !v); return !v; });
  const toggleProps = () => setShowProps((v) => { writeFlag("bd-builder-props", !v); return !v; });

  const statusBadge = {
    saved: <span className="flex items-center gap-1.5 text-emerald-300"><Check className="h-4 w-4" />{t("builder.saved")}</span>,
    saving: <span className="flex items-center gap-1.5 text-slate-300"><Loader2 className="h-4 w-4 animate-spin" />{t("builder.saving")}</span>,
    dirty: <span className="flex items-center gap-1.5 text-amber-200"><Loader2 className="h-4 w-4" />{t("builder.unsaved")}</span>,
    conflict: <span className="flex items-center gap-1.5 text-rose-300"><AlertTriangle className="h-4 w-4" />{t("builder.conflict")}</span>,
  }[status];

  if (!catalog) return <Skeleton className="h-[70vh] rounded-3xl" />;

  const columns = rail
    ? (showProps ? "xl:grid-cols-[64px_minmax(0,1fr)_340px]" : "xl:grid-cols-[64px_minmax(0,1fr)]")
    : (showProps ? "xl:grid-cols-[224px_minmax(0,1fr)_340px]" : "xl:grid-cols-[224px_minmax(0,1fr)]");
  const iconBtn = "grid h-8 w-8 place-items-center rounded-xl text-slate-300 transition hover:bg-white/10 hover:text-white";

  return (
    <div className={cn(full ? "fixed inset-0 z-[60] flex flex-col gap-3 bg-ink-950/95 p-3 backdrop-blur-xl" : "flex flex-col")}>
      {full && (
        <div className="glass-strong flex items-center gap-3 rounded-2xl px-4 py-2.5">
          <span className="grid h-8 w-8 place-items-center rounded-xl bg-gradient-to-br from-brand-500 to-aqua-500 text-white"><Sparkles className="h-4 w-4" /></span>
          <div className="min-w-0">
            <div className="truncate text-sm font-semibold text-white">{bot?.name}</div>
            <div className="text-[11px]">{statusBadge}</div>
          </div>
          <button className="btn-glass btn-sm ml-auto" onClick={toggleFull}><Shrink className="h-3.5 w-3.5" />{t("builder.exitFullscreen")}</button>
        </div>
      )}
      <div className={cn("grid min-h-0 gap-3", columns, full ? "flex-1" : "xl:h-[calc(100vh-232px)] xl:min-h-[620px]")}>
        <aside className={cn("glass overflow-y-auto", rail ? "p-2" : "p-3", "max-h-[40vh] xl:h-full xl:max-h-none")}>
          <div className={cn("mb-3 flex items-center", rail ? "justify-center" : "justify-between px-1")}>
            {!rail && <span className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-500">{t("builder.blocks")}</span>}
            <button className={iconBtn} title={t("builder.togglePalette")} onClick={toggleRail}>
              {rail ? <PanelLeftOpen className="h-4 w-4" /> : <PanelLeftClose className="h-4 w-4" />}
            </button>
          </div>
          {!rail && (
            <div className="relative mb-3">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-500" />
              <input className="input input-sm pl-8 text-xs" value={blockQuery} onChange={(e) => setBlockQuery(e.target.value)} placeholder={t("builder.searchBlocks")} />
            </div>
          )}
          {catalog.categories.map((cat: any) => {
            const q = blockQuery.trim().toLowerCase();
            const items = catalog.nodes.filter((n: any) => n.category === cat.code && n.type !== "start"
              && (!q || n.label.toLowerCase().includes(q) || n.type.toLowerCase().includes(q) || (n.description || "").toLowerCase().includes(q)));
            if (!items.length) return null;
            return (
              <div key={cat.code} className={rail ? "mb-2 border-b border-white/[0.06] pb-2 last:border-0" : "mb-4"}>
                {!rail && <div className="mb-1.5 px-1 text-[11px] font-medium text-slate-500">{cat.label}</div>}
                <div className={rail ? "flex flex-col items-center gap-1.5" : "space-y-1"}>
                  {items.map((spec: any) => {
                    const Icon = NODE_ICONS[spec.icon];
                    return (
                      <button key={spec.type} draggable onDragStart={(e) => e.dataTransfer.setData(DND_TYPE, spec.type)}
                        onClick={() => addNode(spec.type)} title={`${spec.label} — ${spec.description}`}
                        className={cn("flex cursor-grab items-center rounded-xl border border-transparent text-left text-sm text-slate-200 transition hover:border-white/10 hover:bg-white/[0.06] active:cursor-grabbing",
                          rail ? "justify-center p-1.5" : "w-full gap-2.5 px-2 py-2")}>
                        <span className="grid h-7 w-7 shrink-0 place-items-center rounded-lg text-white shadow-sm" style={{ background: spec.color }}>
                          {Icon && <Icon className="h-3.5 w-3.5" />}
                        </span>
                        {!rail && <span className="truncate">{spec.label}</span>}
                      </button>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </aside>

        <div ref={wrapper} className="glass relative h-[70vh] min-h-[480px] overflow-hidden xl:h-full xl:min-h-0"
          onDragOver={(e) => { e.preventDefault(); e.dataTransfer.dropEffect = "move"; }} onDrop={onDrop}>
          <div className="absolute inset-x-3 top-3 z-10 flex flex-wrap items-center gap-2">
            {!full && (
              <div className="glass-strong flex items-center gap-3 rounded-2xl px-3 py-2 text-xs">
                {statusBadge}
                <span className="hidden text-slate-500 sm:inline">· {t("builder.blocksCount", { n: nodes.length })}</span>
              </div>
            )}
            <div className="ml-auto flex flex-wrap justify-end gap-2">
              <button className="btn-glass btn-sm text-sky-300" onClick={() => setShowCommands(true)}>
                <Terminal className="h-3.5 w-3.5" />{t("builder.commandsBtn", { n: flowCommands.length })}
              </button>
              <Link to={`/ai/agent?bot=${botId}`} className="btn-glass btn-sm text-brand-200"><Sparkles className="h-3.5 w-3.5" />{t("builder.askAgent")}</Link>
              <div className="glass-strong flex items-center gap-0.5 rounded-2xl p-1">
                <button className={iconBtn} title={`${t("builder.undo")} (Ctrl+Z)`} disabled={!canUndo} onClick={undo}><Undo2 className={cn("h-4 w-4", !canUndo && "opacity-30")} /></button>
                <button className={iconBtn} title={`${t("builder.redo")} (Ctrl+Y)`} disabled={!canRedo} onClick={redo}><Redo2 className={cn("h-4 w-4", !canRedo && "opacity-30")} /></button>
                <button className={iconBtn} title={t("builder.arrange")} onClick={arrange}><Wand className="h-4 w-4" /></button>
              </div>
              <button className="btn-glass btn-sm" onClick={() => setShowTemplates(true)}><LayoutTemplate className="h-3.5 w-3.5" />{t("builder.templates")}</button>
              <button className="btn-glass btn-sm" onClick={validate} disabled={validating}>
                {validating ? <Spinner className="h-3.5 w-3.5" /> : <ShieldCheck className="h-3.5 w-3.5" />}{t("builder.validate")}
              </button>
              <Link to={`/bots/${botId}/playground`} className="btn-primary btn-sm"><FlaskConical className="h-3.5 w-3.5" />{t("bot.playground")}</Link>
              <div className="glass-strong flex items-center gap-0.5 rounded-2xl p-1">
                <button className={iconBtn} title={t("builder.toggleProps")} onClick={toggleProps}>
                  {showProps ? <PanelRightClose className="h-4 w-4" /> : <PanelRightOpen className="h-4 w-4" />}
                </button>
                <button className={iconBtn} title={full ? t("builder.exitFullscreen") : t("builder.fullscreen")} onClick={toggleFull}>
                  {full ? <Shrink className="h-4 w-4" /> : <Expand className="h-4 w-4" />}
                </button>
              </div>
            </div>
          </div>
          <ReactFlow nodes={nodes} edges={edges} onNodesChange={onNodesChange} onEdgesChange={onEdgesChange} onConnect={onConnect}
            onNodeDoubleClick={() => { if (!showProps) toggleProps(); }}
            nodeTypes={nodeTypes} edgeTypes={edgeTypes} proOptions={{ hideAttribution: true }} deleteKeyCode={["Delete", "Backspace"]}
            isValidConnection={(c) => c.source !== c.target} edgesReconnectable
            onReconnect={(oldEdge, connection) => setEdges((es) => reconnectEdge(oldEdge, connection, es))}
            defaultEdgeOptions={{ type: "deletable", animated: true }} minZoom={0.2} maxZoom={1.8} colorMode="dark">
            <Background variant={BackgroundVariant.Dots} gap={22} size={1.4} color="rgba(255,255,255,.13)" />
            <Controls showInteractive={false} position="bottom-left" />
            <MiniMap pannable zoomable position="bottom-right" nodeColor={(n: any) => n.data?.spec?.color || "#7c6cff"}
              maskColor="rgba(5,4,15,.7)" style={{ width: 150, height: 100 }} />
          </ReactFlow>
          <button className="btn-glass btn-sm absolute bottom-3 left-14 z-10" onClick={() => flow.fitView({ padding: 0.2, duration: 400 })}>
            <Maximize className="h-3.5 w-3.5" />{t("builder.fit")}
          </button>
        </div>

        {showProps && (
          <aside className="glass max-h-[60vh] overflow-y-auto p-5 xl:h-full xl:max-h-none">
            <div className="mb-4 flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-500">{t("builder.properties")}</span>
              <button className={iconBtn} title={t("builder.toggleProps")} onClick={toggleProps}><PanelRightClose className="h-4 w-4" /></button>
            </div>
            {report && (
              <div className="mb-5 rounded-2xl border border-white/10 bg-white/[0.04] p-3">
                <div className={cn("mb-2 flex items-center gap-2 text-sm font-semibold", report.valid ? "text-emerald-300" : "text-rose-300")}>
                  {report.valid ? <CheckCircle2 className="h-4 w-4" /> : <AlertTriangle className="h-4 w-4" />}
                  {report.valid ? t("builder.valid") : t("builder.issues", { e: report.errors.length, w: report.warnings.length })}
                </div>
                <div className="max-h-48 space-y-1 overflow-y-auto">
                  {[...report.errors.map((x: any) => ({ ...x, level: "error" })), ...report.warnings.map((x: any) => ({ ...x, level: "warning" }))].map((issue: any, i: number) => (
                    <button key={i} onClick={() => issue.node_id && focusNode(issue.node_id)}
                      className={cn("block w-full rounded-xl px-2.5 py-1.5 text-left text-xs transition hover:bg-white/[0.06]",
                        issue.level === "error" ? "text-rose-200" : "text-amber-200")}>
                      {issue.level === "error" ? "⛔" : "⚠️"} {issue.message}
                    </button>
                  ))}
                </div>
              </div>
            )}
            {selected ? (
              <PropertiesPanel key={selected.id} node={selected} spec={specs[(selected.data as any).nodeType]}
                sequences={sequencesPage?.results ?? []} onChange={updateSelected} onDelete={deleteSelected}
                onRemoveHandle={(handle) => setEdges((es) => es.filter((e) => !(e.source === selected.id && e.sourceHandle === handle)))} />
            ) : (
              <div className="flex flex-col items-center px-2 py-10 text-center text-sm text-slate-400">
                <MousePointerClick className="mb-3 h-8 w-8 text-slate-500" />
                {t("builder.noSelection")}
                <p className="mt-4 text-xs text-slate-500">{t("builder.help")}</p>
              </div>
            )}
          </aside>
        )}
      </div>

      <Modal open={showTemplates} onClose={() => setShowTemplates(false)} title={t("builder.templates")} wide>
        <div className="grid gap-3 sm:grid-cols-2">
          {(templates ?? []).map((tpl: any) => (
            <button key={tpl.slug} className="rounded-2xl border border-white/10 bg-white/[0.03] p-4 text-left transition hover:border-brand-400/40 hover:bg-white/[0.06]"
              onClick={() => applyTemplate(tpl.slug)}>
              <div className="font-semibold text-white">{tpl.name}</div>
              <div className="mt-1 text-sm text-slate-400">{tpl.description}</div>
            </button>
          ))}
        </div>
      </Modal>

      <Modal open={showCommands} onClose={() => setShowCommands(false)} title={t("builder.commandsTitle")} wide>
        <div className="space-y-5">
          <p className="text-sm text-slate-400">{t("builder.commandsSubtitle")}</p>

          <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-4">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-400">{t("builder.addCommandBlock")}</span>
              <span className="text-xs text-slate-500">{t("builder.quickPresets")}</span>
            </div>
            <div className="mb-3 flex flex-wrap gap-1.5">
              {["price", "help", "book", "menu", "contacts", "faq"].map((preset) => (
                <button key={preset} type="button" onClick={() => setNewCmd(preset)}
                  className="rounded-lg border border-white/10 bg-white/[0.05] px-2.5 py-1 font-mono text-xs text-sky-300 hover:border-sky-400/40 hover:bg-sky-500/10">
                  /{preset}
                </button>
              ))}
            </div>
            <div className="grid gap-3 sm:grid-cols-[170px_1fr]">
              <div>
                <label className="field-label">{t("builder.commandName")}</label>
                <div className="relative">
                  <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 font-mono text-sm text-sky-300">/</span>
                  <input className="input input-sm pl-6 font-mono" value={newCmd} maxLength={32}
                    placeholder={t("builder.commandNamePlaceholder")}
                    onChange={(e) => setNewCmd(e.target.value.toLowerCase().replace(/[^a-z0-9_]/g, ""))} />
                </div>
              </div>
              <div>
                <label className="field-label">{t("builder.commandReply")}</label>
                <input className="input input-sm" value={newCmdReply}
                  placeholder={t("builder.commandReplyPlaceholder")}
                  onChange={(e) => setNewCmdReply(e.target.value)} />
              </div>
            </div>
            <button type="button" className="btn-primary btn-sm mt-3" disabled={!newCmd.trim()} onClick={createCommandBlock}>
              <Plus className="h-3.5 w-3.5" />{t("builder.createCommand")}
            </button>
          </div>

          <div>
            <div className="mb-2 flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-400">{t("builder.commandsBtn", { n: flowCommands.length })}</span>
              <button type="button" className="btn-glass btn-sm text-sky-300" disabled={syncingCmds} onClick={syncCommandsToTelegram}>
                {syncingCmds ? <Spinner className="h-3.5 w-3.5" /> : <Terminal className="h-3.5 w-3.5" />}{t("builder.syncTelegram")}
              </button>
            </div>
            {flowCommands.length === 0 ? (
              <p className="rounded-2xl border border-dashed border-white/10 p-4 text-center text-sm text-slate-500">{t("builder.noCommandsInFlow")}</p>
            ) : (
              <div className="grid gap-2 sm:grid-cols-2">
                {flowCommands.map((cnNode) => {
                  const cmd = String((cnNode.data as any).command || "command").replace(/^\/+/, "");
                  return (
                    <button key={cnNode.id} type="button" onClick={() => { setShowCommands(false); focusNode(cnNode.id); if (!showProps) toggleProps(); }}
                      className="flex items-center justify-between rounded-xl border border-white/10 bg-white/[0.04] px-3 py-2.5 text-left transition hover:border-sky-400/40 hover:bg-white/[0.08]">
                      <span className="font-mono text-sm font-semibold text-sky-300">/{cmd}</span>
                      <span className="rounded-lg bg-emerald-500/15 px-2 py-0.5 text-[11px] text-emerald-300">{t("builder.commandWired")}</span>
                    </button>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      </Modal>
    </div>
  );
}

export default function Builder() {
  const { botId = "" } = useParams();
  return (
    <ReactFlowProvider>
      <Canvas botId={botId} />
    </ReactFlowProvider>
  );
}
