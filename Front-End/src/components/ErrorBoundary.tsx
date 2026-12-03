import { AlertTriangle, Home, RotateCcw } from "lucide-react";
import { Component, type ErrorInfo, type ReactNode } from "react";
import { useT } from "@/lib/i18n";

const RELOAD_FLAG = "bg-chunk-reload";

function isChunkError(error: Error) {
  return /dynamically imported module|Loading chunk|Importing a module script failed|error loading dynamically/i.test(error?.message || "");
}

function Fallback({ error, onRetry, full }: { error: Error; onRetry: () => void; full?: boolean }) {
  const t = useT();
  return (
    <div className={full ? "flex min-h-screen items-center justify-center p-6" : "flex min-h-[50vh] items-center justify-center p-4"}>
      <div className="glass-strong glass-shine w-full max-w-md p-8 text-center">
        <div className="mx-auto mb-4 grid h-14 w-14 place-items-center rounded-2xl bg-gradient-to-br from-amber-400/30 to-rose-500/20 text-amber-200 ring-1 ring-white/10">
          <AlertTriangle className="h-7 w-7" />
        </div>
        <h2 className="text-xl font-bold text-white">{t("errors.title")}</h2>
        <p className="mt-2 text-sm text-slate-400">{t("errors.text")}</p>
        {import.meta.env.DEV && <pre className="mt-4 max-h-32 overflow-auto rounded-xl bg-black/40 p-3 text-left text-[11px] text-rose-200">{error.message}</pre>}
        <div className="mt-6 flex flex-wrap justify-center gap-2">
          <button className="btn-primary" onClick={onRetry}><RotateCcw className="h-4 w-4" />{t("errors.retry")}</button>
          <a className="btn-glass" href="/dashboard"><Home className="h-4 w-4" />{t("errors.home")}</a>
        </div>
      </div>
    </div>
  );
}

/** Catches render errors so a single broken widget never turns the app into a blank page. */
export class ErrorBoundary extends Component<{ children: ReactNode; full?: boolean; resetKey?: string }, { error: Error | null }> {
  state: { error: Error | null } = { error: null };

  static getDerivedStateFromError(error: Error) {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    // After a redeploy old lazy chunks disappear: reload once to fetch the new build.
    if (isChunkError(error)) {
      try {
        const last = Number(sessionStorage.getItem(RELOAD_FLAG) || 0);
        if (Date.now() - last > 60_000) { // at most one automatic reload per minute — never a reload loop
          sessionStorage.setItem(RELOAD_FLAG, String(Date.now()));
          window.location.reload();
          return;
        }
      } catch {
        /* storage unavailable */
      }
    }
    console.error("UI error:", error, info.componentStack);
  }

  componentDidUpdate(prev: { resetKey?: string }) {
    if (this.state.error && prev.resetKey !== this.props.resetKey) this.setState({ error: null });
  }

  render() {
    if (this.state.error) {
      return <Fallback error={this.state.error} full={this.props.full} onRetry={() => this.setState({ error: null })} />;
    }
    return this.props.children;
  }
}
