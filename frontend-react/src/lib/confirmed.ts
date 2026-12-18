import { seedFallbackEnabled } from "@/lib/seedFallback";

/**
 * Run a write against the App API and report whether it was confirmed.
 * Production: a failed request is a failure. Dev/review with seed fallbacks on
 * keeps the offline prototype behaviour (treated as confirmed).
 */
export async function confirmed(call: () => Promise<unknown>): Promise<boolean> {
  try {
    await call();
    return true;
  } catch {
    return seedFallbackEnabled();
  }
}
