import { create } from "zustand";
import { persist } from "zustand/middleware";

export type Lang = "ru" | "en" | "tg";

export interface User {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  full_name: string;
  avatar_url: string;
  language: Lang;
  timezone: string;
  email_verified: boolean;
  has_password: boolean;
  google_connected: boolean;
  is_staff: boolean;
  onboarding_completed: boolean;
}

export interface AuthPayload {
  user: User;
  tokens: { access: string; refresh: string };
  workspace?: { id: string; name: string; slug: string };
  is_new_user?: boolean;
}

const CIS = ["ru", "uk", "be", "kk", "ky", "uz", "az", "hy", "tk"];

function detectLang(): Lang {
  const code = (navigator.language || "en").slice(0, 2).toLowerCase();
  if (code === "tg" || code === "tj") return "tg";
  return CIS.includes(code) ? "ru" : "en";
}

interface SessionState {
  access: string | null;
  refresh: string | null;
  user: User | null;
  workspaceId: string | null;
  lang: Lang;
  setSession: (payload: AuthPayload) => void;
  setTokens: (access: string, refresh?: string) => void;
  setUser: (user: User) => void;
  setWorkspace: (id: string | null) => void;
  setLang: (lang: Lang) => void;
  logout: () => void;
}

// The product was renamed: carry the saved login over from the old storage key so nobody is signed out.
try {
  const legacy = localStorage.getItem("botgrid-session");
  if (legacy && !localStorage.getItem("botdelus-session")) localStorage.setItem("botdelus-session", legacy);
  if (legacy) localStorage.removeItem("botgrid-session");
} catch {
  /* storage unavailable */
}

export const useSession = create<SessionState>()(
  persist(
    (set) => ({
      access: null,
      refresh: null,
      user: null,
      workspaceId: null,
      lang: detectLang(),
      setSession: (payload) =>
        set((state) => ({
          access: payload.tokens.access,
          refresh: payload.tokens.refresh,
          user: payload.user,
          workspaceId: payload.workspace?.id ?? state.workspaceId,
        })),
      setTokens: (access, refresh) => set((state) => ({ access, refresh: refresh ?? state.refresh })),
      setUser: (user) => set({ user }),
      setWorkspace: (workspaceId) => set({ workspaceId }),
      setLang: (lang) => {
        document.documentElement.lang = lang;
        set({ lang });
      },
      logout: () => set({ access: null, refresh: null, user: null, workspaceId: null }),
    }),
    { name: "botdelus-session" },
  ),
);

export const isAuthed = () => Boolean(useSession.getState().access);
