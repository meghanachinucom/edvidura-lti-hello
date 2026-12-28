import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ReactElement } from "react";

vi.mock("@/components/shell/RoleContext", async (orig) => ({
  ...(await orig<typeof import("@/components/shell/RoleContext")>()),
  useRole: () => ({ locale: "en-IN" }),
}));

const SAMPLE = "EDV1.SITI.7Q4M-WARM-UP.SEAL-3F9A2C";
const REAL = "EDV-RHS-2026-0123456789ABCDEF0123456789ABCDEF";

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

function stubProduction() {
  vi.stubEnv("MODE", "production");
  vi.stubEnv("PROD", true);
  vi.stubEnv("DEV", false);
  // Attempt to switch demo data on through the public build flag.
  vi.stubEnv("VITE_SEED_FALLBACKS", "true");
}

async function load() {
  return import("@/lib/receiptVerify");
}

let fetchMock: ReturnType<typeof vi.fn>;

beforeEach(() => {
  fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.resetModules();
});

describe("verifyReceipt — backend contract", () => {
  beforeEach(stubProduction);

  it("valid only when the backend explicitly confirms, using backend identity", async () => {
    fetchMock.mockResolvedValue(
      jsonResponse({
        ok: true,
        valid: true,
        credential_id: REAL,
        recipient_name: "Ravi Kumar",
        course_name: "Electrician 1st Year",
        issuer: "Govt ITI Hyderabad",
        issued_at: "2026-12-01T05:30:00Z",
      }),
    );
    const { verifyReceipt } = await load();
    const out = await verifyReceipt(REAL);
    expect(out).toEqual({
      kind: "valid",
      receipt: {
        credentialId: REAL,
        learnerName: "Ravi Kumar",
        title: "Electrician 1st Year",
        issuedAt: "2026-12-01T05:30:00Z",
        issuer: "Govt ITI Hyderabad",
      },
    });
    expect(fetchMock.mock.calls[0]?.[0]).toBe(`/api/v1/credentials/verify/${REAL}`);
  });

  it("not found in ledger → invalid", async () => {
    fetchMock.mockResolvedValue(jsonResponse({ ok: false, valid: false, reason: "not found" }));
    const { verifyReceipt } = await load();
    expect(await verifyReceipt(REAL)).toEqual({ kind: "invalid" });
  });

  it("signature mismatch → invalid", async () => {
    fetchMock.mockResolvedValue(
      jsonResponse({ ok: true, valid: false, credential_id: REAL, recipient_name: "X" }),
    );
    const { verifyReceipt } = await load();
    expect(await verifyReceipt(REAL)).toEqual({ kind: "invalid" });
  });

  it.each([
    ["server error", () => jsonResponse({ ok: false, error: { code: "boom" } }, 500)],
    ["auth required", () => jsonResponse({ ok: false, error: { code: "auth_required" } }, 401)],
    ["service unavailable", () => jsonResponse({ ok: false }, 503)],
  ])("%s → unavailable", async (_label, make) => {
    fetchMock.mockResolvedValue(make());
    const { verifyReceipt } = await load();
    expect(await verifyReceipt(REAL)).toEqual({ kind: "unavailable" });
  });

  it("network failure → unavailable", async () => {
    fetchMock.mockRejectedValue(new TypeError("Failed to fetch"));
    const { verifyReceipt } = await load();
    expect(await verifyReceipt(REAL)).toEqual({ kind: "unavailable" });
  });

  it("timeout → unavailable", async () => {
    fetchMock.mockImplementation(
      (_url: string, init: RequestInit) =>
        new Promise((_resolve, reject) => {
          init.signal?.addEventListener("abort", () =>
            reject(new DOMException("Aborted", "AbortError")),
          );
        }),
    );
    const { verifyReceipt } = await load();
    expect(await verifyReceipt(REAL, { timeoutMs: 20 })).toEqual({ kind: "unavailable" });
  });

  it.each([
    [
      "non-JSON body",
      () =>
        new Response("<html>oops</html>", {
          status: 200,
          headers: { "content-type": "application/json" },
        }),
    ],
    ["valid as string", () => jsonResponse({ ok: true, valid: "true" })],
    ["valid without ok", () => jsonResponse({ valid: true })],
    ["missing valid", () => jsonResponse({ ok: true, recipient_name: "Someone" })],
    ["null body", () => jsonResponse(null)],
    [
      "credential id mismatch",
      () => jsonResponse({ ok: true, valid: true, credential_id: "EDV-OTHER" }),
    ],
  ])("malformed response (%s) → unavailable", async (_label, make) => {
    fetchMock.mockResolvedValue(make());
    const { verifyReceipt } = await load();
    expect(await verifyReceipt(REAL)).toEqual({ kind: "unavailable" });
  });

  it("missing identity stays empty — never an invented learner", async () => {
    fetchMock.mockResolvedValue(jsonResponse({ ok: true, valid: true, credential_id: REAL }));
    const { verifyReceipt } = await load();
    const out = await verifyReceipt(REAL);
    expect(out.kind).toBe("valid");
    if (out.kind !== "valid") return;
    expect(out.receipt.learnerName).toBe("");
    expect(out.receipt.title).toBe("");
    expect(out.receipt.issuedAt).toBe("");
    expect(JSON.stringify(out)).not.toMatch(/Alice|Nguyen|Meena|Class 8/);
  });

  it.each(["../../api/v1/ops/overview", "a b", "x".repeat(129), "<script>"])(
    "malformed code %j → invalid without calling the backend",
    async (code) => {
      const { verifyReceipt } = await load();
      expect(await verifyReceipt(code)).toEqual({ kind: "invalid" });
      expect(fetchMock).not.toHaveBeenCalled();
    },
  );
});

