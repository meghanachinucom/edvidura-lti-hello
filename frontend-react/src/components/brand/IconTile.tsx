import type { ReactNode } from "react";

export type IconTileTone = "teal" | "orange" | "blue" | "green";

const TONES: Record<IconTileTone, string> = {
  teal: "bg-teal-100 text-teal-700",
  orange: "bg-orange-100 text-orange-700",
  blue: "bg-blue-100 text-blue-600",
  green: "bg-emerald-100 text-emerald-600",
};

/** Tinted rounded square that holds a 20px icon (KPI cards, empty states, list rows). */
export function IconTile({
  tone = "teal",
  size = 38,
  children,
  className = "",
}: {
  tone?: IconTileTone;
  size?: number;
  children: ReactNode;
  className?: string;
}) {
  return (
    <span
      aria-hidden="true"
      className={`inline-grid shrink-0 place-items-center rounded-[11px] ${TONES[tone]} ${className}`}
      style={{ width: size, height: size }}
    >
      {children}
    </span>
  );
}
