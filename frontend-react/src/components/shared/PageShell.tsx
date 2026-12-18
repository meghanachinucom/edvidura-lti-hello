import type { ReactNode } from "react";
import { DESIGN_PRESETS } from "@/lib/designSystem";

/**
 * Standard page wrapper — Phase 0 shell.
 * Applies DESIGN_PRESETS.pageContainer (max width, rhythm, mobile bottom clearance for tabs).
 */
export function PageShell({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return <div className={`${DESIGN_PRESETS.pageContainer} ${className}`.trim()}>{children}</div>;
}

/** Canonical surface card for lists and panels. */
export const shellCardClass = DESIGN_PRESETS.card;

/** Canonical KPI tile. */
export const shellKpiClass = DESIGN_PRESETS.kpiCard;

/** Left-accent section card (ops dashboards). */
export const shellSectionCardClass = DESIGN_PRESETS.sectionCard;
