/**
 * Seed/@/data fallbacks keep the SPA reviewable without a backend.
 * Product screens should fail closed on the App API unless this is explicitly on.
 *
 * Enable with: VITE_SEED_FALLBACKS=true
 */
export function seedFallbackEnabled(): boolean {
  return import.meta.env["VITE_SEED_FALLBACKS"] === "true";
}
