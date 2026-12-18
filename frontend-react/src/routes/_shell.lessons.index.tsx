import { useEffect, useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import { CheckCircle2, ChevronRight, PlayCircle, Sparkles } from "lucide-react";
import { t } from "@/i18n";
import { PageHeading } from "@/components/shared/PageHeading";
import { LoadingSkeleton } from "@/components/shared/LoadingSkeleton";
import { EmptyState } from "@/components/shared/EmptyState";
import { ErrorAlert } from "@/components/shared/ErrorAlert";
import { lessons as fallbackLessons, type Lesson } from "@/data/lessons";
import { getLessonImage } from "@/components/shared/LessonList";
import { myAttempts, type Attempt } from "@/data/attempts";
import { PercentageBar } from "@/components/shared/PercentageBar";
import { mockState } from "@/data/mockState";
import { api } from "@/lib/api";
import { enterpriseChromeEnabled } from "@/lib/enterpriseChrome";
import { seedFallbackEnabled } from "@/lib/seedFallback";
import { AdaptivePathwayBanner } from "@/components/enterprise/AdaptivePathwayBanner";
import { OfflineSyncPill } from "@/components/enterprise/OfflineSyncPill";
import { DESIGN_PRESETS } from "@/lib/designSystem";
import {
  adaptLessons,
  adaptAttempts,
  type BackendLessonItem,
  type BackendAttemptCard,
} from "@/lib/adapters";

export const Route = createFileRoute("/_shell/lessons/")({
  head: () => ({
    meta: [
      { title: t("pages.lessons") + t("app.titleSuffix") },
      { name: "description", content: t("LR-01.list") },
      { property: "og:title", content: t("pages.lessons") + t("app.titleSuffix") },
      { property: "og:description", content: t("LR-01.list") },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: Page,
});

const s = (k: string) => t(`LR-01.${k}`);

interface LessonsApiResponse {
  course?: { id: string; slug: string; title: string };
  lessons: BackendLessonItem[];
}

interface AttemptsApiResponse {
  attempts: BackendAttemptCard[];
}

function Page() {
  const [loading, setLoading] = useState(true);
  const [list, setList] = useState<Lesson[]>([]);
  const [attempts, setAttempts] = useState<Attempt[]>([]);
  const [courseTitle, setCourseTitle] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [showExtras, setShowExtras] = useState(false);

  useEffect(() => {
    let active = true;
    async function loadLessons() {
      setLoading(true);
      setError(null);
      const allowSeeds = seedFallbackEnabled();
      try {
        const [lessonsResp, attemptsResp] = await Promise.all([
          api.get<LessonsApiResponse>("/api/v1/app/lessons"),
          api.get<AttemptsApiResponse>("/api/v1/app/attempts").catch((err) => {
            console.warn("Attempts API unavailable:", err);
            return null;
          }),
        ]);

        if (!active) return;
        setList(adaptLessons(lessonsResp?.lessons ?? []));
        if (lessonsResp?.course?.title) {
          setCourseTitle(String(lessonsResp.course.title));
        }
        if (attemptsResp?.attempts) {
          setAttempts(adaptAttempts(attemptsResp.attempts));
        } else {
          setAttempts(allowSeeds ? myAttempts : []);
        }
        setLoading(false);
      } catch (err: unknown) {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to load lessons");
        setList(allowSeeds && mockState.lessons.list !== "empty" ? fallbackLessons : []);
        setAttempts(allowSeeds ? myAttempts : []);
        setLoading(false);
      }
    }
    loadLessons();
    return () => {
      active = false;
    };
  }, []);

  const next = list.find((lesson) => !lesson.markedDone);
  const doneCount = list.filter((lesson) => lesson.markedDone).length;
  const attemptsCount = attempts.length;
  const averagePct = attemptsCount
    ? Math.round(
        attempts.reduce((sum, a) => sum + (a.score / (a.outOf || 5)) * 100, 0) / attemptsCount,
      )
    : null;
  const completionPct = list.length ? Math.round((doneCount / list.length) * 100) : 0;

  return (
    <div className={DESIGN_PRESETS.pageContainer}>
      <PageHeading
        titleKey="pages.lessons"
        context={
          courseTitle
            ? `${courseTitle} · Open a lesson to continue where you left off.`
            : "Open a lesson to continue where you left off."
        }
        action={
          next ? (
            <Link
              to="/lessons/$lessonId"
              params={{ lessonId: next.id }}
              className={DESIGN_PRESETS.btnPrimary + " text-sm inline-flex items-center gap-1.5"}
            >
              <PlayCircle size={16} aria-hidden />
              Continue
            </Link>
          ) : undefined
        }
      />

      {error && <ErrorAlert message={error} />}

      {!loading && list.length > 0 && (
        <section aria-label={t("LR-12.summary")} className={DESIGN_PRESETS.kpiGrid}>
          <article className={DESIGN_PRESETS.kpiCard}>
            <p className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
              {t("LR-12.lessonsDone")}
            </p>
            <p className="mt-2 font-heading text-2xl font-extrabold text-ink">
              {doneCount}/{list.length}
            </p>
            <div className="mt-2">
              <PercentageBar value={completionPct} />
            </div>
          </article>

          <article className={DESIGN_PRESETS.kpiCard}>
            <p className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
              {t("LR-12.attempts")}
            </p>
            <p className="mt-2 font-heading text-2xl font-extrabold text-ink">{attemptsCount}</p>
            <p className="mt-1 text-xs text-ink-muted">
              {attemptsCount > 0 ? "From your quiz history" : "No quiz attempts yet"}
            </p>
          </article>

          <article className={DESIGN_PRESETS.kpiCard}>
            <p className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
              {t("LR-12.average")}
            </p>
            <p className="mt-2 font-heading text-2xl font-extrabold text-ink">
              {averagePct != null ? `${averagePct}%` : "—"}
            </p>
            {averagePct != null ? (
              <div className="mt-2">
                <PercentageBar value={averagePct} />
              </div>
            ) : (
              <p className="mt-1 text-xs text-ink-muted">No scores yet</p>
            )}
          </article>
        </section>
      )}

      {loading ? (
        <LoadingSkeleton variant="table" count={5} />
      ) : list.length === 0 ? (
        <EmptyState title={s("emptyTitle")} help={s("emptyHelp")} />
      ) : (
        <div className="space-y-4">
          <div className="flex flex-wrap items-end justify-between gap-2">
            <div>
              <h2 className="font-heading text-lg font-extrabold text-ink">
                {courseTitle || "Course lessons"}
              </h2>
              <p className="text-sm text-ink-muted">
                {doneCount} of {list.length} completed
              </p>
            </div>
          </div>

          <ul className="grid grid-cols-1 gap-4">
            {list.map((item, index) => {
              const chapterNum = index + 1;
              const isDone = Boolean(item.markedDone);
              const isUpNext = item.id === next?.id;
              const progressPct = isDone ? 100 : 0;
              const thumbUrl = getLessonImage(item);
              const summary = (item as { summary?: string }).summary?.trim();

              return (
                <li
                  key={item.id}
                  className={`${DESIGN_PRESETS.card} ${
                    isUpNext ? "border-secondary/40 ring-1 ring-secondary/15" : ""
                  }`}
                >
                  <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-5">
                    <div className="flex flex-col sm:flex-row items-start gap-4 flex-1 min-w-0">
                      <Link
                        to="/lessons/$lessonId"
                        params={{ lessonId: item.id }}
                        className="relative w-full sm:w-44 aspect-video shrink-0 overflow-hidden rounded-control border border-border bg-surface-container-low group/thumb block"
                        aria-label={`Open lesson ${chapterNum}: ${item.title}`}
                      >
                        <img
                          src={thumbUrl}
                          alt=""
                          className="h-full w-full object-cover transition-transform duration-300 group-hover/thumb:scale-105"
                          loading="lazy"
                          onError={(e) => {
                            (e.currentTarget as HTMLImageElement).src =
                              "/images/lessons/lesson-default.svg";
                          }}
                        />
                        <span className="absolute top-2 left-2 inline-flex items-center gap-1 rounded-control bg-ink/80 px-2 py-0.5 text-[11px] font-bold text-white">
                          {isDone ? <CheckCircle2 size={12} aria-hidden /> : null}
                          {chapterNum}
                        </span>
                      </Link>

                      <div className="space-y-1.5 flex-1 min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          {isDone ? (
                            <span className={DESIGN_PRESETS.badgeSuccess}>
                              <CheckCircle2 size={12} aria-hidden />
                              Completed
                            </span>
                          ) : isUpNext ? (
                            <span className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold bg-secondary/15 text-secondary border border-secondary/30">
                              <Sparkles size={12} aria-hidden />
                              Up next
                            </span>
                          ) : (
                            <span className="inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold bg-surface-sunken text-ink-muted border border-border">
                              Not started
                            </span>
                          )}
                        </div>

                        <Link
                          to="/lessons/$lessonId"
                          params={{ lessonId: item.id }}
                          className="block"
                        >
                          <h3 className="font-heading text-lg font-extrabold text-ink hover:text-secondary transition-colors">
                            {item.title}
                          </h3>
                        </Link>

                        {summary ? (
                          <p className="text-sm text-ink-muted leading-relaxed max-w-reading line-clamp-2">
                            {summary}
                          </p>
                        ) : null}

                        <div className="pt-1 max-w-sm">
                          <div className="flex items-center justify-between text-xs font-semibold text-ink-muted mb-1">
                            <span>Progress</span>
                            <span>{progressPct}%</span>
                          </div>
                          <div className="w-full h-1.5 rounded-full bg-border overflow-hidden">
                            <div
                              className={`h-full rounded-full ${isDone ? "bg-secondary" : "bg-transparent"}`}
                              style={{ width: `${progressPct}%` }}
                            />
                          </div>
                        </div>
                      </div>
                    </div>

                    <div className="shrink-0 self-start sm:self-end lg:self-center">
                      <Link
                        to="/lessons/$lessonId"
                        params={{ lessonId: item.id }}
                        className={
                          (isUpNext ? DESIGN_PRESETS.btnPrimary : DESIGN_PRESETS.btnSecondary) +
                          " inline-flex items-center gap-1.5 text-sm"
                        }
                      >
                        <span>{isDone ? "Review" : isUpNext ? "Continue" : "Open"}</span>
                        <ChevronRight size={16} aria-hidden />
                      </Link>
                    </div>
                  </div>
                </li>
              );
            })}
          </ul>

          {enterpriseChromeEnabled() && (
            <div className={DESIGN_PRESETS.card}>
              <button
                type="button"
                className="flex w-full items-center justify-between gap-3 text-left text-sm"
                aria-expanded={showExtras}
                onClick={() => setShowExtras((open) => !open)}
              >
                <span>
                  <span className="block font-heading font-bold text-ink">More learning tools</span>
                  <span className="block text-xs text-ink-muted">
                    Adaptive pathway and offline sync (optional)
                  </span>
                </span>
                <span className="text-xs font-semibold text-secondary">
                  {showExtras ? "Hide" : "Show"}
                </span>
              </button>
              {showExtras && (
                <div className="mt-4 space-y-4 border-t border-border pt-4">
                  <div className="flex justify-end">
                    <OfflineSyncPill />
                  </div>
                  <AdaptivePathwayBanner studentId="" />
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {next && !loading && list.length > 0 && (
        <div className="sticky bottom-20 tablet:bottom-6 z-10 -mx-4 px-4">
          <div
            className={`${DESIGN_PRESETS.card} flex items-center justify-between gap-3 border-secondary/30 bg-surface/95 backdrop-blur-sm shadow-md`}
          >
            <div className="min-w-0">
              <p className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
                Continue
              </p>
              <p className="truncate font-heading text-sm font-bold text-ink">{next.title}</p>
            </div>
            <Link
              to="/lessons/$lessonId"
              params={{ lessonId: next.id }}
              className={
                DESIGN_PRESETS.btnPrimary + " shrink-0 text-sm inline-flex items-center gap-1.5"
              }
            >
              <PlayCircle size={16} aria-hidden />
              Open
            </Link>
          </div>
        </div>
      )}
    </div>
  );
}
