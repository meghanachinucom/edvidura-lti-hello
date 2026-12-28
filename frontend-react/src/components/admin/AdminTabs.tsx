import {
  BarChart3,
  Building2,
  GraduationCap,
  Layers,
  Users,
  type LucideIcon,
} from "lucide-react";
import { t } from "@/i18n";
import { adminTabs } from "@/data/nav";
import { BottomTabBar, type TabItem } from "@/components/shared/BottomTabBar";

const icons: Record<string, LucideIcon> = {
  Building2,
  GraduationCap,
  Layers,
  Users,
  BarChart3,
};

/** Training Officer mobile tab bar (up to 639px) — daily ops. */
export function AdminTabs() {
  const items: TabItem[] = adminTabs.map((tab) => ({
    to: tab.to,
    label: t(tab.labelKey),
    icon: icons[tab.icon] ?? Building2,
  }));
  return <BottomTabBar items={items} />;
}
