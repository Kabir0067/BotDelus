import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, ApiError } from "./api";
import { translate } from "./i18n";
import { useSession } from "./store";

export function errorMessage(error: unknown): string {
  const lang = useSession.getState().lang;
  if (error instanceof ApiError) return error.message;
  if (error instanceof TypeError) return translate(lang, "common.networkError");
  return translate(lang, "common.error");
}

export function notifyError(error: unknown) {
  toast.error(errorMessage(error));
}

export function fieldErrors(error: unknown): Record<string, string[]> {
  return error instanceof ApiError && error.fields ? error.fields : {};
}

export function useDebounced<T>(value: T, delay = 400): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const id = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(id);
  }, [value, delay]);
  return debounced;
}

export function useSubscription() {
  const workspaceId = useSession((s) => s.workspaceId);
  return useQuery({ queryKey: ["subscription", workspaceId], queryFn: () => api.get("/billing/subscription/"), staleTime: 60_000 });
}

export function useBot(botId?: string) {
  return useQuery({ queryKey: ["bot", botId], queryFn: () => api.get(`/bots/${botId}/`), enabled: !!botId });
}
