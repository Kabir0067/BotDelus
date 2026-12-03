import { BaseEdge, EdgeLabelRenderer, type EdgeProps, getSmoothStepPath, useReactFlow } from "@xyflow/react";
import { Scissors } from "lucide-react";
import { useT } from "@/lib/i18n";
import { cn } from "@/lib/utils";

/** A connection with a one-click "cut" button in the middle — no need to know about the Delete key. */
export function DeletableEdge({
  id, sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition, markerEnd, style, selected,
}: EdgeProps) {
  const t = useT();
  const { setEdges } = useReactFlow();
  const [path, labelX, labelY] = getSmoothStepPath({ sourceX, sourceY, sourcePosition, targetX, targetY, targetPosition, borderRadius: 16 });
  return (
    <>
      <BaseEdge id={id} path={path} markerEnd={markerEnd}
        style={{ ...style, strokeWidth: selected ? 3 : 2, stroke: selected ? "#c4b5fd" : "rgba(167,139,250,.75)" }} />
      <EdgeLabelRenderer>
        <button type="button" title={t("builder.disconnect")} aria-label={t("builder.disconnect")}
          onClick={(e) => { e.stopPropagation(); setEdges((edges) => edges.filter((edge) => edge.id !== id)); }}
          className={cn("nodrag nopan absolute grid place-items-center rounded-full border text-white shadow-lg transition hover:scale-110 hover:border-rose-300 hover:bg-rose-500",
            selected ? "h-7 w-7 border-rose-300/80 bg-rose-500/90" : "h-5 w-5 border-white/20 bg-[#221d48]/90 opacity-70 hover:opacity-100")}
          style={{ transform: `translate(-50%, -50%) translate(${labelX}px, ${labelY}px)`, pointerEvents: "all" }}>
          <Scissors className={selected ? "h-3.5 w-3.5" : "h-2.5 w-2.5"} />
        </button>
      </EdgeLabelRenderer>
    </>
  );
}
