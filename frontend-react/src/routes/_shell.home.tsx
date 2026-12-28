import { useState, useEffect } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import {
  BookOpen,
  CheckCircle2,
  ChevronRight,
  Clock,
  Compass,
  MessageCircle,
  PlayCircle,
  Trophy,
} from "lucide-react";
import { t } from "@/i18n";
import { PageHeading } from "@/components/shared/PageHeading";
import { ProgressRing } from "@/components/shared/ProgressRing";
import { EmptyState } from "@/components/shared/EmptyState";
import { lessons as seedLessons } from "@/data/lessons";
import { getLessonImage } from "@/components/shared/LessonList";
import { api } from "@/lib/api";
import { seedFallbackEnabled } from "@/lib/seedFallback";
import { adaptLessons, type BackendLessonItem } from "@/lib/adapters";
import { DESIGN_PRESETS } from "@/lib/designSystem";
import { useRole } from "@/components/shell/RoleContext";

export const Route = createFileRoute("/_shell/home")({
  head: () => ({
    meta: [
      { title: t("pages.home", {}) || "Home" + t("app.titleSuffix") },
      { name: "description", content: "Student course home" },
    ],
  }),
  component: StudentHomePage,
});

interface HomeBootstrap {
  lessons?: BackendLessonItem[];
  progress?: { percent?: number; completed?: number; total?: number; next_lesson_id?: string };
  course?: { title?: string };
}

