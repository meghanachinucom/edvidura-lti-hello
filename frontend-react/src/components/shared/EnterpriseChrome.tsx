import type { ReactNode } from "react";
import { enterpriseChromeEnabled } from "@/lib/enterpriseChrome";
import { DESIGN_PRESETS } from "@/lib/designSystem";

/**
 * Demotes enterprise suite widgets out of the primary flow.
 * Renders nothing unless VITE_ENTERPRISE_CHROME=true.
 */
export function EnterpriseChrome({
  children,
  label = "Advanced tools",
}: {
  children: ReactNode;
  label?: string;
}) {
  if (!enterpriseChromeEnabled()) return null;
  return (
    <details className={`${DESIGN_PRESETS.card} group`}>
      <summary className="cursor-pointer list-none font-heading text-sm font-semibold text-ink-muted marker:content-none [&::-webkit-details-marker]:hidden">
        <span className="inline-flex items-center gap-2">
          <span aria-hidden className="text-ink-muted">
            ▸
          </span>
          {label}
        </span>
      </summary>
      <div className="mt-4 space-y-4 border-t border-border pt-4">{children}</div>
    </details>
  );
}
