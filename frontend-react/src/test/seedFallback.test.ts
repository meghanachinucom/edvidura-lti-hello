import { describe, expect, it, vi, afterEach } from "vitest";

describe("seedFallbackEnabled", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.resetModules();
  });

  it("is false in production mode even if VITE_SEED_FALLBACKS=true", async () => {
    vi.stubEnv("MODE", "production");
    vi.stubEnv("PROD", true);
    vi.stubEnv("VITE_SEED_FALLBACKS", "true");
    const { seedFallbackEnabled } = await import("@/lib/seedFallback");
    expect(seedFallbackEnabled()).toBe(false);
  });

  it("is true only in non-prod when VITE_SEED_FALLBACKS=true", async () => {
    vi.stubEnv("MODE", "development");
    vi.stubEnv("PROD", false);
    vi.stubEnv("VITE_SEED_FALLBACKS", "true");
    const { seedFallbackEnabled } = await import("@/lib/seedFallback");
    expect(seedFallbackEnabled()).toBe(true);
  });

  it("defaults false when flag unset", async () => {
    vi.stubEnv("MODE", "development");
    vi.stubEnv("PROD", false);
    vi.stubEnv("VITE_SEED_FALLBACKS", "");
    const { seedFallbackEnabled } = await import("@/lib/seedFallback");
    expect(seedFallbackEnabled()).toBe(false);
  });
});

describe("enterpriseChromeEnabled", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.resetModules();
  });

  it("defaults false", async () => {
    vi.stubEnv("VITE_ENTERPRISE_CHROME", "");
    const { enterpriseChromeEnabled } = await import("@/lib/enterpriseChrome");
    expect(enterpriseChromeEnabled()).toBe(false);
  });

  it("is true only when explicitly enabled", async () => {
    vi.stubEnv("VITE_ENTERPRISE_CHROME", "true");
    const { enterpriseChromeEnabled } = await import("@/lib/enterpriseChrome");
    expect(enterpriseChromeEnabled()).toBe(true);
  });
});
