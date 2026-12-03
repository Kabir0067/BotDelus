import { useSession } from "./store";

const ROOT = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");
export const API_BASE = `${ROOT}/api/v1`;
export const BACKEND_ROOT = ROOT || window.location.origin;

export class ApiError extends Error {
  status: number;
  code: string;
  fields: Record<string, string[]> | null;
  data: any;

  constructor(status: number, data: any) {
    const err = data?.error ?? {};
    super(err.message || `HTTP ${status}`);
    this.status = status;
    this.code = err.code || "error";
    this.fields = err.fields || null;
    this.data = err;
  }
}

type Query = Record<string, string | number | boolean | undefined | null>;

interface Options {
  body?: unknown;
  form?: FormData;
  query?: Query;
  auth?: boolean;
  signal?: AbortSignal;
}

let refreshing: Promise<boolean> | null = null;

async function refreshTokens(): Promise<boolean> {
  const { refresh, setTokens, logout } = useSession.getState();
  if (!refresh) return false;
  refreshing ??= (async () => {
    try {
      const res = await fetch(`${API_BASE}/auth/token/refresh/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh }),
      });
      if (!res.ok) {
        logout();
        return false;
      }
      const data = await res.json();
      setTokens(data.access, data.refresh);
      return true;
    } catch {
      return false;
    } finally {
      setTimeout(() => (refreshing = null), 0);
    }
  })();
  return refreshing;
}

function buildUrl(path: string, query?: Query) {
  const url = path.startsWith("http") ? path : `${API_BASE}${path}`;
  if (!query) return url;
  const params = new URLSearchParams();
  Object.entries(query).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") params.set(k, String(v));
  });
  const qs = params.toString();
  return qs ? `${url}${url.includes("?") ? "&" : "?"}${qs}` : url;
}

function headers(auth: boolean, json: boolean): Record<string, string> {
  const { access, workspaceId, lang } = useSession.getState();
  const h: Record<string, string> = { "Accept-Language": lang, Accept: "application/json" };
  if (json) h["Content-Type"] = "application/json";
  if (auth && access) h.Authorization = `Bearer ${access}`;
  if (auth && workspaceId) h["X-Workspace-Id"] = workspaceId;
  return h;
}

export async function request<T = any>(method: string, path: string, opts: Options = {}, retried = false): Promise<T> {
  const auth = opts.auth !== false;
  const res = await fetch(buildUrl(path, opts.query), {
    method,
    headers: headers(auth, !opts.form && opts.body !== undefined),
    body: opts.form ?? (opts.body !== undefined ? JSON.stringify(opts.body) : undefined),
    signal: opts.signal,
  });
  if (res.status === 401 && auth && !retried && useSession.getState().refresh) {
    if (await refreshTokens()) return request<T>(method, path, opts, true);
  }
  const type = res.headers.get("content-type") || "";
  const data = type.includes("json") ? await res.json().catch(() => ({})) : await res.text();
  if (!res.ok) {
    if (res.status === 404 && typeof data === "object" && data?.error?.code === "workspace.not_found") {
      useSession.getState().setWorkspace(null);
    }
    throw new ApiError(res.status, data);
  }
  return data as T;
}

export const api = {
  get: <T = any>(path: string, query?: Query, auth = true) => request<T>("GET", path, { query, auth }),
  post: <T = any>(path: string, body?: unknown, auth = true) => request<T>("POST", path, { body: body ?? {}, auth }),
  put: <T = any>(path: string, body?: unknown) => request<T>("PUT", path, { body }),
  patch: <T = any>(path: string, body?: unknown) => request<T>("PATCH", path, { body }),
  del: <T = any>(path: string, body?: unknown) => request<T>("DELETE", path, { body }),
  upload: <T = any>(path: string, form: FormData, auth = true) => request<T>("POST", path, { form, auth }),
};

/** Download an authenticated file (CSV export, receipts, attachments). */
export async function download(path: string, filename: string, query?: Query) {
  const run = () => fetch(buildUrl(path, query), { headers: headers(true, false) });
  let res = await run();
  if (res.status === 401 && (await refreshTokens())) res = await run();
  if (!res.ok) throw new ApiError(res.status, await res.json().catch(() => ({})));
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = Object.assign(document.createElement("a"), { href: url, download: filename });
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

/** Server-Sent Events over POST (AI assistant streaming). */
export async function stream(path: string, body: unknown, onEvent: (event: string, data: any) => void, signal?: AbortSignal) {
  const run = () =>
    fetch(buildUrl(path), {
      method: "POST",
      headers: { ...headers(true, true), Accept: "text/event-stream" },
      body: JSON.stringify(body),
      signal,
    });
  let res = await run();
  if (res.status === 401 && (await refreshTokens())) res = await run();
  if (!res.ok || !res.body) throw new ApiError(res.status, await res.json().catch(() => ({})));
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let index;
    while ((index = buffer.indexOf("\n\n")) !== -1) {
      const chunk = buffer.slice(0, index);
      buffer = buffer.slice(index + 2);
      let event = "message";
      let data = "";
      for (const line of chunk.split("\n")) {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        else if (line.startsWith("data:")) data += line.slice(5).trim();
      }
      try {
        onEvent(event, data ? JSON.parse(data) : {});
      } catch {
        onEvent(event, data);
      }
    }
  }
}

export interface Paginated<T> {
  count: number;
  page: number;
  pages: number;
  results: T[];
}
