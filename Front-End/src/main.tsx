import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { Toaster } from "sonner";
import App from "./App";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { ApiError } from "./lib/api";
import { captureReferral } from "./lib/referral";
import { useSession } from "./lib/store";
import "./index.css";

document.documentElement.lang = useSession.getState().lang;
captureReferral();

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      refetchOnWindowFocus: false,
      retry: (count, error) => !(error instanceof ApiError && error.status < 500) && count < 2,
    },
  },
});

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <ErrorBoundary full><App /></ErrorBoundary>
        <Toaster theme="dark" position="top-center" richColors closeButton duration={3500} visibleToasts={3} offset={20} gap={10}
          toastOptions={{ className: "!rounded-2xl !border-white/10 !bg-ink-900/90 !backdrop-blur-xl !shadow-2xl" }} />
      </BrowserRouter>
    </QueryClientProvider>
  </React.StrictMode>,
);
