import { useState } from "react";
import { CheckCircle2 } from "lucide-react";
import { t } from "@/i18n";
import type { InteractiveChapter } from "@/data/interactiveLesson";

export function InteractiveLesson({
  chapter,
  onComplete,
}: {
  chapter: InteractiveChapter;
  onComplete: () => Promise<void> | void;
}) {
  const [phase, setPhase] = useState<"play" | "saving" | "done">("play");

  const finish = async () => {
    setPhase("saving");
    try {
      await onComplete();
      setPhase("done");
    } catch {
      setPhase("play");
    }
  };

  return (
    <section className="overflow-hidden rounded-2xl border border-border bg-surface shadow-xs" aria-label={t("interactiveLesson.title")}>
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border bg-secondary/10 px-4 py-3">
        <div>
          <h3 className="font-heading text-sm font-bold text-ink">{chapter.title}</h3>
          <p className="text-xs font-semibold text-secondary">{t("interactiveLesson.source")}</p>
        </div>
        {phase === "done" ? (
          <p className="inline-flex items-center gap-2 text-sm font-bold text-success" role="status">
            <CheckCircle2 size={16} aria-hidden />
            {t("interactiveLesson.done")}
          </p>
        ) : (
          <button
            type="button"
            onClick={() => void finish()}
            disabled={phase === "saving"}
            className="inline-flex min-h-11 items-center rounded-xl bg-secondary px-4 text-sm font-bold text-white disabled:opacity-50"
          >
            {phase === "saving" ? t("interactiveLesson.saving") : t("interactiveLesson.finish")}
          </button>
        )}
      </div>
      <p className="px-4 pt-3 text-sm text-ink">{t("interactiveLesson.hint")}</p>
      <iframe
        title={t("interactiveLesson.frame", { title: chapter.title })}
        src={chapter.playerUrl}
        className="mt-3 h-[min(78vh,820px)] w-full border-0 bg-ink"
        allow="autoplay; fullscreen"
      />
    </section>
  );
}
