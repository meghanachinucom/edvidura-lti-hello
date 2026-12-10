import { createFileRoute } from "@tanstack/react-router";
import { t } from "@/i18n";
import { PageHeading } from "@/components/shared/PageHeading";
import { LiveEventStreamViewer } from "@/components/enterprise/LiveEventStreamViewer";
import { DESIGN_PRESETS } from "@/lib/designSystem";

// TC-04 Activity: Pure Real-Time Learning Event Feed
export const Route = createFileRoute("/_shell/teacher/activity")({
  head: () => ({
    meta: [
      { title: t("TC-04.title") + t("app.titleSuffix") },
      { name: "description", content: t("TC-04.lead") },
      { property: "og:title", content: t("TC-04.title") + t("app.titleSuffix") },
      { property: "og:description", content: t("TC-04.lead") },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: Page,
});

function Page() {
  return (
    <div className={DESIGN_PRESETS.pageContainer}>
      <PageHeading
        text="Class activity"
        context="Live learning events for your classes — quiz progress, reading, and coach sessions."
      />

      <LiveEventStreamViewer />
    </div>
  );
}
