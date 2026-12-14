/**
 * Seed/@/data fallbacks keep the SPA reviewable without a backend.
 * Product screens must fail closed on the App API unless this is explicitly on.
 *
 * Enable (dev/review only): VITE_SEED_FALLBACKS=true
 * Production builds always return false — never ship fake roster/KPI data.
 */
export function seedFallbackEnabled(): boolean {
  if (import.meta.env.PROD || import.meta.env.MODE === "production") {
    return false;
  }
  return import.meta.env["VITE_SEED_FALLBACKS"] === "true";
}
