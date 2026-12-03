import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { TelegramProfile } from "@/components/TelegramProfile";
import { LanguageSwitcher } from "@/components/ui";
import { guide } from "@/lib/guides";
import { pick, plural, translate } from "@/lib/i18n";
import { useSession } from "@/lib/store";
import { localeTag } from "@/lib/utils";
import en from "@/locales/en";
import ru from "@/locales/ru";
import tg from "@/locales/tg";
import Staff from "@/pages/Staff";

vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<any>("@/lib/api");
  return {
    ...actual,
    api: {
      ...actual.api,
      get: vi.fn(async (url: string) => {
        if (url.includes("/telegram/profile/")) {
          return {
            commands: [{ command: "start", description: "Start bot" }],
            suggested: [{ command: "menu", description: "Main menu" }],
            description: "Welcome!",
            short_description: "Bot",
          };
        }
        if (url.includes("/staff/stats/")) {
          return { users: { total: 12 }, bots: { active: 4, total: 7 }, messages_24h: 120, ai_24h: { requests: 35, failed: 0 } };
        }
        if (url.includes("/staff/ai/health/")) {
          return { providers: [{ provider: "groq", configured: true, keys: 1, keys_cooling_down: 0 }], fallback_order: [] };
        }
        return { results: [], count: 0 };
      }),
      put: vi.fn(async () => ({ sync: { ok: true } })),
      post: vi.fn(async () => ({ ok: true })),
    },
  };
});

function withProviders(ui: React.ReactNode) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>{ui}</MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("Trilingual i18n (en / ru / tg)", () => {
  it("resolves translations cleanly across all 3 languages with identical key coverage", () => {
    expect(translate("tg", "nav.bots")).toBe("Ботҳои ман");
    expect(translate("ru", "nav.bots")).toBe("Мои боты");
    expect(translate("en", "nav.bots")).toBe("My bots");
    expect(translate("tg", "nav.trialDays", { n: 7 })).toContain("7");
    expect(localeTag("tg")).toBe("tg-TJ");
    expect(pick({ en: "Hello", ru: "Привет", tg: "Салом" }, "tg")).toBe("Салом");
    expect(plural("tg", 5, "bots")).toBe("бот");
    expect(plural("ru", 3, "bots")).toBe("бота");
    expect(Object.keys(tg)).toEqual(Object.keys(en));
    expect(Object.keys(ru)).toEqual(Object.keys(en));
  });

  it("provides full Tajik guide instructions", () => {
    const g = guide("telegram_token", "tg");
    expect(g?.title).toContain("Telegram-бот");
    expect(g?.steps.length).toBeGreaterThanOrEqual(4);
  });

  it("updates store language and switcher UI across Tajik, Russian, and English", () => {
    useSession.setState({ lang: "en" });
    withProviders(<LanguageSwitcher />);
    fireEvent.click(screen.getByText("English"));
    fireEvent.click(screen.getByText(/Тоҷикӣ/));
    expect(useSession.getState().lang).toBe("tg");
    useSession.getState().setLang("ru");
    expect(useSession.getState().lang).toBe("ru");
  });
});

describe("Bot Commands Workspace UI", () => {
  it("lets the user add quick preset commands and new custom commands", async () => {
    useSession.setState({ lang: "en" });
    withProviders(<TelegramProfile botId="bot-1" botName="CoffeeDelus" />);
    const pricePreset = await screen.findByText("+/price");
    fireEvent.click(pricePreset);
    expect(screen.getByDisplayValue("price")).toBeInTheDocument();

    fireEvent.click(screen.getByText("Add command"));
    const inputs = screen.getAllByPlaceholderText("help");
    expect(inputs.length).toBeGreaterThanOrEqual(3);
  });
});

describe("Staff Dashboard access control", () => {
  it("renders Staff panel only for is_staff=true users", async () => {
    useSession.setState({
      lang: "en",
      user: {
        id: "u1", email: "admin@botdelus.tj", first_name: "Admin", last_name: "", full_name: "Admin",
        avatar_url: "", language: "en", timezone: "Asia/Dushanbe", email_verified: true,
        has_password: true, google_connected: false, is_staff: true, onboarding_completed: true,
      },
    });
    withProviders(<Staff />);
    expect(await screen.findByText("Admin panel")).toBeInTheDocument();
    expect(screen.getByText("Receipts & Invoices")).toBeInTheDocument();
  });

  it("blocks non-staff users from Staff panel", () => {
    useSession.setState({
      lang: "en",
      user: {
        id: "u2", email: "user@botdelus.tj", first_name: "User", last_name: "", full_name: "User",
        avatar_url: "", language: "en", timezone: "Asia/Dushanbe", email_verified: true,
        has_password: true, google_connected: false, is_staff: false, onboarding_completed: true,
      },
    });
    withProviders(<Staff />);
    expect(screen.queryByText("Admin panel")).not.toBeInTheDocument();
  });
});
