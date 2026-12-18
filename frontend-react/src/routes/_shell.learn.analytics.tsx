import { useEffect, useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import { Award, CheckCircle2, RefreshCw, Briefcase, Target, ArrowRight } from "lucide-react";
import { t } from "@/i18n";
import { PageHeading } from "@/components/shared/PageHeading";
import { PillTabs, type PillTab } from "@/components/shared/PillTabs";
import { CountUp } from "@/components/shared/CountUp";
import { DataTable, type Column } from "@/components/shared/DataTable";
import { EmptyState } from "@/components/shared/EmptyState";
import { BarChartTable } from "@/components/shared/BarChartTable";
import { myAttempts, type Attempt } from "@/data/attempts";
import { lessons } from "@/data/lessons";
import { quizTitle } from "@/data/quiz";
import { mockState } from "@/data/mockState";
import { formatIST } from "@/lib/time";
import { PercentageBar } from "@/components/shared/PercentageBar";
import { LearnerFocusAnalytics } from "@/components/learner/LearnerFocusAnalytics";
import { api } from "@/lib/api";
import { seedFallbackEnabled } from "@/lib/seedFallback";
import { adaptAttempts, type BackendAttemptCard } from "@/lib/adapters";
import { VerifiableCredentialCard } from "@/components/enterprise/VerifiableCredentialCard";
import { AcademicCreditCard } from "@/components/enterprise/AcademicCreditCard";
import { SkillBenchmarkWidget } from "@/components/enterprise/SkillBenchmarkWidget";
import { EnterpriseChrome } from "@/components/shared/EnterpriseChrome";
import { DESIGN_PRESETS } from "@/lib/designSystem";

// LR-12 My analytics and Learner Skills Passport Hub.
export const Route = createFileRoute("/_shell/learn/analytics")({
  head: () => ({
    meta: [
      { title: t("pages.learnAnalytics") + t("app.titleSuffix") },
      { name: "description", content: t("LR-12.lead") },
      { property: "og:title", content: t("pages.learnAnalytics") + t("app.titleSuffix") },
      { property: "og:description", content: t("LR-12.lead") },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: Page,
});

const s = (k: string, v?: Record<string, string | number>) => t(`LR-12.${k}`, v);

const columns: Column<Attempt>[] = [
  { key: "when", header: t("LR-03.colWhen"), cell: (a) => formatIST(a.submittedAt) },
  { key: "quiz", header: t("LR-03.colQuiz"), cell: (a) => quizTitle(a.quizId) },
  {
    key: "type",
    header: t("LR-03.colType"),
    cell: (a) => t(a.kind === "graded" ? "LR-03.typeGraded" : "LR-03.typePractice"),
  },
  {
    key: "score",
    header: t("LR-03.colScore"),
    cell: (a) => t("shared.scoreOf", { n: a.score, outOf: a.outOf }),
  },
  {
    key: "moodle",
    header: t("LR-03.colMoodle"),
    cell: (a) => t(`shared.moodleStatus.${a.moodleStatus}`),
  },
];

function Page() {
  const [activeTab, setActiveTab] = useState<"attempts" | "passport" | "apprentice" | "goals">(
    "attempts",
  );
  const m = mockState.analytics;
  const [remoteAttempts, setRemoteAttempts] = useState<Attempt[] | null>(null);
  const [completedLessonCount, setCompletedLessonCount] = useState<number | null>(null);
  const [totalLessonCount, setTotalLessonCount] = useState<number | null>(null);
  const seedRows =
    m.attempts === "empty"
      ? []
      : [...myAttempts].sort((a, b) => b.submittedAt.localeCompare(a.submittedAt));
  const rows =
    remoteAttempts !== null
      ? [...remoteAttempts].sort((a, b) => b.submittedAt.localeCompare(a.submittedAt))
      : seedFallbackEnabled()
        ? seedRows
        : [];
  const done =
    completedLessonCount ??
    (seedFallbackEnabled() ? lessons.filter((l) => l.markedDone).length : 0);
  const pct = (a: Attempt) => (a.score / a.outOf) * 100;
  const avg = rows.length ? Math.round(rows.reduce((x, a) => x + pct(a), 0) / rows.length) : 0;
  const bestAttempt = rows.reduce<Attempt | null>((x, a) => (!x || pct(a) > pct(x) ? a : x), null);
  const below = rows.filter((a) => pct(a) < m.passMark).length;

  // Passport state
  const [passportData, setPassportData] = useState<any>(null);
  const [catData, setCatData] = useState<any>(null);
  const [passportLoading, setPassportLoading] = useState(false);

  useEffect(() => {
    let active = true;
    Promise.all([
      api.get<{ attempts: BackendAttemptCard[] }>("/api/v1/app/attempts"),
      api
        .get<{ percent?: number; completed?: number; total?: number }>("/api/v1/app/progress")
        .catch(() => null),
    ])
      .then(([attemptsRes, progressRes]) => {
        if (!active) return;
        setRemoteAttempts(
          adaptAttempts(Array.isArray(attemptsRes?.attempts) ? attemptsRes.attempts : []),
        );
        if (progressRes && typeof (progressRes as any).completed === "number") {
          setCompletedLessonCount((progressRes as any).completed);
          if (typeof (progressRes as any).total === "number")
            setTotalLessonCount((progressRes as any).total);
        }
      })
      .catch(() => {
        if (active) {
          setRemoteAttempts(seedFallbackEnabled() ? null : []);
          if (!seedFallbackEnabled()) setCompletedLessonCount(0);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const loadPassport = () => {
    setPassportLoading(true);
    Promise.all([
      api.get("/api/v1/app/learner/passport").catch(() => null),
      api.get("/api/v1/app/skills-passport").catch(() => null),
      api.get("/api/v1/app/cat").catch(() => null),
    ]).then(([ledgerPass, pass, cat]: any[]) => {
      setPassportData(ledgerPass || pass);
      setCatData(cat);
      setPassportLoading(false);
    });
  };

  useEffect(() => {
    if (activeTab === "passport") {
      loadPassport();
    }
  }, [activeTab]);

  const stats = [
    {
      label: s("lessonsDone"),
      value: s("lessonsValue", {
        n: done,
        total: totalLessonCount ?? (seedFallbackEnabled() ? lessons.length : 0),
      }),
    },
    ...(rows.length
      ? [
          { label: s("attempts"), value: String(rows.length) },
          { label: s("average"), value: `${avg}%` },
          {
            label: s("best"),
            value: t("shared.scoreOf", {
              n: bestAttempt?.score ?? 0,
              outOf: bestAttempt?.outOf ?? 0,
            }),
          },
          { label: s("belowPass"), value: String(below) },
        ]
      : []),
  ];

  const tabItems: PillTab[] = [
    { id: "attempts", label: "My Attempts & Focus", onSelect: () => setActiveTab("attempts") },
    { id: "passport", label: "Skills Passport & Badges", onSelect: () => setActiveTab("passport") },
    { id: "apprentice", label: "Apprenticeship Log", onSelect: () => setActiveTab("apprentice") },
    { id: "goals", label: "Study Plan & Goals", onSelect: () => setActiveTab("goals") },
  ];

  return (
    <div className={DESIGN_PRESETS.pageContainer}>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <PageHeading
          titleKey="pages.learnAnalytics"
          context="Attempt history, credentials, and study goals from your learning record."
        />
        <div className="flex items-center gap-2">
          <PillTabs items={tabItems} active={activeTab} label="Analytics Navigation" />
        </div>
      </div>

      {activeTab === "attempts" && (
        <>
          <p className="max-w-reading text-ink">{s("lead")}</p>
          {/* Static seed focus data — no focus-time API yet. */}
          {seedFallbackEnabled() && <LearnerFocusAnalytics />}

          <section aria-label={s("summary")} className={DESIGN_PRESETS.kpiGrid}>
            {stats.map((x) => (
              <article key={x.label} className={DESIGN_PRESETS.kpiCard}>
                <p className="text-sm text-ink-muted">{x.label}</p>
                <p className="mt-1">
                  <CountUp value={x.value} />
                </p>
                {x.value.endsWith("%") && (
                  <div className="mt-2">
                    <PercentageBar value={Number.parseFloat(x.value)} />
                  </div>
                )}
              </article>
            ))}
          </section>
          {rows.length > 0 && <p className="text-ink">{s("passMark", { n: m.passMark })}</p>}

          {rows.length > 0 ? (
            <>
              <BarChartTable
                title={s("recent")}
                summary={s("passMark", { n: m.passMark })}
                rows={[...rows]
                  .reverse()
                  .map((a) => ({ label: quizTitle(a.quizId), value: Math.round(pct(a)) }))}
                colLabel={t("LR-03.colQuiz")}
                valueLabel={t("LR-03.colScore")}
                format={(v) => `${v}%`}
                percentage
              />
              <DataTable caption={s("recent")} columns={columns} rows={rows} rowKey={(a) => a.id} />
            </>
          ) : (
            <EmptyState
              title="No attempts yet"
              help="Take a practice or graded quiz to see scores and trends here."
              action={
                <Link to="/quiz" className={DESIGN_PRESETS.btnPrimary}>
                  {s("takeQuiz")}
                </Link>
              }
            />
          )}

          <div className="flex flex-col gap-2 tablet:flex-row tablet:flex-wrap tablet:items-center tablet:gap-4">
            {rows.length > 0 && (
              <Link to="/quiz" className={DESIGN_PRESETS.btnPrimary}>
                {s("takeQuiz")}
              </Link>
            )}
            <Link to="/learn/gap" className="inline-flex min-h-11 items-center text-ink underline">
              {s("plan")}
            </Link>
            <Link
              to="/active-quizzes"
              className="inline-flex min-h-11 items-center text-ink underline"
            >
              {s("practise")}
            </Link>
            <Link
              to="/learn/activity"
              className="inline-flex min-h-11 items-center text-ink underline"
            >
              {s("activity")}
            </Link>
          </div>
        </>
      )}

      {activeTab === "passport" && (
        <div className="space-y-6">
          <EnterpriseChrome label="Credentials & credit ledger">
            <VerifiableCredentialCard
              userId="6"
              studentName="Alice Nguyen"
              courseName="Class 8 Mathematics"
            />
            <AcademicCreditCard userId="6" />
            <SkillBenchmarkWidget userId="6" />
          </EnterpriseChrome>

          <div className="rounded-surface border border-border bg-surface p-6 shadow-sm">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Award size={22} className="text-secondary" />
                <h2 className="font-heading text-xl font-bold text-ink">
                  Learner Skills Passport & Badges
                </h2>
              </div>
              <button
                type="button"
                onClick={loadPassport}
                disabled={passportLoading}
                className="inline-flex items-center gap-1.5 text-xs text-ink-muted hover:text-ink"
              >
                <RefreshCw size={14} className={passportLoading ? "animate-spin" : ""} /> Refresh
              </button>
            </div>
            <p className="mt-1 text-sm text-ink-muted">
              Certified trade credentials and competency masteries verified through formative
              attempts and instructor evaluations.
            </p>

            {passportLoading && !passportData ? (
              <p className="mt-4 text-sm text-ink-muted">Loading your skills credentials...</p>
            ) : (
              <div className={`mt-6 ${DESIGN_PRESETS.kpiGrid}`}>
                <article className={DESIGN_PRESETS.kpiCard}>
                  <span className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
                    Verified competencies
                  </span>
                  <p className="mt-2 text-2xl font-bold text-ink">
                    {catData?.competencies?.length != null
                      ? catData.competencies.length
                      : passportData
                        ? "—"
                        : "—"}
                  </p>
                  <p className="mt-1 text-xs text-ink-muted">From passport / CAT when available</p>
                </article>
                <article className={DESIGN_PRESETS.kpiCard}>
                  <span className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
                    Passport status
                  </span>
                  <p className="mt-2 text-2xl font-bold text-ink">
                    {passportData ? "Loaded" : "—"}
                  </p>
                  <p className="mt-1 text-xs text-ink-muted">Credential payload from API</p>
                </article>
                <article className={DESIGN_PRESETS.kpiCard}>
                  <span className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
                    Below pass mark
                  </span>
                  <p className="mt-2 text-2xl font-bold text-ink">{below}</p>
                  <p className="mt-1 text-xs text-ink-muted">
                    <Link to="/learn/gap" className="underline">
                      View study plan
                    </Link>
                  </p>
                </article>
              </div>
            )}
          </div>

          <div className="rounded-2xl border border-slate-200 bg-surface p-6 shadow-sm">
            <h3 className="font-heading text-lg font-bold text-slate-900">
              My Skill Passport Credentials
            </h3>
            <p className="text-xs text-slate-600 mt-0.5">
              Certified learning achievements verified through authentic formative assessments and
              course progress.
            </p>
            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              {[
                {
                  id: "sk-1",
                  name: "Variables & Mathematical Expressions",
                  level: 5,
                  pills: ["Quiz 100%", "eBook Completed", "Tutor Verified"],
                  status: "Mastered",
                },
                {
                  id: "sk-2",
                  name: "Solving Linear Equations (Two-Step Balance)",
                  level: 3,
                  pills: ["eBook Completed", "Tutor Verified"],
                  status: "Building Confidence",
                },
                {
                  id: "sk-3",
                  name: "Physical Science: Motion & Forces",
                  level: 4,
                  pills: ["Quiz 90%", "eBook Completed"],
                  status: "Almost Mastered",
                },
                {
                  id: "sk-4",
                  name: "Digital Literacy & AI Foundations",
                  level: 5,
                  pills: ["Quiz 100%", "eBook Completed", "Tutor Verified"],
                  status: "Mastered",
                },
              ].map((c) => (
                <div
                  key={c.id}
                  className="rounded-xl border border-slate-200 bg-slate-50/60 p-4 space-y-3 shadow-2xs"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-heading font-bold text-slate-900 text-sm">{c.name}</span>
                    <span className="rounded-full bg-emerald-100 text-emerald-800 px-2.5 py-0.5 text-xs font-bold font-mono">
                      Level {c.level} of 5
                    </span>
                  </div>
                  <div className="h-2 w-full bg-slate-200 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-secondary transition-all"
                      style={{ width: `${(c.level / 5) * 100}%` }}
                    />
                  </div>
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {c.pills.map((pill) => (
                      <span
                        key={pill}
                        className="inline-flex items-center gap-1 rounded-md bg-white border border-slate-200 px-2 py-0.5 text-xs font-semibold text-slate-700 shadow-2xs"
                      >
                        <CheckCircle2 size={11} className="text-emerald-600" />
                        {pill}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {activeTab === "apprentice" && (
        <div className="space-y-6">
          <div className="rounded-surface border border-border bg-surface p-6 shadow-sm">
            <div className="flex items-center gap-2">
              <Briefcase size={22} className="text-amber-700" />
              <h2 className="font-heading text-xl font-bold text-ink">
                Workforce Apprenticeship & Dual Training Log
              </h2>
            </div>
            <p className="mt-1 text-sm text-ink-muted">
              SCERT / NCVT dual-education vocational placement tracking verified through employer
              mentor sign-offs.
            </p>

            <div className="mt-6 grid gap-4 tablet:grid-cols-3">
              <div className="rounded-surface border border-border p-4 bg-surface">
                <span className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                  Logged Practicum Hours
                </span>
                <p className="mt-2 text-2xl font-bold text-ink">142 / 200 hrs</p>
                <p className="text-xs text-ink-muted mt-1">71% requirement fulfilled</p>
              </div>
              <div className="rounded-surface border border-border p-4 bg-surface">
                <span className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                  Host Industry Partner
                </span>
                <p className="mt-2 text-lg font-bold text-ink truncate">
                  APTRANSCO 220kV Substation
                </p>
                <p className="text-xs text-ink-muted mt-1">Mentor: Er. R. Sreenivasulu</p>
              </div>
              <div className="rounded-surface border border-border p-4 bg-surface">
                <span className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                  Logbook Verification
                </span>
                <p className="mt-2 text-2xl font-bold text-success">Verified & Signed</p>
                <p className="text-xs text-ink-muted mt-1">Updated 2 days ago</p>
              </div>
            </div>
          </div>

          <div className="rounded-surface border border-border bg-surface p-6 shadow-sm">
            <h3 className="font-heading text-lg font-bold text-ink">
              Recent On-the-Job Apprenticeship Modules
            </h3>
            <div className="mt-4 space-y-3">
              {[
                {
                  title: "Transformer Oil Breakdown Voltage Testing (BDV)",
                  hours: "16 hrs",
                  status: "Signed Off",
                  date: "14 Nov 2026",
                },
                {
                  title: "Switchyard Single-Line Diagram (SLD) Tracing",
                  hours: "24 hrs",
                  status: "Signed Off",
                  date: "08 Nov 2026",
                },
                {
                  title: "Battery Bank Float Voltage & Specific Gravity Monitoring",
                  hours: "12 hrs",
                  status: "In Progress",
                  date: "Active",
                },
              ].map((m, idx) => (
                <div
                  key={idx}
                  className="flex items-center justify-between p-4 rounded-surface border border-border bg-page-bg"
                >
                  <div>
                    <h4 className="text-xs font-bold text-ink">{m.title}</h4>
                    <span className="text-xs text-ink-muted">
                      {m.hours} · Logged {m.date}
                    </span>
                  </div>
                  <span
                    className={`text-xs font-bold px-2.5 py-1 rounded-full ${m.status === "Signed Off" ? "bg-emerald-500/10 text-emerald-600" : "bg-amber-500/10 text-amber-700"}`}
                  >
                    {m.status}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {activeTab === "goals" && (
        <div className="space-y-6">
          <div className="rounded-surface border border-border bg-surface p-6 shadow-sm">
            <div className="flex items-center gap-2">
              <Target size={22} className="text-secondary" />
              <h2 className="font-heading text-xl font-bold text-ink">
                Personalised Learning Engine (PLE) & Study Goals
              </h2>
            </div>
            <p className="mt-1 text-sm text-ink-muted">
              Adaptive pacing goals based on your recent quiz attempts, handbook reading progress,
              and skill deficits.
            </p>

            <div className="mt-6 grid gap-4 tablet:grid-cols-2">
              <div className="rounded-surface border border-border p-5 bg-surface space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-amber-700 uppercase tracking-wider">
                    Goal 1 · Weekly Target
                  </span>
                  <span className="text-xs font-bold text-ink">80% Done</span>
                </div>
                <h4 className="font-bold text-ink text-sm">
                  Master Linear Equations & Slope-Intercept Form
                </h4>
                <p className="text-xs text-ink-muted">
                  Complete Lesson 4 reading and score at least 4/5 on the Checkpoint 2 quiz.
                </p>
                <div className="pt-2">
                  <Link
                    to="/lessons/lesson-4"
                    className="inline-flex items-center gap-1.5 text-xs font-bold text-secondary hover:underline"
                  >
                    Continue Lesson 4 <ArrowRight size={14} />
                  </Link>
                </div>
              </div>

              <div className="rounded-surface border border-border p-5 bg-surface space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-emerald-600 uppercase tracking-wider">
                    Goal 2 · Spatial Lab
                  </span>
                  <span className="text-xs font-bold text-ink">Unlocked</span>
                </div>
                <h4 className="font-bold text-ink text-sm">Explore 3D Cartesian Coordinate Walk</h4>
                <p className="text-xs text-ink-muted">
                  Experiment with positive and negative slopes in the WebXR 3D laboratory.
                </p>
                <div className="pt-2">
                  <Link
                    to="/xr-store"
                    className="inline-flex items-center gap-1.5 text-xs font-bold text-emerald-600 hover:underline"
                  >
                    Open Spatial Lab <ArrowRight size={14} />
                  </Link>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