export function StudentHomePage() {
  const { session } = useRole();
  const [lessonList, setLessonList] = useState(() =>
    seedFallbackEnabled() ? seedLessons : [],
  );
  const [completedLessons, setCompletedLessons] = useState<string[]>([]);
  const [reviewsDue, setReviewsDue] = useState<
    Array<{ id: string; name: string; mastery_level: number }>
  >([]);
  const [quizScore, setQuizScore] = useState<{ correct: number; total: number }>({
    correct: 0,
    total: 0,
  });
  const [progressPct, setProgressPct] = useState<number | null>(null);
  const [courseTitle, setCourseTitle] = useState<string>("");
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    let active = true;
    const allowSeeds = seedFallbackEnabled();

    Promise.all([
      api.get<HomeBootstrap>("/api/v1/app/home"),
      api
        .get<{ reviews?: Array<{ id: string; name: string; mastery_level: number }> }>(
          "/api/v1/app/tutor/reviews-due",
        )
        .catch(() => null),
      api
        .get<{ attempts?: Array<{ score?: number; out_of?: number; max_score?: number }> }>(
          "/api/v1/app/attempts",
        )
        .catch(() => null),
    ])
      .then(([home, reviews, attemptsRes]) => {
        if (!active) return;
        const adapted = adaptLessons(Array.isArray(home?.lessons) ? home.lessons : []);
        setLessonList(adapted);
        setCompletedLessons(adapted.filter((l) => l.markedDone).map((l) => l.id));
        if (typeof home?.progress?.percent === "number") {
          setProgressPct(Math.round(home.progress.percent));
        }
        if (home?.course?.title) setCourseTitle(String(home.course.title));
        if (reviews?.reviews) setReviewsDue(reviews.reviews);
        const attempts = attemptsRes?.attempts ?? [];
        if (attempts.length > 0) {
          const last = attempts[0]!;
          setQuizScore({
            correct: Number(last.score ?? 0),
            total: Number(last.out_of ?? last.max_score ?? 0) || 0,
          });
        } else {
          setQuizScore({ correct: 0, total: 0 });
        }
        setLoaded(true);
      })
      .catch(() => {
        if (!active) return;
        if (!allowSeeds) {
          setLessonList([]);
          setCompletedLessons([]);
          setQuizScore({ correct: 0, total: 0 });
        }
        setLoaded(true);
      });

    return () => {
      active = false;
    };
  }, []);

  const totalLessons = lessonList.length;
  const doneCount = completedLessons.length;
  const percentComplete =
    progressPct ??
    (totalLessons > 0 ? Math.min(100, Math.round((doneCount / totalLessons) * 100)) : 0);

  const nextLesson =
    lessonList.find((l) => !completedLessons.includes(l.id)) || lessonList[0];

  const hour = new Date().getHours();
  const greeting = hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
  const displayName = session?.name?.trim() || "Learner";
  const classLabel = session?.className?.trim() || "";
  const contextLine = [courseTitle || classLabel, classLabel && courseTitle ? classLabel : null]
    .filter(Boolean)
    .join(" · ");

  const quizPct =
    quizScore.total > 0 ? Math.round((quizScore.correct / quizScore.total) * 100) : null;

  return (
    <div className={DESIGN_PRESETS.pageContainer}>
      <PageHeading
        text={`${greeting}, ${displayName}`}
        subtitle={
          contextLine ||
          "Continue where you left off. Progress updates from your live course."
        }
        action={
          nextLesson ? (
            <Link
              to="/lessons/$lessonId"
              params={{ lessonId: nextLesson.id }}
              className={DESIGN_PRESETS.btnPrimary + " text-sm inline-flex items-center gap-1.5"}
            >
              <PlayCircle size={16} aria-hidden />
              Continue
            </Link>
          ) : (
            <Link
              to="/lessons"
              className={DESIGN_PRESETS.btnSecondary + " text-sm inline-flex items-center gap-1.5"}
            >
              Browse lessons
            </Link>
          )
        }
      />

      {reviewsDue.length > 0 && (
        <div className={`${DESIGN_PRESETS.card} flex flex-wrap items-center justify-between gap-4 border-warning/30 bg-highlight/40`}>
          <div className="flex items-center gap-3 min-w-0">
            <div className="flex size-10 shrink-0 items-center justify-center rounded-control bg-warning text-white">
              <Clock size={18} aria-hidden />
            </div>
            <div className="min-w-0">
              <p className="font-heading text-sm font-bold text-ink">Skills due for review</p>
              <p className="text-xs text-ink-muted truncate">
                {reviewsDue.map((r) => r.name).join(" · ")}
              </p>
            </div>
          </div>
          <Link to="/learn/coach" className={DESIGN_PRESETS.btnSecondary + " text-xs shrink-0"}>
            Open Ask Vidura
          </Link>
        </div>
      )}

      <div className={DESIGN_PRESETS.kpiGrid}>
        <div className={DESIGN_PRESETS.kpiCard}>
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wide text-ink-muted">
            <span>Lessons done</span>
            <CheckCircle2 size={16} className="text-secondary" aria-hidden />
          </div>
          <p className="mt-2 font-heading text-2xl font-extrabold text-ink">
            {loaded ? `${doneCount} / ${Math.max(totalLessons, 0)}` : "—"}
          </p>
          <p className="mt-0.5 text-xs text-ink-muted">
            {totalLessons > 0 ? `${percentComplete}% of course` : "No lessons loaded yet"}
          </p>
        </div>

        <div className={DESIGN_PRESETS.kpiCard}>
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wide text-ink-muted">
            <span>Latest quiz</span>
            <Trophy size={16} className="text-warning" aria-hidden />
          </div>
          <p className="mt-2 font-heading text-2xl font-extrabold text-ink">
            {quizPct != null ? `${quizPct}%` : "—"}
          </p>
          <p className="mt-0.5 text-xs text-ink-muted">
            {quizScore.total > 0
              ? `${quizScore.correct} of ${quizScore.total} correct`
              : "No attempts yet"}
          </p>
        </div>
      </div>

      <div className="grid gap-4 tablet:grid-cols-2">
        <div className={DESIGN_PRESETS.card + " flex flex-col"}>
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
              Course progress
            </span>
            <Link to="/lessons" className="text-xs font-semibold text-secondary hover:underline">
              All lessons
            </Link>
          </div>
          <div className="my-6 flex justify-center">
            <ProgressRing
              progress={percentComplete}
              size={120}
              strokeWidth={10}
              colorClass="text-secondary"
              label={`${percentComplete}%`}
              subtext="Complete"
            />
          </div>
          <p className="text-xs text-ink-muted border-t border-border pt-3">
            {doneCount} of {totalLessons || "—"} lessons completed
          </p>
        </div>

        <div className={DESIGN_PRESETS.card + " flex flex-col"}>
          <span className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
            Up next
          </span>
          {!nextLesson ? (
            <div className="mt-4 flex-1">
              <EmptyState
                title="No lesson assigned"
                help="Lessons appear here when your class course is available."
              />
            </div>
          ) : (
            <>
              <Link
                to="/lessons/$lessonId"
                params={{ lessonId: nextLesson.id }}
                className="relative mt-3 aspect-video w-full overflow-hidden rounded-control border border-border bg-surface-container-low group"
                aria-label={`Open lesson: ${nextLesson.title}`}
              >
                <img
                  src={getLessonImage(nextLesson)}
                  alt=""
                  className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
                  onError={(e) => {
                    (e.currentTarget as HTMLImageElement).src = "/images/lessons/lesson-default.svg";
                  }}
                />
              </Link>
              <div className="mt-3 space-y-1 flex-1">
                <p className="text-xs font-semibold text-secondary">Lesson {nextLesson.order}</p>
                <h2 className="font-heading text-lg font-bold text-ink leading-snug">
                  {nextLesson.title}
                </h2>
              </div>
              <Link
                to="/lessons/$lessonId"
                params={{ lessonId: nextLesson.id }}
                className={DESIGN_PRESETS.btnPrimary + " mt-4 w-full justify-center text-sm"}
              >
                Continue lesson
                <ChevronRight size={14} aria-hidden />
              </Link>
            </>
          )}
        </div>
      </div>

      <div className="grid gap-3 tablet:grid-cols-4">
        {(
          [
            { to: "/manuals" as const, label: "eBooks", hint: "Handbooks", Icon: BookOpen },
            { to: "/learn/coach" as const, label: "Ask Vidura", hint: "Study coach", Icon: MessageCircle },
            { to: "/learn/gap" as const, label: "My plan", hint: "Gap path", Icon: Compass },
            { to: "/active-quizzes" as const, label: "Quizzes", hint: "Attempts", Icon: Trophy },
          ] as const
        ).map(({ to, label, hint, Icon }) => (
          <Link
            key={to}
            to={to}
            className={`${DESIGN_PRESETS.card} flex items-center gap-3 hover:border-secondary/40 transition-colors`}
          >
            <span className="flex size-10 items-center justify-center rounded-control bg-secondary-container text-secondary">
              <Icon size={18} aria-hidden />
            </span>
            <span>
              <span className="block text-sm font-bold text-ink">{label}</span>
              <span className="block text-xs text-ink-muted">{hint}</span>
            </span>
          </Link>
        ))}
      </div>
    </div>
  );
}
