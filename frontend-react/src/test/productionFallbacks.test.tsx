import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";

vi.setConfig({ testTimeout: 30_000 });

const apiGet = vi.fn();
const apiPost = vi.fn();
vi.mock("@/lib/api", async (orig) => ({
  ...(await orig<typeof import("@/lib/api")>()),
  api: {
    get: (...args: unknown[]) => apiGet(...args),
    post: (...args: unknown[]) => apiPost(...args),
  },
}));
vi.mock("../../lib/api", async (orig) => ({
  ...(await orig<typeof import("@/lib/api")>()),
  api: {
    get: (...args: unknown[]) => apiGet(...args),
    post: (...args: unknown[]) => apiPost(...args),
  },
}));

function stubProduction() {
  vi.stubEnv("MODE", "production");
  vi.stubEnv("PROD", true);
  vi.stubEnv("DEV", false);
  // A stray flag must not re-enable demo data or enterprise chrome in a production build.
  vi.stubEnv("VITE_SEED_FALLBACKS", "true");
  vi.stubEnv("VITE_ENTERPRISE_CHROME", "true");
}

function stubDemo() {
  vi.stubEnv("MODE", "development");
  vi.stubEnv("PROD", false);
  vi.stubEnv("DEV", true);
  vi.stubEnv("VITE_SEED_FALLBACKS", "true");
  vi.stubEnv("VITE_ENTERPRISE_CHROME", "true");
}

afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
  vi.resetModules();
  apiGet.mockReset();
  apiPost.mockReset();
});

describe("enterpriseChromeEnabled", () => {
  it("is off in production even when VITE_ENTERPRISE_CHROME=true", async () => {
    stubProduction();
    const { enterpriseChromeEnabled } = await import("@/lib/enterpriseChrome");
    expect(enterpriseChromeEnabled()).toBe(false);
  });

  it("follows the flag in demo builds", async () => {
    stubDemo();
    const { enterpriseChromeEnabled } = await import("@/lib/enterpriseChrome");
    expect(enterpriseChromeEnabled()).toBe(true);
  });
});

describe("demoOnly pages", () => {
  const Screen = () => <p>simulated screen</p>;

  it("production shows the not-available notice instead of the simulated screen", async () => {
    stubProduction();
    const { demoOnly } = await import("@/components/shared/DemoOnlyNotice");
    const Page = demoOnly(Screen);
    render(<Page />);
    expect(screen.queryByText("simulated screen")).toBeNull();
    expect(screen.getByText("Not available yet")).toBeTruthy();
  });

  it("demo builds render the screen", async () => {
    stubDemo();
    const { demoOnly } = await import("@/components/shared/DemoOnlyNotice");
    const Page = demoOnly(Screen);
    render(<Page />);
    expect(screen.getByText("simulated screen")).toBeTruthy();
  });
});

describe("confirmed()", () => {
  const failing = () => Promise.reject(new Error("503"));

  it("reports failure in production so the UI does not claim success", async () => {
    stubProduction();
    const { confirmed } = await import("@/lib/confirmed");
    expect(await confirmed(failing)).toBe(false);
    expect(await confirmed(() => Promise.resolve({ ok: true }))).toBe(true);
  });

  it("keeps the demo flow working offline in demo builds", async () => {
    stubDemo();
    const { confirmed } = await import("@/lib/confirmed");
    expect(await confirmed(failing)).toBe(true);
  });
});

describe("seed attempt answers", () => {
  it("are not returned for seed attempt ids in production", async () => {
    stubProduction();
    const { answersFor } = await import("@/data/attemptAnswers");
    expect(answersFor("at-m1")).toBeUndefined();
  });

  it("are available in demo builds", async () => {
    stubDemo();
    const { answersFor } = await import("@/data/attemptAnswers");
    expect(answersFor("at-m1")?.length).toBeGreaterThan(0);
  });
});

describe("LiveEventStreamViewer", () => {
  it("production: no seed events, no synthetic event recorder, failure is shown", async () => {
    stubProduction();
    apiGet.mockRejectedValue(new Error("503"));
    const { LiveEventStreamViewer } = await import("@/components/enterprise/LiveEventStreamViewer");
    render(<LiveEventStreamViewer />);
    expect(await screen.findByText("Could not load the live event stream.")).toBeTruthy();
    expect(screen.queryByText(/Alice Nguyen/)).toBeNull();
    expect(screen.queryByText("Record Live Event")).toBeNull();
  });

  it("demo builds keep the sample stream and recorder", async () => {
    stubDemo();
    apiGet.mockRejectedValue(new Error("503"));
    const { LiveEventStreamViewer } = await import("@/components/enterprise/LiveEventStreamViewer");
    render(<LiveEventStreamViewer />);
    await waitFor(() => expect(apiGet).toHaveBeenCalled());
    expect(screen.getAllByText(/Alice Nguyen/).length).toBeGreaterThan(0);
    expect(screen.getByText("Record Live Event")).toBeTruthy();
  });
});
