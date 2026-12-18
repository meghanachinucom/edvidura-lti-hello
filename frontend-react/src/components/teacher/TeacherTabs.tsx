import {
  BarChart3,
  ClipboardCheck,
  FileText,
  Sparkles,
  Users,
  type LucideIcon,
} from "lucide-react";
import { t } from "@/i18n";
import { teacherTabs } from "@/data/nav";
import { BottomTabBar, type TabItem } from "@/components/shared/BottomTabBar";

const icons: Record<string, LucideIcon> = {
  ClipboardCheck,
  FileText,
  BarChart3,
  Sparkles,
  Users,
};

/** Instructor mobile tab bar (up to 639px) — daily destinations only. */
export function TeacherTabs() {
  const items: TabItem[] = teacherTabs.map((tab) => ({
    to: tab.to,
    label: t(tab.labelKey),
    icon: icons[tab.icon] ?? FileText,
  }));
  return <BottomTabBar items={items} />;
}
