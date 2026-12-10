import { useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import { t } from "@/i18n";
import { PageHeading } from "@/components/shared/PageHeading";
import { AITrustNote } from "@/components/shared/AITrustNote";
import { ErrorAlert } from "@/components/shared/ErrorAlert";
import { checkpointQuiz } from "@/data/quiz";
import { mockState } from "@/data/mockState";
import { api } from "@/lib/api";
import { seedFallbackEnabled } from "@/lib/seedFallback";
import { DESIGN_PRESETS } from "@/lib/designSystem";

// LR-08 AI hint. Never reveals the correct answer.
export const Route = createFileRoute("/_shell/learn/ai/hint")({
  head: () => ({
    meta: [
      { title: t("pages.hint") + t("app.titleSuffix") },
      { name: "description", content: t("LR-08.tryThis") },
      { property: "og:title", content: t("pages.hint") + t("app.titleSuffix") },
      { property: "og:description", content: t("LR-08.tryThis") },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: Page,
});

const s = (k: string) => t(`LR-08.${k}`);

function Page() {
  const m = mockState.hint;
  const question = checkpointQuiz.questions[0]!;
  const [phase, setPhase] = useState<"idle" | "loading" | "shown" | "error">("idle");
  const [hintText, setHintText] = useState("");
  const unavailable = m.state === "unavailable";

  const get = async () => {
    setPhase("loading");
    try {
      const resp = await api.post<{ hint?: string; text?: string }>("/api/v1/app/ai/hint", {
        prompt: question.text,
        correct_choice:
          question.options.find((o) => o.key === question.correct)?.text || "Correct answer",
        lesson_excerpts: ["Review transformer core insulation and winding safety standards."],
      });
      if (resp?.hint || resp?.text) {
        setHintText(resp.hint || resp.text || "");
        setPhase("shown");
        return;
      }
    } catch (err) {
      console.warn("Backend hint API unavailable:", err);
    }
    if (seedFallbackEnabled()) {
      setTimeout(() => {
        setHintText(s("hint"));
        setPhase(m.state === "error" ? "error" : "shown");
      }, m.loadingMs);
      return;
    }
    setPhase("error");
  };
  return (
    <div className={DESIGN_PRESETS.pageContainer}>
      <div className="flex items-center justify-between">
        <Link
          to="/quiz/result/$attemptId"
          params={{ attemptId: mockState.quiz.submittedAttemptId }}
          className="inline-flex min-h-11 items-center text-ink underline"
        >
          {s("back")}
        </Link>
        <Link to="/learn/coach" className="text-xs font-semibold text-secondary hover:underline">
          Open Ask Vidura Tutor &rarr;
        </Link>
      </div>
      <PageHeading titleKey="pages.hint" />
      <section
        aria-labelledby="hint-q"
        className="max-w-reading rounded-surface border border-border bg-surface p-4 text-ink"
      >
        <h2 id="hint-q" className="font-heading text-[20px]">
          {s("question")}
        </h2>
        <p className="mt-2">{question.text}</p>
      </section>
      <div className="space-y-2">
        <button
          type="button"
          onClick={get}
          disabled={unavailable || phase === "loading"}
          className="btn-primary"
        >
          {phase === "loading" ? s("loading") : s("get")}
        </button>
        {unavailable && <p className="text-ink-muted">{s("unavailable")}</p>}
      </div>
      <div role="status" aria-live="polite">
        {phase === "shown" && (
          <section
            aria-labelledby="hint-t"
            className="max-w-reading rounded-surface border-l-4 border-focus-ring bg-surface p-4 text-ink"
          >
            <h2 id="hint-t" className="font-heading text-[20px]">
              {s("tryThis")}
            </h2>
            <p className="mt-2">{hintText || s("hint")}</p>
            <AITrustNote audience="learner" />
          </section>
        )}
      </div>
      {phase === "error" && <ErrorAlert message={s("error")} onRetry={get} />}
    </div>
  );
}
