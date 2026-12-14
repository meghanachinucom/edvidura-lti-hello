/**
 * Optional enterprise / Lego demo panels.
 * Off in production unless VITE_ENTERPRISE_CHROME=true.
 * In local/dev, also off unless explicitly enabled (keeps K–12 UI honest).
 */
export function enterpriseChromeEnabled(): boolean {
  return import.meta.env["VITE_ENTERPRISE_CHROME"] === "true";
}
