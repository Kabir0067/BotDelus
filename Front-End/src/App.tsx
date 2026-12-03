import { lazy, type ReactNode, Suspense } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import AppLayout from "@/components/layout/AppLayout";
import { AuroraBackground, ConfirmHost, Spinner } from "@/components/ui";
import { useSession } from "@/lib/store";

const Landing = lazy(() => import("@/pages/Landing"));
const Login = lazy(() => import("@/pages/auth/Login"));
const Register = lazy(() => import("@/pages/auth/Register"));
const Verify = lazy(() => import("@/pages/auth/Verify"));
const Forgot = lazy(() => import("@/pages/auth/Forgot"));
const GoogleCallback = lazy(() => import("@/pages/auth/GoogleCallback"));
const Invitation = lazy(() => import("@/pages/auth/Invitation"));
const Dashboard = lazy(() => import("@/pages/Dashboard"));
const BotsList = lazy(() => import("@/pages/bots/BotsList"));
const CreateBot = lazy(() => import("@/pages/bots/CreateBot"));
const BotLayout = lazy(() => import("@/pages/bots/BotLayout"));
const BotOverview = lazy(() => import("@/pages/bots/BotOverview"));
const Builder = lazy(() => import("@/pages/bots/Builder"));
const Playground = lazy(() => import("@/pages/bots/Playground"));
const Knowledge = lazy(() => import("@/pages/bots/Knowledge"));
const Channels = lazy(() => import("@/pages/bots/Channels"));
const AISettings = lazy(() => import("@/pages/bots/AISettings"));
const Inbox = lazy(() => import("@/pages/bots/Inbox"));
const Audience = lazy(() => import("@/pages/bots/Audience"));
const Broadcasts = lazy(() => import("@/pages/bots/Broadcasts"));
const Automations = lazy(() => import("@/pages/bots/Automations"));
const BotAnalytics = lazy(() => import("@/pages/bots/BotAnalytics"));
const BotSettings = lazy(() => import("@/pages/bots/BotSettings"));
const Agent = lazy(() => import("@/pages/ai/Agent"));
const Assistant = lazy(() => import("@/pages/ai/Assistant"));
const Ideas = lazy(() => import("@/pages/ai/Ideas"));
const Tools = lazy(() => import("@/pages/ai/Tools"));
const Academy = lazy(() => import("@/pages/Academy"));
const Lesson = lazy(() => import("@/pages/Lesson"));
const Integrations = lazy(() => import("@/pages/Integrations"));
const Billing = lazy(() => import("@/pages/Billing"));
const Team = lazy(() => import("@/pages/Team"));
const Settings = lazy(() => import("@/pages/Settings"));
const NotFound = lazy(() => import("@/pages/NotFound"));
const Legal = lazy(() => import("@/pages/Legal"));
const Wallet = lazy(() => import("@/pages/Wallet"));
const Guides = lazy(() => import("@/pages/Guides"));
const Staff = lazy(() => import("@/pages/Staff"));

function Loading() {
  return (
    <div className="grid min-h-[60vh] place-items-center text-brand-300">
      <Spinner className="h-8 w-8" />
    </div>
  );
}

function RequireAuth({ children }: { children: ReactNode }) {
  const access = useSession((s) => s.access);
  const location = useLocation();
  if (!access) return <Navigate to={`/auth/login?next=${encodeURIComponent(location.pathname + location.search)}`} replace />;
  return <>{children}</>;
}

function GuestOnly({ children }: { children: ReactNode }) {
  const access = useSession((s) => s.access);
  return access ? <Navigate to="/dashboard" replace /> : <>{children}</>;
}

export default function App() {
  return (
    <>
      <AuroraBackground />
      <ConfirmHost />
      <Suspense fallback={<Loading />}>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/auth/login" element={<GuestOnly><Login /></GuestOnly>} />
          <Route path="/auth/register" element={<GuestOnly><Register /></GuestOnly>} />
          <Route path="/auth/verify" element={<Verify />} />
          <Route path="/auth/forgot-password" element={<Forgot />} />
          <Route path="/auth/google/callback" element={<GoogleCallback />} />
          <Route path="/invitations/:token" element={<Invitation />} />
          <Route path="/legal/:doc" element={<Legal />} />
          <Route element={<RequireAuth><AppLayout /></RequireAuth>}>
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/bots" element={<BotsList />} />
            <Route path="/bots/new" element={<CreateBot />} />
            <Route path="/bots/:botId" element={<BotLayout />}>
              <Route index element={<BotOverview />} />
              <Route path="builder" element={<Builder />} />
              <Route path="playground" element={<Playground />} />
              <Route path="knowledge" element={<Knowledge />} />
              <Route path="channels" element={<Channels />} />
              <Route path="ai" element={<AISettings />} />
              <Route path="inbox" element={<Inbox />} />
              <Route path="audience" element={<Audience />} />
              <Route path="leads" element={<Navigate to="../audience?tab=leads" replace />} />
              <Route path="broadcasts" element={<Broadcasts />} />
              <Route path="automations" element={<Automations />} />
              <Route path="analytics" element={<BotAnalytics />} />
              <Route path="settings" element={<BotSettings />} />
            </Route>
            <Route path="/ai/agent" element={<Agent />} />
            <Route path="/ai/assistant" element={<Assistant />} />
            <Route path="/ai/ideas" element={<Ideas />} />
            <Route path="/ai/tools" element={<Tools />} />
            <Route path="/academy" element={<Academy />} />
            <Route path="/academy/lessons/:lessonId" element={<Lesson />} />
            <Route path="/integrations" element={<Integrations />} />
            <Route path="/billing" element={<Billing />} />
            <Route path="/wallet" element={<Wallet />} />
            <Route path="/guides" element={<Guides />} />
            <Route path="/team" element={<Team />} />
            <Route path="/settings" element={<Settings />} />
            <Route path="/staff" element={<Staff />} />
          </Route>
          <Route path="/help" element={<Navigate to="/academy" replace />} />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </Suspense>
    </>
  );
}