describe("production build: bundled sample receipts never validate", () => {
  beforeEach(stubProduction);

  it("sample receipt + backend unavailable → unavailable", async () => {
    fetchMock.mockRejectedValue(new TypeError("Failed to fetch"));
    const { verifyReceipt } = await load();
    expect(await verifyReceipt(SAMPLE)).toEqual({ kind: "unavailable" });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("sample receipt + backend rejects → invalid", async () => {
    fetchMock.mockResolvedValue(jsonResponse({ ok: false, valid: false }));
    const { verifyReceipt } = await load();
    expect(await verifyReceipt(SAMPLE)).toEqual({ kind: "invalid" });
  });

  it("no bundled sample receipt is accepted in production", async () => {
    const { receipts } = await import("@/data/receipts");
    fetchMock.mockImplementation(async () => jsonResponse({ ok: false, valid: false }));
    const { verifyReceipt } = await load();
    for (const r of receipts) {
      expect((await verifyReceipt(r.text)).kind).not.toBe("valid");
    }
  });
});

describe("dev/review demo samples (explicit opt-in only)", () => {
  it("are used only in a dev build with VITE_SEED_FALLBACKS=true", async () => {
    vi.stubEnv("MODE", "development");
    vi.stubEnv("PROD", false);
    vi.stubEnv("DEV", true);
    vi.stubEnv("VITE_SEED_FALLBACKS", "true");
    const { verifyReceipt } = await load();
    const out = await verifyReceipt(SAMPLE);
    expect(out.kind).toBe("valid");
    if (out.kind === "valid") expect(out.receipt.demo).toBe(true);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("are off in dev when the flag is unset", async () => {
    vi.stubEnv("MODE", "development");
    vi.stubEnv("PROD", false);
    vi.stubEnv("DEV", true);
    vi.stubEnv("VITE_SEED_FALLBACKS", "");
    fetchMock.mockRejectedValue(new TypeError("Failed to fetch"));
    const { verifyReceipt } = await load();
    expect(await verifyReceipt(SAMPLE)).toEqual({ kind: "unavailable" });
  });
});

describe("receipt verify page", () => {
  beforeEach(stubProduction);

  async function renderPage() {
    const { Route } = await import("@/routes/_shell.receipts.verify");
    const Page = Route.options.component as () => ReactElement;
    render(<Page />);
    const box = screen.getByLabelText("Receipt");
    return (code: string) => {
      fireEvent.change(box, { target: { value: code } });
      fireEvent.click(screen.getByRole("button", { name: "Verify" }));
    };
  }

  it("shows 'unavailable' (not valid) when the backend is down", async () => {
    fetchMock.mockRejectedValue(new TypeError("Failed to fetch"));
    const submit = await renderPage();
    submit(SAMPLE);
    await waitFor(() => expect(screen.getByText(/Verification is unavailable/)).toBeTruthy());
    expect(screen.queryByText("Valid seal.")).toBeNull();
    expect(screen.queryByText(/Meena Rathod/)).toBeNull();
  });

  it("shows 'Not provided by the issuer' instead of an invented name", async () => {
    fetchMock.mockResolvedValue(jsonResponse({ ok: true, valid: true, credential_id: REAL }));
    const submit = await renderPage();
    submit(REAL);
    await waitFor(() => expect(screen.getByText("Valid seal.")).toBeTruthy());
    expect(screen.getAllByText("Not provided by the issuer").length).toBeGreaterThan(0);
    expect(screen.queryByText(/Alice Nguyen/)).toBeNull();
    expect(screen.queryByText("Score")).toBeNull();
  });

  it("shows 'Invalid.' when the backend rejects", async () => {
    fetchMock.mockResolvedValue(jsonResponse({ ok: false, valid: false }));
    const submit = await renderPage();
    submit(REAL);
    await waitFor(() => expect(screen.getByText("Invalid.")).toBeTruthy());
  });
});
