import { useEffect, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import {
  BookOpen,
  CheckCircle2,
  Clock,
  MessageSquare,
  Trophy,
  Rotate3d,
  Layers,
  Filter,
} from "lucide-react";
import { t } from "@/i18n";
import { PageHeading } from "@/components/shared/PageHeading";
import { EmptyState } from "@/components/shared/EmptyState";
import { learnerActivity, type ActivityRow } from "@/data/activity";
import { formatIST } from "@/lib/time";
import { api } from "@/lib/api";
import { useRole } from "@/components/shell/RoleContext";
import { seedFallbackEnabled } from "@/lib/seedFallback";
import { DESIGN_PRESETS } from "@/lib/designSystem";

export const Route = createFileRoute("/_shell/learn/activity")({
  head: () => ({
    meta: [
      { title: t("pages.learnActivity") + t("app.titleSuffix") },
      {
        name: "description",
        content:
          "Track your personal Class 8 learning milestones, quizzes, reading sessions, and tutor chats.",
      },
    ],
  }),
  component: Page,
});

export function Page() {
  const [filter, setFilter] = useState<"all" | "lessons" | "quizzes" | "ebooks" | "coach">("all");
  const [streamEvents, setStreamEvents] = useState<any[]>([]);
  const { session } = useRole();
  const me = session?.username ?? "";

  useEffect(() => {
    let active = true;
    api
      .get<{ events?: any[] }>("/api/v1/events/stream")
      .then((res) => {
        if (active && res && Array.isArray(res.events)) {
          setStreamEvents(res.events);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  // Only the signed-in learner's own stream events.
  const liveRows: ActivityRow[] = streamEvents
    .filter((e) => !!me && (e.actor?.id === me || e.actor_id === me))
    .map((e, idx) => ({
      id: e.event_id || `live-${idx}`,
      personId: me,
      personName: session?.name ?? "",
      action:
        e.event_type === "quiz_question_mastered"
          ? "Submitted quiz"
          : e.event_type === "ebook_audio_completed"
            ? "Completed chapter"
            : e.event_type === "tutor_hint_ladder_unlocked"
              ? "Chatted with Vidura"
              : "Marked lesson done",
      item: e.object || "Learning event",
      at: e.ingested_at || new Date().toISOString(),
      kind: e.event_type?.includes("quiz")
        ? "quizzes"
        : e.event_type?.includes("ebook")
          ? "ebooks"
          : e.event_type?.includes("tutor")
            ? "coach"
            : "lessons",
      detail: e.payload?.detail || "Recorded live in learning event stream.",
    }));

  const allActivities = seedFallbackEnabled() ? [...liveRows, ...learnerActivity] : liveRows;
  const filtered =
    filter === "all" ? allActivities : allActivities.filter((a) => a.kind === filter);

  return (
    <div className={DESIGN_PRESETS.pageContainer}>
      {/* Page Heading */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <PageHeading
          text="My learning timeline"
          context="Lessons, quizzes, textbook reading, and Ask Vidura sessions in chronological order."
        />
      </div>

      <div className={DESIGN_PRESETS.kpiGrid}>
        <article className={DESIGN_PRESETS.kpiCard}>
          <div className="mb-2 flex items-center justify-between text-ink-muted">
            <span className="text-xs font-semibold uppercase tracking-wide">Activities</span>
            <Layers size={16} aria-hidden />
          </div>
          <p className="font-heading text-2xl font-extrabold text-ink">{allActivities.length}</p>
          <p className="mt-1 text-xs text-ink-muted">In your timeline</p>
        </article>

        <article className={DESIGN_PRESETS.kpiCard}>
          <div className="mb-2 flex items-center justify-between text-ink-muted">
            <span className="text-xs font-semibold uppercase tracking-wide">Lessons & labs</span>
            <CheckCircle2 size={16} aria-hidden />
          </div>
          <p className="font-heading text-2xl font-extrabold text-ink">
            {allActivities.filter((a) => a.kind === "lessons").length}
          </p>
          <p className="mt-1 text-xs text-ink-muted">From loaded activity</p>
        </article>

        <article className={DESIGN_PRESETS.kpiCard}>
          <div className="mb-2 flex items-center justify-between text-ink-muted">
            <span className="text-xs font-semibold uppercase tracking-wide">Quizzes</span>
            <Trophy size={16} aria-hidden />
          </div>
          <p className="font-heading text-2xl font-extrabold text-ink">
            {allActivities.filter((a) => a.kind === "quizzes").length}
          </p>
          <p className="mt-1 text-xs text-ink-muted">Quiz events recorded</p>
        </article>

        <article className={DESIGN_PRESETS.kpiCard}>
          <div className="mb-2 flex items-center justify-between text-ink-muted">
            <span className="text-xs font-semibold uppercase tracking-wide">Chapters read</span>
            <BookOpen size={16} aria-hidden />
          </div>
          <p className="font-heading text-2xl font-extrabold text-ink">
            {allActivities.filter((a) => a.kind === "ebooks").length}
          </p>
          <p className="mt-1 text-xs text-ink-muted">eBook events recorded</p>
        </article>
      </div>

      <div
        role="group"
        aria-label="Filter learning activity"
        className="flex flex-wrap items-center gap-1.5 border-b border-border pb-3"
      >
        <span className="mr-2 flex items-center gap-1 text-xs font-semibold text-ink">
          <Filter size={14} className="text-ink-muted" aria-hidden /> Filter
        </span>
        {[
          { id: "all", label: "All", count: allActivities.length },
          {
            id: "lessons",
            label: "Lessons & labs",
            count: allActivities.filter((a) => a.kind === "lessons").length,
          },
          {
            id: "quizzes",
            label: "Quizzes",
            count: allActivities.filter((a) => a.kind === "quizzes").length,
          },
          {
            id: "ebooks",
            label: "eBooks",
            count: allActivities.filter((a) => a.kind === "ebooks").length,
          },
          {
            id: "coach",
            label: "Ask Vidura",
            count: allActivities.filter((a) => a.kind === "coach").length,
          },
        ].map((tab) => (
          <button
            key={tab.id}
            type="button"
            aria-pressed={filter === tab.id}
            onClick={() => setFilter(tab.id as typeof filter)}
            className={`rounded-control border px-3 py-1.5 text-xs font-semibold transition ${
              filter === tab.id
                ? "border-secondary bg-secondary text-white"
                : "border-border bg-surface text-ink-muted hover:text-ink"
            }`}
          >
            <span>{tab.label}</span>
            <span className="ml-1 text-xs">({tab.count})</span>
          </button>
        ))}
      </div>

      {/* Chronological Timeline Cards */}
      {filtered.length === 0 ? (
        <EmptyState title="No activities found" help="Try selecting a different filter above." />
      ) : (
        <div className="space-y-4">
          {filtered.map((item, idx) => {
            const isQuiz = item.kind === "quizzes";
            const isEbook = item.kind === "ebooks";
            const isCoach = item.kind === "coach";
            const isLab = item.action === "3D Lab Simulated";

            return (
              <div
                key={item.id || idx}
                className="flex items-start gap-4 rounded-2xl border border-border bg-surface p-4 sm:p-5 shadow-xs hover:border-secondary/40 transition"
              >
                {/* Category Icon Badge */}
                <div
                  className={`size-11 shrink-0 rounded-2xl flex items-center justify-center ${
                    isQuiz
                      ? "bg-amber-100 text-amber-800"
                      : isEbook
                        ? "bg-indigo-100 text-indigo-800"
                        : isCoach
                          ? "bg-teal-100 text-teal-800"
                          : isLab
                            ? "bg-purple-100 text-purple-800"
                            : "bg-emerald-100 text-emerald-800"
                  }`}
                >
                  {isQuiz ? (
                    <Trophy size={20} />
                  ) : isEbook ? (
                    <BookOpen size={20} />
                  ) : isCoach ? (
                    <MessageSquare size={20} />
                  ) : isLab ? (
                    <Rotate3d size={20} />
                  ) : (
                    <CheckCircle2 size={20} />
                  )}
                </div>

                {/* Details */}
                <div className="flex-1 min-w-0">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span
                      className={`text-xs font-bold uppercase tracking-wider ${
                        isQuiz
                          ? "text-amber-700"
                          : isEbook
                            ? "text-indigo-700"
                            : isCoach
                              ? "text-teal-700"
                              : "text-emerald-700"
                      }`}
                    >
                      {item.action}
                    </span>
                    <span className="text-xs font-mono font-medium text-ink-muted">
                      {formatIST(item.at)}
                    </span>
                  </div>

                  <h3 className="font-heading text-base font-bold text-ink mt-0.5 truncate">
                    {item.item}
                  </h3>

                  {item.detail && (
                    <p className="text-xs sm:text-sm text-slate-600 mt-1 leading-relaxed">
                      {item.detail}
                    </p>
                  )}

                  <div className="flex flex-wrap items-center gap-3 mt-2.5 pt-2 border-t border-slate-100 text-xs">
                    {item.score !== undefined && item.maxScore && (
                      <span className="inline-flex items-center gap-1 font-bold text-emerald-700 bg-emerald-50 px-2.5 py-0.5 rounded-full border border-emerald-200">
                        Score: {item.score}/{item.maxScore} (
                        {Math.round((item.score / item.maxScore) * 100)}%)
                      </span>
                    )}
                    {item.durationMins && (
                      <span className="inline-flex items-center gap-1 text-slate-500 font-medium">
                        <Clock size={12} /> {item.durationMins} minutes study
                      </span>
                    )}
                    <span className="text-ink-muted font-mono text-xs">
                      Student ID: {item.personId}
                    </span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
