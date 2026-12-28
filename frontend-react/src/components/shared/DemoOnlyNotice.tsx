import type { ReactElement } from "react";
import { t } from "@/i18n";
import { EmptyState } from "@/components/shared/EmptyState";
import { seedFallbackEnabled } from "@/lib/seedFallback";

/** Shown in production in place of prototype screens that have no live API. */
export function DemoOnlyNotice() {
  return (
    <div className="mx-auto w-full max-w-2xl px-4 py-8">
      <EmptyState title={t("shared.demoOnlyTitle")} help={t("shared.demoOnlyHelp")} />
    </div>
  );
}

/** Render a simulated (no-API) screen only in dev/review builds with seed fallbacks on. */
export function demoOnly(Screen: () => ReactElement | null): () => ReactElement {
  function DemoOnlyScreen() {
    return seedFallbackEnabled() ? <Screen /> : <DemoOnlyNotice />;
  }
  return DemoOnlyScreen;
}
