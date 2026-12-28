/**
 * Receipt / credential verification (SH-04).
 *
 * Only an explicit backend confirmation is ever "valid". Backend rejections are
 * "invalid"; errors, timeouts, auth failures and malformed replies are
 * "unavailable". Identity fields are shown exactly as the backend sends them —
 * never invented.
 */
import { apiUrl } from "@/lib/api";
import { getBearerToken } from "@/components/shell/RoleContext";
import { seedFallbackEnabled } from "@/lib/seedFallback";

export interface VerifiedReceipt {
  credentialId: string;
  /** Empty when the issuer did not include a name. */
  learnerName: string;
  title: string;
  issuedAt: string;
  issuer: string;
  /** Only present for bundled demo samples (dev/review builds). */
  score?: number;
  moodleStatus?: string;
  demo?: boolean;
}

export type VerifyOutcome =
  { kind: "valid"; receipt: VerifiedReceipt } | { kind: "invalid" } | { kind: "unavailable" };

const CODE_PATTERN = /^[A-Za-z0-9._-]{1,128}$/;

export function isWellFormedCode(code: string): boolean {
  return CODE_PATTERN.test(code.trim());
}

const str = (v: unknown): string => (typeof v === "string" ? v.trim() : "");

/** Map a backend /api/v1/credentials/verify body to an outcome. */
export function interpretVerifyResponse(code: string, body: unknown): VerifyOutcome {
  if (typeof body !== "object" || body === null) return { kind: "unavailable" };
  const b = body as Record<string, unknown>;
  if (b["valid"] === false) return { kind: "invalid" };
  if (b["valid"] !== true || b["ok"] !== true) return { kind: "unavailable" };
  const credentialId = str(b["credential_id"]);
  if (credentialId && credentialId !== code) return { kind: "unavailable" };
  return {
    kind: "valid",
    receipt: {
      credentialId: credentialId || code,
      learnerName: str(b["recipient_name"]),
      title: str(b["course_name"]),
      issuedAt: str(b["issued_at"]),
      issuer: str(b["issuer"]),
    },
  };
}

async function demoSampleOutcome(code: string): Promise<VerifyOutcome | null> {
  // import.meta.env.DEV is statically false in production builds, so the
  // sample receipts are dropped from the bundle; seedFallbackEnabled() adds
  // the explicit dev/review opt-in.
  if (!import.meta.env.DEV || !seedFallbackEnabled()) return null;
  const { findReceipt } = await import("@/data/receipts");
  const match = findReceipt(code);
  if (!match) return null;
  return {
    kind: "valid",
    receipt: {
      credentialId: match.text,
      learnerName: match.learnerName,
      title: match.quizTitle,
      issuedAt: match.issuedAt,
      issuer: "",
      score: match.score,
      moodleStatus: match.moodleStatus,
      demo: true,
    },
  };
}

export async function verifyReceipt(
  rawCode: string,
  { timeoutMs = 15000 }: { timeoutMs?: number } = {},
): Promise<VerifyOutcome> {
  const code = rawCode.trim();
  if (!isWellFormedCode(code)) return { kind: "invalid" };

  const demo = await demoSampleOutcome(code);
  if (demo) return demo;

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const headers: Record<string, string> = { Accept: "application/json" };
    const token = getBearerToken();
    if (token) headers["Authorization"] = `Bearer ${token}`;
    const res = await fetch(apiUrl(`/api/v1/credentials/verify/${encodeURIComponent(code)}`), {
      method: "GET",
      credentials: "same-origin",
      headers,
      signal: controller.signal,
    });
    if (!res.ok) return { kind: "unavailable" };
    let body: unknown;
    try {
      body = await res.json();
    } catch {
      return { kind: "unavailable" };
    }
    return interpretVerifyResponse(code, body);
  } catch {
    return { kind: "unavailable" };
  } finally {
    clearTimeout(timer);
  }
}
