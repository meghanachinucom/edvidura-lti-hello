import {
  BookOpen,
  ClipboardList,
  LayoutDashboard,
  Map,
  MessageCircle,
  type LucideIcon,
} from "lucide-react";
import { t } from "@/i18n";
import { learnerTabs } from "@/data/nav";
import { BottomTabBar, type TabItem } from "@/components/shared/BottomTabBar";

const icons: Record<string, LucideIcon> = {
  LayoutDashboard,
  BookOpen,
  ClipboardList,
  Map,
  MessageCircle,
};

/** Learner mobile tab bar (up to 639px) — daily destinations from learnerTabs. */
export function LearnerTabs() {
  const items: TabItem[] = learnerTabs.map((tab) => ({
    to: tab.to,
    label: t(tab.labelKey),
    icon: icons[tab.icon] ?? BookOpen,
  }));
  return <BottomTabBar items={items} />;
}
