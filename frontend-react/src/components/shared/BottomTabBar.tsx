import { Link, useLocation } from "@tanstack/react-router";
import type { LucideIcon } from "lucide-react";
import { t } from "@/i18n";
import { isNavItemActive } from "@/data/nav";

export interface TabItem {
  to: string;
  label: string;
  icon: LucideIcon;
}

/** Mobile only (up to 639px). `fixed={false}` renders in-flow for review. */
export function BottomTabBar({ items, fixed = true }: { items: TabItem[]; fixed?: boolean }) {
  const { pathname } = useLocation();
  return (
    <nav
      aria-label={t("shared.tabs.label")}
      className={`border-t border-border bg-surface/95 backdrop-blur-xs ${fixed ? "fixed inset-x-0 bottom-0 z-30 tablet:hidden" : ""}`}
    >
      <ul
        className="grid"
        style={{ gridTemplateColumns: `repeat(${items.length}, minmax(0, 1fr))` }}
      >
        {items.map(({ to, label, icon: Icon }) => {
          const active = isNavItemActive(pathname, to);
          return (
            <li key={to}>
              <Link
                to={to}
                aria-current={active ? "page" : undefined}
                className={`relative flex min-h-14 flex-col items-center justify-center gap-0.5 px-1 text-center transition-colors ${
                  active
                    ? "font-semibold text-teal-700"
                    : "font-medium text-ink-muted hover:text-ink"
                }`}
              >
                {active && (
                  <span
                    aria-hidden
                    className="absolute inset-x-5 top-0 h-[3px] rounded-b-full bg-accent"
                  />
                )}
                <Icon
                  aria-hidden
                  size={20}
                  strokeWidth={1.75}
                  className={active ? "text-secondary" : undefined}
                />
                <span className="w-full truncate text-[11px] leading-tight">{label}</span>
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
