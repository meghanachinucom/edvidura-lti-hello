/**
 * Optional enterprise / Lego demo panels.
 * These panels carry seed data, so production builds always return false,
 * even if VITE_ENTERPRISE_CHROME=true. Local/dev: off unless explicitly enabled.
 */
export function enterpriseChromeEnabled(): boolean {
  if (import.meta.env.PROD || import.meta.env.MODE === "production") return false;
  return import.meta.env["VITE_ENTERPRISE_CHROME"] === "true";
}
