import { useEffect, useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import {
  BookOpen,
  CheckCircle2,
  Clock,
  Compass,
  Download,
  Flame,
  HelpCircle,
  Layers,
  MessageCircle,
  Network,
  PlayCircle,
  Sparkles,
  Trophy,
  Video,
  ArrowRight,
} from "lucide-react";
import { t } from "@/i18n";
import { PageHeading } from "@/components/shared/PageHeading";
import { api } from "@/lib/api";
import { seedFallbackEnabled } from "@/lib/seedFallback";
import { DESIGN_PRESETS } from "@/lib/designSystem";

// LR-09 Your Personalized Study Path & Connected Curriculum Engine
export const Route = createFileRoute("/_shell/learn/gap")({
  head: () => ({
    meta: [
      { title: "Your Path to Mastery" + t("app.titleSuffix") },
      { name: "description", content: "Personalized study path and connected curriculum map" },
      { property: "og:title", content: "Your Path to Mastery" + t("app.titleSuffix") },
      {
        property: "og:description",
        content: "Personalized study path and connected curriculum map",
      },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: Page,
});

interface RoadmapSkill {
  id: string;
  name: string;
  status: "Mastered" | "Almost Mastered" | "Building Confidence" | "Getting Started";
  level: number;
  reason: string;
  bookChapter: { manualId: string; title: string; chapterNum: number };
  reelId: string;
  coachTopic: string;
  quizId: string;
  quizScore?: number | undefined;
}

const SAMPLE_ROADMAP: RoadmapSkill[] = [
  {
    id: "variables-expr",
    name: "Variables & Mathematical Expressions",
    status: "Mastered",
    level: 5,
    reason: "Completed with distinction. Strong foundation for multi-step equations.",
    bookChapter: {
      manualId: "de7900fd-488b-4740-bf7e-7a11b3475cd6",
      title: "Algebra I: Ch. 1 Variables & Expressions",
      chapterNum: 1,
    },
    reelId: "reel-1",
    coachTopic: "Variable Substitution",
    quizId: "1",
    quizScore: 100,
  },
  {
    id: "solve-linear",
    name: "Solving Linear Equations (Two-Step Balance)",
    status: "Building Confidence",
    level: 2,
    reason: "Strengthen this before your upcoming Linear Equations Checkpoint quiz.",
    bookChapter: {
      manualId: "de7900fd-488b-4740-bf7e-7a11b3475cd6",
      title: "Algebra I: Ch. 2 The Balance Scale Method",
      chapterNum: 2,
    },
    reelId: "reel-2",
    coachTopic: "Inverse Operations",
    quizId: "2",
  },
  {
    id: "linear-modeling",
    name: "Real-World Linear Modeling & Word Problems",
    status: "Getting Started",
    level: 1,
    reason: "Next milestone. Builds directly upon two-step balance operations.",
    bookChapter: {
      manualId: "de7900fd-488b-4740-bf7e-7a11b3475cd6",
      title: "Algebra I: Ch. 4 Real-World Problem Modeling",
      chapterNum: 4,
    },
    reelId: "reel-3",
    coachTopic: "Word Problem Formulation",
    quizId: "3",
  },
];

const STATUS_BADGES: Record<RoadmapSkill["status"], { bg: string; text: string; border: string }> =
  {
    Mastered: {
      bg: "bg-emerald-50",
      text: "text-emerald-800",
      border: "border-emerald-300",
    },
    "Almost Mastered": {
      bg: "bg-cyan-50",
      text: "text-cyan-800",
      border: "border-cyan-300",
    },
    "Building Confidence": {
      bg: "bg-amber-50",
      text: "text-amber-800",
      border: "border-amber-300",
    },
    "Getting Started": {
      bg: "bg-slate-100",
      text: "text-slate-700",
      border: "border-slate-300",
    },
  };

function mapPathItem(item: any, idx: number): RoadmapSkill {
  const level = Number(item?.current_level ?? item?.level ?? 1);
  const status: RoadmapSkill["status"] =
    level >= 4
      ? "Mastered"
      : level >= 3
        ? "Almost Mastered"
        : level >= 2
          ? "Building Confidence"
          : "Getting Started";
  const steps = Array.isArray(item?.steps) ? item.steps : [];
  const coachStep = steps.find((s: any) => String(s?.type || "").includes("coach"));
  const quizStep = steps.find((s: any) => String(s?.type || "").includes("quiz"));
  const reelStep = steps.find(
    (s: any) => String(s?.type || "").includes("reel") || String(s?.type || "").includes("micro"),
  );
  return {
    id: String(item?.id || `skill-${idx}`),
    name: String(item?.title || item?.name || `Skill ${idx + 1}`),
    status,
    level,
    reason: item?.has_gap
      ? `Gap to target level ${item?.target_level ?? "—"}. Focus this skill next.`
      : "On track for this competency.",
    bookChapter: {
      manualId: String(item?.manual_id || ""),
      title: String(item?.chapter_title || item?.title || "Linked chapter"),
      chapterNum: Number(item?.chapter_num ?? idx + 1),
    },
    reelId: String(reelStep?.id || reelStep?.route || `reel-${idx + 1}`),
    coachTopic: String(coachStep?.label || coachStep?.title || item?.title || "Study coach"),
    quizId: String(quizStep?.id || quizStep?.route || String(idx + 1)),
    quizScore: item?.quiz_score != null ? Number(item.quiz_score) : undefined,
  };
}

function Page() {
  const [selectedSkillId, setSelectedSkillId] = useState<string>("");
  const [roadmap, setRoadmap] = useState<RoadmapSkill[]>(() =>
    seedFallbackEnabled() ? SAMPLE_ROADMAP : [],
  );
  const [planMeta, setPlanMeta] = useState<{ progress_pct?: number; message?: string } | null>(
    null,
  );

  useEffect(() => {
    let active = true;
    Promise.all([
      api
        .get<{ ok?: boolean; personalized_study_path?: any[] }>("/api/v1/app/ple/difference-plan")
        .catch(() => null),
      api.get<{ progress_pct?: number; message?: string }>("/api/v1/app/plan").catch(() => null),
    ]).then(([diff, plan]) => {
      if (!active) return;
      if (plan) setPlanMeta(plan);
      const path = Array.isArray(diff?.personalized_study_path)
        ? diff!.personalized_study_path
        : [];
      if (path.length > 0) {
        const mapped = path.map(mapPathItem);
        setRoadmap(mapped);
        setSelectedSkillId(mapped.find((s) => s.status !== "Mastered")?.id || mapped[0]?.id || "");
        return;
      }
      if (!seedFallbackEnabled()) {
        setRoadmap([]);
        setSelectedSkillId("");
      } else if (!selectedSkillId) {
        setSelectedSkillId("solve-linear");
      }
    });
    return () => {
      active = false;
    };
  }, []);

  const selectedSkill: RoadmapSkill | undefined =
    roadmap.find((s) => s.id === selectedSkillId) ?? roadmap[0];
  const masteredCount = roadmap.filter((s) => s.status === "Mastered").length;
  const focusSkill = roadmap.find((s) => s.status !== "Mastered") ?? roadmap[0];

  return (
    <div className={DESIGN_PRESETS.pageContainer}>
      {/* Page Title & Intro */}
      <PageHeading
        text="Your Path to Mastery"
        context="Focus the next skill with a short path: read, watch, practice, then quiz."
      />

      <div className={DESIGN_PRESETS.kpiGrid}>
        <div className={DESIGN_PRESETS.kpiCard}>
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
              Skills mastered
            </span>
            <CheckCircle2 size={16} className="text-secondary" aria-hidden />
          </div>
          <div className="mt-2 font-heading text-2xl font-extrabold text-ink">
            {masteredCount} of {roadmap.length || 0}
          </div>
          <p className="mt-1 text-xs text-ink-muted">
            {roadmap.length
              ? `${Math.round((masteredCount / roadmap.length) * 100)}% of listed skills`
              : planMeta?.message || "No live difference-plan skills yet"}
          </p>
        </div>

        <div className={DESIGN_PRESETS.kpiCard}>
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
              Focus skill
            </span>
            <Compass size={16} className="text-secondary" aria-hidden />
          </div>
          <div className="mt-2 font-heading text-lg font-bold text-ink truncate">
            {focusSkill?.name || "—"}
          </div>
          <p className="mt-1 text-xs text-ink-muted">
            {focusSkill?.reason || "Waiting for personalized path from App API"}
          </p>
        </div>

        <div className={DESIGN_PRESETS.kpiCard}>
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
              Plan progress
            </span>
            <Clock size={16} className="text-ink-muted" aria-hidden />
          </div>
          <div className="mt-2 font-heading text-2xl font-extrabold text-ink">
            {planMeta?.progress_pct != null ? `${Math.round(Number(planMeta.progress_pct))}%` : "—"}
          </div>
          <p className="mt-1 text-xs text-ink-muted">
            {planMeta?.message || "Shown when plan API returns progress"}
          </p>
        </div>
      </div>

      <section aria-labelledby="roadmap-heading" className="space-y-4">
        <h2 id="roadmap-heading" className="font-heading text-lg font-bold text-ink">
          Skill roadmap
        </h2>

        {roadmap.length === 0 && (
          <div className={DESIGN_PRESETS.card}>
            <p className="text-sm text-ink-muted">
              No personalized study path returned yet. Complete a quiz or wait for difference-plan
              data from the App API.
            </p>
          </div>
        )}

        <div className="space-y-3" role="listbox" aria-label="Skills on your path">
          {roadmap.map((sk, idx) => {
            const badge = STATUS_BADGES[sk.status];
            const isCurrent = sk.id === selectedSkillId;
            return (
              <div
                key={sk.id}
                role="option"
                tabIndex={0}
                aria-selected={isCurrent}
                onClick={() => setSelectedSkillId(sk.id)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    setSelectedSkillId(sk.id);
                  }
                }}
                className={`${DESIGN_PRESETS.card} cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-focus-ring ${
                  isCurrent ? "border-secondary ring-1 ring-secondary/20" : ""
                }`}
              >
                {/* Header row */}
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-3">
                    <span className="flex size-7 items-center justify-center rounded-full bg-slate-100 font-mono text-xs font-bold text-slate-700">
                      0{idx + 1}
                    </span>
                    <h3 className="font-heading text-base font-bold text-slate-900">{sk.name}</h3>
                  </div>

                  <div className="flex items-center gap-2">
                    <span
                      className={`rounded-full px-3 py-0.5 text-xs font-semibold border ${badge.bg} ${badge.text} ${badge.border}`}
                    >
                      {sk.status}
                    </span>
                    <span className="text-xs font-mono font-bold text-slate-600">
                      Level {sk.level} of 5
                    </span>
                  </div>
                </div>

                {/* Progress bar */}
                <div className="mt-3 h-2 w-full overflow-hidden rounded-full bg-slate-100">
                  <div
                    className="h-full rounded-full bg-secondary transition-all duration-300"
                    style={{ width: `${(sk.level / 5) * 100}%` }}
                  />
                </div>

                <p className="mt-2.5 text-xs text-slate-600 leading-relaxed">{sk.reason}</p>

                {isCurrent && (
                  <div className="mt-4 pt-3 border-t border-border">
                    <p className="text-xs font-semibold uppercase tracking-wide text-ink-muted mb-2">
                      Next steps
                    </p>
                    <div className="grid grid-cols-2 gap-2 lg:grid-cols-4">
                      {sk.bookChapter.manualId ? (
                        <Link
                          to="/manuals/$manualId"
                          params={{ manualId: sk.bookChapter.manualId }}
                          className="flex items-center gap-2 rounded-control border border-border bg-surface-sunken p-2.5 text-sm hover:border-secondary"
                          onClick={(e) => e.stopPropagation()}
                        >
                          <BookOpen size={16} className="text-secondary shrink-0" aria-hidden />
                          <span className="truncate font-semibold text-ink">Read</span>
                        </Link>
                      ) : (
                        <Link
                          to="/manuals"
                          className="flex items-center gap-2 rounded-control border border-border bg-surface-sunken p-2.5 text-sm hover:border-secondary"
                          onClick={(e) => e.stopPropagation()}
                        >
                          <BookOpen size={16} className="text-secondary shrink-0" aria-hidden />
                          <span className="truncate font-semibold text-ink">Read</span>
                        </Link>
                      )}
                      <Link
                        to="/learn/micro"
                        className="flex items-center gap-2 rounded-control border border-border bg-surface-sunken p-2.5 text-sm hover:border-secondary"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <Video size={16} className="text-ink-muted shrink-0" aria-hidden />
                        <span className="truncate font-semibold text-ink">Watch</span>
                      </Link>
                      <Link
                        to="/learn/coach"
                        className="flex items-center gap-2 rounded-control border border-border bg-surface-sunken p-2.5 text-sm hover:border-secondary"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <MessageCircle size={16} className="text-ink-muted shrink-0" aria-hidden />
                        <span className="truncate font-semibold text-ink">Practice</span>
                      </Link>
                      <Link
                        to="/active-quizzes"
                        className={
                          DESIGN_PRESETS.btnPrimary +
                          " flex items-center justify-center gap-2 text-sm"
                        }
                        onClick={(e) => e.stopPropagation()}
                      >
                        <Trophy size={16} aria-hidden />
                        <span>{sk.quizScore != null ? `${sk.quizScore}%` : "Quiz"}</span>
                      </Link>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </section>

      {/* Clean Visual Learning Map (4 Aligned Columns) */}
      {selectedSkill && (
        <section
          aria-labelledby="map-heading"
          className="rounded-2xl border border-slate-200 bg-surface p-6 shadow-xs space-y-4"
        >
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
            <div>
              <h2 id="map-heading" className="font-heading text-lg font-bold text-slate-900">
                Visual Learning Map
              </h2>
              <p className="text-xs text-slate-600 mt-0.5">
                Select any skill above to inspect how curriculum standards connect into learning
                resources and certified mastery proof.
              </p>
            </div>
            <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-700">
              Active Focus: {selectedSkill.name}
            </span>
          </div>

          {/* 4 Aligned Columns with clear spacing */}
          <div className="grid grid-cols-1 gap-4 tablet:grid-cols-4 pt-2">
            {/* Column 1: Course Skills */}
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-3">
              <div className="text-xs font-bold uppercase tracking-wider text-slate-500">
                1. Course Skill
              </div>
              <div className="rounded-lg border-2 border-secondary bg-white p-3 shadow-xs">
                <div className="text-xs font-bold text-slate-900">{selectedSkill.name}</div>
                <div className="text-xs font-mono font-semibold text-secondary mt-1">
                  Level {selectedSkill.level} of 5 · {selectedSkill.status}
                </div>
              </div>
            </div>

            {/* Column 2: Lessons & Textbooks */}
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-3">
              <div className="text-xs font-bold uppercase tracking-wider text-slate-500">
                2. Textbook & Lesson
              </div>
              <Link
                to="/manuals/$manualId"
                params={{ manualId: selectedSkill.bookChapter.manualId }}
                className="block rounded-lg border border-slate-200 bg-white p-3 hover:border-secondary transition shadow-xs group"
              >
                <div className="text-xs font-bold text-slate-900 group-hover:text-secondary">
                  {selectedSkill.bookChapter.title}
                </div>
                <div className="text-xs text-slate-500 mt-1">
                  Theory, diagrams & worked problems
                </div>
              </Link>
            </div>

            {/* Column 3: Interactive Practice */}
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-3">
              <div className="text-xs font-bold uppercase tracking-wider text-slate-500">
                3. Interactive Practice
              </div>
              <Link
                to="/learn/coach"
                className="block rounded-lg border border-slate-200 bg-white p-3 hover:border-secondary transition shadow-xs group"
              >
                <div className="text-xs font-bold text-slate-900 group-hover:text-secondary">
                  Ask Vidura: {selectedSkill.coachTopic}
                </div>
                <div className="text-xs text-slate-500 mt-1">Multi-turn guided ladder practice</div>
              </Link>
            </div>

            {/* Column 4: Mastery Proof */}
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-3">
              <div className="text-xs font-bold uppercase tracking-wider text-slate-500">
                4. Mastery Proof
              </div>
              <Link
                to="/active-quizzes"
                className="block rounded-lg border border-slate-200 bg-white p-3 hover:border-secondary transition shadow-xs group"
              >
                <div className="text-xs font-bold text-slate-900 group-hover:text-secondary">
                  Verified Quiz Check
                </div>
                <div className="text-xs text-emerald-700 font-semibold mt-1">
                  {selectedSkill.quizScore !== undefined
                    ? "✓ Credential Recorded"
                    : "Pending Assessment"}
                </div>
              </Link>
            </div>
          </div>

          {/* Quiet Verifiable Record Link */}
          <div className="flex items-center justify-between pt-4 border-t border-slate-100 text-xs">
            <span className="text-slate-500">
              Curriculum alignments are cryptographically backed by learning evidence records.
            </span>
            <a
              href="/api/v1/ld/graph"
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 font-semibold text-secondary hover:underline"
            >
              <Download size={13} />
              <span>Download Verifiable Mastery Record</span>
            </a>
          </div>
        </section>
      )}
    </div>
  );
}
