import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import type { ReactElement, ReactNode } from "react";

// Cold imports of full route modules can exceed the default 5s on Windows CI agents.
vi.setConfig({ testTimeout: 30_000 });

vi.mock("@/components/shell/RoleContext", async (orig) => ({
  ...(await orig<typeof import("@/components/shell/RoleContext")>()),
  useRole: () => ({ locale: "en-IN", role: "teacher" }),
}));

vi.mock("@tanstack/react-router", async (orig) => ({
  ...(await orig<typeof import("@tanstack/react-router")>()),
  Link: ({ children }: { children?: ReactNode }) => <a>{children}</a>,
  useNavigate: () => () => undefined,
}));

vi.mock("@/components/teacher/QuietClassRadar", () => ({
  QuietClassRadar: () => <div data-testid="static-radar" />,
}));
vi.mock("@/components/teacher/WhoLacksWhat", () => ({
  WhoLacksWhat: () => <div data-testid="static-skill-gaps" />,
}));
vi.mock("@/components/learner/LearnerFocusAnalytics", () => ({
  LearnerFocusAnalytics: () => <div data-testid="static-focus" />,
}));

const apiGet = vi.fn();
vi.mock("@/lib/api", async (orig) => ({
  ...(await orig<typeof import("@/lib/api")>()),
  api: {
    get: (...args: unknown[]) => apiGet(...args),
    post: vi.fn().mockResolvedValue({}),
    put: vi.fn().mockResolvedValue({}),
    patch: vi.fn().mockResolvedValue({}),
    delete: vi.fn().mockResolvedValue({}),
  },
}));

const API_ATTEMPT = {
  id: "a-1",
  subject: "moodle-user-42",
  learner_name: "Real Learner",
  course_label: "Electrician 1st Year",
  score: 7,
  max_score: 10,
  status: "synced",
  grade_sent: true,
  created_at: "2026-12-01T05:30:00Z",
};

function stubProduction() {
  vi.stubEnv("MODE", "production");
  vi.stubEnv("PROD", true);
  vi.stubEnv("DEV", false);
  vi.stubEnv("VITE_SEED_FALLBACKS", "true");
}

function stubDemo() {
  vi.stubEnv("MODE", "development");
  vi.stubEnv("PROD", false);
  vi.stubEnv("DEV", true);
  vi.stubEnv("VITE_SEED_FALLBACKS", "true");
}

const routes = {
  attempts: () => import("@/routes/_shell.teacher.attempts"),
  analytics: () => import("@/routes/_shell.learn.analytics"),
};

async function renderRoute(name: keyof typeof routes) {
  const { Route } = await routes[name]();
  const Page = Route.options.component as () => ReactElement;
  render(<Page />);
}

beforeEach(() => {
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  vi.resetModules();
  apiGet.mockReset();
});

describe("teacher attempts — static skill-gap insights", () => {
  it("production: real API attempts render, static radar/skill gaps do not", async () => {
    stubProduction();
    apiGet.mockResolvedValue({ attempts: [API_ATTEMPT] });
    await renderRoute("attempts");
    await waitFor(() => expect(apiGet).toHaveBeenCalledWith("/api/v1/app/attempts"));
    // Pass-rate section renders only when API attempts exist (same block as the insights).
    expect(await screen.findByRole("region", { name: "Class pass rate" })).toBeTruthy();
    expect(screen.queryByTestId("static-radar")).toBeNull();
    expect(screen.queryByTestId("static-skill-gaps")).toBeNull();
  });

  it("demo build with explicit seed flag: static insights remain available", async () => {
    stubDemo();
    apiGet.mockResolvedValue({ attempts: [API_ATTEMPT] });
    await renderRoute("attempts");
    expect(await screen.findByTestId("static-radar")).toBeTruthy();
    expect(screen.getByTestId("static-skill-gaps")).toBeTruthy();
  });
});

describe("learner analytics — static focus analytics", () => {
  it("production: static focus panel is not rendered", async () => {
    stubProduction();
    apiGet.mockResolvedValue({ attempts: [], lessons: [] });
    await renderRoute("analytics");
    await waitFor(() => expect(apiGet).toHaveBeenCalled());
    expect(screen.queryByTestId("static-focus")).toBeNull();
  });

  it("demo build with explicit seed flag: static focus panel remains available", async () => {
    stubDemo();
    apiGet.mockResolvedValue({ attempts: [], lessons: [] });
    await renderRoute("analytics");
    expect(await screen.findByTestId("static-focus")).toBeTruthy();
  });
});
