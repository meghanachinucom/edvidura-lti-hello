import { StatusGem } from "@/components/shared/StatusGem";
import { useEffect, useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import { Award, ChevronDown, ChevronUp, Dumbbell } from "lucide-react";
import { t } from "@/i18n";
import { PageHeading } from "@/components/shared/PageHeading";
import { LoadingSkeleton } from "@/components/shared/LoadingSkeleton";
import { EmptyState } from "@/components/shared/EmptyState";
import { ErrorAlert } from "@/components/shared/ErrorAlert";
import { DataTable, type Column } from "@/components/shared/DataTable";
import { myAttempts, type Attempt } from "@/data/attempts";
import { checkpointQuiz, quizTitle } from "@/data/quiz";
import { mockState } from "@/data/mockState";
import { formatIST } from "@/lib/time";
import { api } from "@/lib/api";
import { seedFallbackEnabled } from "@/lib/seedFallback";
import { adaptAttempts, type BackendAttemptCard } from "@/lib/adapters";
import { AlgorithmicPracticeCard } from "@/components/enterprise/AlgorithmicPracticeCard";
import { ExamIntegrityMonitor } from "@/components/enterprise/ExamIntegrityMonitor";
import { PeerReviewStudio } from "@/components/enterprise/PeerReviewStudio";
import { DESIGN_PRESETS } from "@/lib/designSystem";

// LR-03 Quizzes.
export const Route = createFileRoute("/_shell/active-quizzes")({
  head: () => ({
    meta: [
      { title: t("pages.activeQuizzes") + t("app.titleSuffix") },
      { name: "description", content: t("LR-03.history") },
      { property: "og:title", content: t("pages.activeQuizzes") + t("app.titleSuffix") },
      { property: "og:description", content: t("LR-03.history") },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: Page,
});

const s = (k: string, v?: Record<string, string | number>) => t(`LR-03.${k}`, v);

function TypeLabel({ kind }: { kind: "graded" | "practice" }) {
  const Icon = kind === "graded" ? Award : Dumbbell;
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-surface border px-2 py-0.5 text-sm font-medium ${kind === "graded" ? "border-ink text-ink" : "border-dashed border-border-control text-ink"}`}
    >
      <Icon aria-hidden size={16} />
      {s(kind)}
    </span>
  );
}

const columns: Column<Attempt>[] = [
  { key: "when", header: s("colWhen"), cell: (a) => formatIST(a.submittedAt) },
  { key: "quiz", header: s("colQuiz"), cell: (a) => quizTitle(a.quizId) },
  {
    key: "type",
    header: s("colType"),
    cell: (a) => (a.kind === "graded" ? s("typeGraded") : s("typePractice")),
  },
  { key: "score", header: s("colScore"), cell: (a) => t("shared.scoreOf", { n: a.score }) },
  {
    key: "moodle",
    header: s("colMoodle"),
    cell: (a) => t(`shared.moodleStatus.${a.moodleStatus}`),
  },
  {
    key: "review",
    header: s("colReview"),
    cell: (a) => (
      <Link
        to="/quiz/result/$attemptId"
        params={{ attemptId: a.id }}
        className="inline-flex min-h-11 items-center text-ink underline"
      >
        {s("reviewLink")}
        <span className="sr-only">: {quizTitle(a.quizId)}</span>
      </Link>
    ),
  },
];

interface QuizStatusResponse {
  practice?: boolean;
  count?: number;
  can_submit?: boolean;
  quota?: unknown;
}

interface AttemptsResponse {
  attempts: BackendAttemptCard[];
}

function Page() {
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [rows, setRows] = useState<Attempt[]>([]);
  const [canSubmit, setCanSubmit] = useState(true);
  const [showPracticeTools, setShowPracticeTools] = useState(false);

  useEffect(() => {
    let active = true;
    async function loadData() {
      setLoading(true);
      setLoadError(null);
      const allowSeeds = seedFallbackEnabled();
      try {
        const [quizStatus, attemptsResp] = await Promise.all([
          api.get<QuizStatusResponse>("/api/v1/app/quiz").catch((err) => {
            console.warn("Quiz status API unavailable:", err);
            return null;
          }),
          api.get<AttemptsResponse>("/api/v1/app/attempts"),
        ]);

        if (!active) return;
        if (quizStatus) {
          setCanSubmit(quizStatus.can_submit !== false);
        }
        setRows(
          adaptAttempts(attemptsResp?.attempts ?? []).sort((a, b) =>
            b.submittedAt.localeCompare(a.submittedAt),
          ),
        );
        setLoading(false);
      } catch (err) {
        if (!active) return;
        if (allowSeeds && mockState.quiz.history !== "empty") {
          setRows([...myAttempts].sort((a, b) => b.submittedAt.localeCompare(a.submittedAt)));
        } else {
          setRows([]);
          setLoadError(
            err instanceof Error ? err.message : "Could not load quiz attempts.",
          );
        }
        setLoading(false);
      }
    }
    loadData();
    return () => {
      active = false;
    };
  }, []);

  const hasGradedSubmitted = rows.some((a) => a.kind === "graded");
  const cards = [
    { quiz: checkpointQuiz, kind: "graded" as const, submitted: hasGradedSubmitted && !canSubmit },
  ];

  return (
    <div className={DESIGN_PRESETS.pageContainer}>
      <PageHeading
        titleKey="pages.activeQuizzes"
        context="Your assigned quizzes and attempt history."
      />
      {loadError && <ErrorAlert message={loadError} />}
      {loading ? (
        <LoadingSkeleton variant="table" count={4} />
      ) : (
        <>
          <section aria-label={s("cardsLabel")}>
            <ul className="grid gap-3 tablet:grid-cols-2">
              {cards.map(({ quiz, kind, submitted }) => (
                <li
                  key={quiz.id}
                  className={`rounded-surface bg-surface p-4 ${kind === "graded" ? "border-2 border-ink" : "border-2 border-dashed border-border-control"}`}
                >
                  <TypeLabel kind={kind} />
                  <h2 className="mt-2 font-heading text-[20px] text-ink">{quiz.title}</h2>
                  <p className="mt-1 text-ink-muted">
                    <StatusGem tone={submitted ? "done" : "notStarted"}>
                      {submitted ? s("submitted") : s("notStarted")}
                    </StatusGem>
                  </p>
                  <Link to="/quiz" className="btn-primary mt-3">
                    {submitted ? s("review") : s("start")}
                  </Link>
                </li>
              ))}
            </ul>
          </section>
          <section aria-labelledby="history">
            <h2 id="history" className="sr-only">
              {s("history")}
            </h2>
            <DataTable
              caption={s("history")}
              columns={columns}
              rows={rows}
              rowKey={(r) => r.id}
              empty={
                <EmptyState
                  headingLevel={3}
                  title={s("emptyTitle")}
                  help={s("emptyHelp")}
                  action={
                    <Link to="/quiz" className="btn-primary">
                      {s("start")}
                    </Link>
                  }
                />
              }
            />
          </section>

          <section className={DESIGN_PRESETS.card}>
            <button
              type="button"
              className="flex w-full items-center justify-between gap-3 text-left"
              aria-expanded={showPracticeTools}
              onClick={() => setShowPracticeTools((open) => !open)}
            >
              <div>
                <p className="font-heading text-sm font-bold text-ink">More practice tools</p>
                <p className="text-xs text-ink-muted">
                  Optional algorithmic practice, peer review, and integrity widgets.
                </p>
              </div>
              {showPracticeTools ? (
                <ChevronUp size={18} className="shrink-0 text-ink-muted" aria-hidden />
              ) : (
                <ChevronDown size={18} className="shrink-0 text-ink-muted" aria-hidden />
              )}
            </button>
            {showPracticeTools && (
              <div className="mt-4 space-y-6 border-t border-border pt-4">
                <AlgorithmicPracticeCard studentId="6" templateKey="linear-balance" />
                <PeerReviewStudio assignmentId="assign-slice-a" reviewerId="6" />
                <ExamIntegrityMonitor sessionId="sess-alice-slice-a" />
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
