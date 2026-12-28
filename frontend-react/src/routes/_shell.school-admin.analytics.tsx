import { useEffect, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { Download, TrendingUp, Award, Users, BookOpen, GraduationCap } from "lucide-react";
import { t } from "@/i18n";
import { downloadBlob } from "@/lib/download";
import { PageHeading } from "@/components/shared/PageHeading";
import { DataTable, type Column } from "@/components/shared/DataTable";
import { EmptyState } from "@/components/shared/EmptyState";
import { api } from "@/lib/api";
import { seedFallbackEnabled } from "@/lib/seedFallback";
import { DESIGN_PRESETS } from "@/lib/designSystem";

export const Route = createFileRoute("/_shell/school-admin/analytics")({
  head: () => ({
    meta: [
      { title: "Institutional Analytics Dashboard" + t("app.titleSuffix") },
      {
        name: "description",
        content: "School-wide grade performance, faculty engagement, and learning analytics.",
      },
      { property: "og:title", content: "Institutional Analytics Dashboard" + t("app.titleSuffix") },
      {
        property: "og:description",
        content: "School-wide grade performance, faculty engagement, and learning analytics.",
      },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: AdminAnalyticsDashboardPage,
});

interface GradeMetric {
  code: string;
  grade: string;
  leadTeacher: string;
  students: number;
  avgScore: number;
  passRate: number | null;
  status: "Exceeding" | "On Track" | "Needs Attention";
}

interface FacultyMetric {
  id: string;
  name: string;
  grade: string;
  turnaroundHours: string;
  feedbackGiven: number;
  activeRate: string;
}

export function AdminAnalyticsDashboardPage() {
  const [loading, setLoading] = useState(true);
  const [selectedGrade, setSelectedGrade] = useState("all");
  const [liveKpis, setLiveKpis] = useState<{
    learnerCount: number;
    attemptCount: number;
    avgPercent: number;
    passCount: number;
  } | null>(null);
  const [liveGrades, setLiveGrades] = useState<GradeMetric[] | null>(null);
  const [liveFaculty, setLiveFaculty] = useState<FacultyMetric[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([
      api.get<any>("/api/v1/app/analytics"),
      api.get<{ students?: any[] }>("/api/v1/app/students"),
      api.get<{ teachers?: any[]; staff?: any[] }>("/api/v1/app/teachers"),
      api.get<any>("/api/v1/app/classes"),
    ])
      .then(([analyticsRes, studentsRes, teachersRes, classesRes]) => {
        if (!active) return;
        setLoadError(null);
        const dash = analyticsRes?.dashboard || analyticsRes?.tenant || analyticsRes || {};
        const learnerCount = Number(
          dash.learner_count ?? dash.learners ?? studentsRes?.students?.length ?? 0,
        );
        const attemptCount = Number(dash.attempt_count ?? dash.attempts ?? 0);
        const avgPercent = Number(dash.avg_percent ?? dash.average_percent ?? dash.avg_score ?? 0);
        const passCount = Number(dash.pass_count ?? dash.passes ?? 0);
        setLiveKpis({ learnerCount, attemptCount, avgPercent, passCount });

        const classes = Array.isArray(classesRes)
          ? classesRes
          : Array.isArray(classesRes?.classes)
            ? classesRes.classes
            : [];
        if (classes.length > 0) {
          setLiveGrades(
            classes.map((c: any, idx: number) => {
              const students = Number(c.student_count ?? c.students?.length ?? 0);
              const avgScore = Number(c.avg_score ?? c.average ?? avgPercent ?? 0);
              const passRate = c.pass_rate == null || c.pass_rate === "" ? null : Number(c.pass_rate);
              const status: GradeMetric["status"] =
                avgScore >= 90 ? "Exceeding" : avgScore >= 75 ? "On Track" : "Needs Attention";
              return {
                code: String(c.code || c.class_code || `CLS-${idx + 1}`),
                grade: String(c.name || c.title || c.grade || `Class ${idx + 1}`),
                leadTeacher: String(c.lead_teacher || c.teacher_name || "—"),
                students,
                avgScore: Math.round(avgScore),
                passRate: passRate == null || Number.isNaN(passRate) ? null : Math.round(passRate),
                status,
              };
            }),
          );
        } else if (!seedFallbackEnabled()) {
          setLiveGrades([]);
        }

        const teachers = Array.isArray(teachersRes?.teachers)
          ? teachersRes!.teachers
          : Array.isArray(teachersRes?.staff)
            ? teachersRes!.staff
            : Array.isArray(teachersRes)
              ? teachersRes
              : [];
        if (teachers.length > 0) {
          setLiveFaculty(
            teachers.map((trow: any, idx: number) => ({
              id: String(trow.id || `TCH-${idx + 1}`),
              name: String(trow.name || trow.display_name || "Teacher"),
              grade: String(trow.grade || trow.class_name || "—"),
              turnaroundHours: String(trow.turnaround_hours || trow.turnaround || "—"),
              feedbackGiven: Number(trow.feedback_given ?? trow.feedback ?? 0),
              activeRate: String(trow.active_rate || "—"),
            })),
          );
        } else if (!seedFallbackEnabled()) {
          setLiveFaculty([]);
        }
      })
      .catch(() => {
        if (!active) return;
        setLoadError("Analytics could not be loaded. Figures below are not live results.");
        setLiveKpis(null);
        setLiveGrades([]);
        setLiveFaculty([]);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const seedGradeMetrics: GradeMetric[] = [
    {
      code: "RHS-C01",
      grade: "Grade 1",
      leadTeacher: "Ananya Roy",
      students: 22,
      avgScore: 92,
      passRate: 95,
      status: "Exceeding",
    },
    {
      code: "RHS-C02",
      grade: "Grade 2",
      leadTeacher: "Vikram Sen",
      students: 22,
      avgScore: 88,
      passRate: 91,
      status: "On Track",
    },
    {
      code: "RHS-C03",
      grade: "Grade 3",
      leadTeacher: "Sunita Rao",
      students: 22,
      avgScore: 89,
      passRate: 93,
      status: "On Track",
    },
    {
      code: "RHS-C04",
      grade: "Grade 4",
      leadTeacher: "Deepak Joshi",
      students: 22,
      avgScore: 84,
      passRate: 88,
      status: "On Track",
    },
    {
      code: "RHS-C05",
      grade: "Grade 5",
      leadTeacher: "Kavita Menon",
      students: 22,
      avgScore: 86,
      passRate: 90,
      status: "On Track",
    },
    {
      code: "RHS-C06",
      grade: "Grade 6",
      leadTeacher: "Manoj Verma",
      students: 22,
      avgScore: 81,
      passRate: 85,
      status: "On Track",
    },
    {
      code: "RHS-C07",
      grade: "Grade 7",
      leadTeacher: "Shreya Nair",
      students: 22,
      avgScore: 83,
      passRate: 87,
      status: "On Track",
    },
    {
      code: "RHS-C08",
      grade: "Grade 8",
      leadTeacher: "Priya Sharma",
      students: 22,
      avgScore: 89,
      passRate: 92,
      status: "Exceeding",
    },
    {
      code: "RHS-C09",
      grade: "Grade 9",
      leadTeacher: "Rajesh Iyer",
      students: 22,
      avgScore: 79,
      passRate: 82,
      status: "Needs Attention",
    },
    {
      code: "RHS-C10",
      grade: "Grade 10",
      leadTeacher: "Meenakshi Das",
      students: 22,
      avgScore: 91,
      passRate: 94,
      status: "Exceeding",
    },
  ];

  const seedFacultyMetrics: FacultyMetric[] = [
    {
      id: "TCH-01",
      name: "Ananya Roy",
      grade: "Grade 1",
      turnaroundHours: "0.8 hrs",
      feedbackGiven: 84,
      activeRate: "99%",
    },
    {
      id: "TCH-02",
      name: "Vikram Sen",
      grade: "Grade 2",
      turnaroundHours: "1.2 hrs",
      feedbackGiven: 76,
      activeRate: "96%",
    },
    {
      id: "TCH-03",
      name: "Sunita Rao",
      grade: "Grade 3",
      turnaroundHours: "1.5 hrs",
      feedbackGiven: 81,
      activeRate: "95%",
    },
    {
      id: "TCH-04",
      name: "Deepak Joshi",
      grade: "Grade 4",
      turnaroundHours: "2.1 hrs",
      feedbackGiven: 69,
      activeRate: "93%",
    },
    {
      id: "TCH-05",
      name: "Kavita Menon",
      grade: "Grade 5",
      turnaroundHours: "1.4 hrs",
      feedbackGiven: 78,
      activeRate: "97%",
    },
    {
      id: "TCH-06",
      name: "Manoj Verma",
      grade: "Grade 6",
      turnaroundHours: "1.9 hrs",
      feedbackGiven: 72,
      activeRate: "92%",
    },
    {
      id: "TCH-07",
      name: "Shreya Nair",
      grade: "Grade 7",
      turnaroundHours: "1.6 hrs",
      feedbackGiven: 75,
      activeRate: "94%",
    },
    {
      id: "TCH-08",
      name: "Priya Sharma",
      grade: "Grade 8",
      turnaroundHours: "0.9 hrs",
      feedbackGiven: 94,
      activeRate: "100%",
    },
    {
      id: "TCH-09",
      name: "Rajesh Iyer",
      grade: "Grade 9",
      turnaroundHours: "2.4 hrs",
      feedbackGiven: 65,
      activeRate: "90%",
    },
    {
      id: "TCH-10",
      name: "Meenakshi Das",
      grade: "Grade 10",
      turnaroundHours: "1.1 hrs",
      feedbackGiven: 91,
      activeRate: "98%",
    },
  ];

  const gradeMetrics =
    liveGrades !== null
      ? liveGrades
      : seedFallbackEnabled()
        ? seedGradeMetrics
        : [];
  const facultyMetrics =
    liveFaculty !== null
      ? liveFaculty
      : seedFallbackEnabled()
        ? seedFacultyMetrics
        : [];

  const filteredGrades =
    selectedGrade === "all" ? gradeMetrics : gradeMetrics.filter((g) => g.code === selectedGrade);

  const exportCsv = () => {
    const esc = (v: string | number) => `"${String(v).replaceAll('"', '""')}"`;
    const headers = [
      "Class Code",
      "Grade",
      "Lead Teacher",
      "Students",
      "Average Score %",
      "Pass Rate %",
      "Status",
    ];
    const rows = gradeMetrics.map((g) => [
      esc(g.code),
      esc(g.grade),
      esc(g.leadTeacher),
      esc(g.students),
      esc(`${g.avgScore}%`),
      esc(g.passRate == null ? "Not available" : `${g.passRate}%`),
      esc(g.status),
    ]);
    const csvContent = [headers.join(","), ...rows.map((r) => r.join(","))].join("\n");
    downloadBlob(
      new Blob([csvContent], { type: "text/csv;charset=utf-8" }),
      "grade-analytics.csv",
    );
  };

  const exportJson = () => {
    const payload = {
      institution: "School",
      academicYear: "2026–27",
      exportedAt: new Date().toISOString(),
      schoolAvgMastery: `${Math.round(liveKpis?.avgPercent ?? 0)}%`,
      activeLearners: liveKpis?.learnerCount ?? gradeMetrics.reduce((n, g) => n + g.students, 0),
      gradeMetrics,
      facultyMetrics,
    };
    downloadBlob(
      new Blob([JSON.stringify(payload, null, 2)], { type: "application/json;charset=utf-8" }),
      "school-analytics-summary.json",
    );
  };

  const gradeColumns: Column<GradeMetric>[] = [
    {
      key: "code",
      header: "Section",
      cell: (g) => <span className="font-mono text-xs font-semibold text-ink">{g.code}</span>,
    },
    { key: "grade", header: "Grade", cell: (g) => <span className="font-medium text-ink">{g.grade}</span> },
    {
      key: "leadTeacher",
      header: "Lead teacher",
      cell: (g) => <span className="text-ink-muted">{g.leadTeacher}</span>,
    },
    {
      key: "students",
      header: "Students",
      cell: (g) => <span className="font-medium text-ink">{g.students}</span>,
    },
    {
      key: "avgScore",
      header: "Average score",
      cell: (g) => (
        <div className="flex items-center gap-2">
          <div className="h-2 w-16 overflow-hidden rounded-full bg-border" aria-hidden>
            <div className="h-full rounded-full bg-secondary" style={{ width: `${g.avgScore}%` }} />
          </div>
          <span className="text-xs font-semibold text-ink">{g.avgScore}%</span>
        </div>
      ),
    },
    {
      key: "passRate",
      header: "Pass rate",
      cell: (g) => (
        <span className="font-semibold text-ink">{g.passRate == null ? "—" : `${g.passRate}%`}</span>
      ),
    },
    {
      key: "status",
      header: "Status",
      cell: (g) => <span className="text-xs font-semibold text-ink">{g.status}</span>,
    },
  ];

  return (
    <div className={DESIGN_PRESETS.pageContainer}>
      {loadError && (
        <p role="alert" className="rounded-surface border border-border bg-surface px-4 py-3 text-sm text-error">
          {loadError}
        </p>
      )}
      <PageHeading
        text="School analytics"
        context="Grade performance, learner activity, and faculty turnaround from school operations data."
        action={
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={exportCsv}
              className={`${DESIGN_PRESETS.btnSecondary} inline-flex items-center gap-1.5 text-xs`}
            >
              <Download size={14} aria-hidden />
              <span>Export CSV</span>
            </button>
            <button
              type="button"
              onClick={exportJson}
              className={`${DESIGN_PRESETS.btnSecondary} inline-flex items-center gap-1.5 text-xs`}
            >
              <Download size={14} aria-hidden />
              <span>Export JSON</span>
            </button>
          </div>
        }
      />

      <div className={DESIGN_PRESETS.kpiGrid}>
        <article className={DESIGN_PRESETS.kpiCard}>
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
              School avg mastery
            </span>
            <TrendingUp size={16} className="text-ink-muted" aria-hidden />
          </div>
          <p className="mt-2 font-heading text-2xl font-extrabold text-ink">
            {liveKpis ? `${Math.round(liveKpis.avgPercent)}%` : loading ? "…" : "—"}
          </p>
          <span className="text-xs text-ink-muted">
            {liveKpis
              ? `${liveKpis.attemptCount} attempts · ${liveKpis.passCount} passes`
              : "From analytics API"}
          </span>
        </article>

        <article className={DESIGN_PRESETS.kpiCard}>
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
              Active learners
            </span>
            <Users size={16} className="text-ink-muted" aria-hidden />
          </div>
          <p className="mt-2 font-heading text-2xl font-extrabold text-ink">
            {liveKpis
              ? String(liveKpis.learnerCount)
              : gradeMetrics.reduce((n, g) => n + g.students, 0) || (loading ? "…" : "0")}
          </p>
          <span className="text-xs text-ink-muted">From roster and analytics</span>
        </article>

        <article className={DESIGN_PRESETS.kpiCard}>
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
              eBook & lab adoption
            </span>
            <BookOpen size={16} className="text-ink-muted" aria-hidden />
          </div>
          <p className="mt-2 font-heading text-2xl font-extrabold text-ink">—</p>
          <span className="text-xs text-ink-muted">Not available from analytics API yet</span>
        </article>

        <article className={DESIGN_PRESETS.kpiCard}>
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
              Compliance score
            </span>
            <Award size={16} className="text-ink-muted" aria-hidden />
          </div>
          <p className="mt-2 font-heading text-2xl font-extrabold text-ink">—</p>
          <span className="text-xs text-ink-muted">Not available from analytics API yet</span>
        </article>
      </div>

      <section className={`${DESIGN_PRESETS.sectionCard} space-y-4`}>
        <div className="flex flex-col gap-3 border-b border-border pb-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="font-heading text-base font-bold text-ink">Grade performance</h2>
            <p className="text-xs text-ink-muted">Class cohorts currently linked to this school.</p>
          </div>
          <div className="flex items-center gap-2">
            <label htmlFor="grade-filter" className="text-xs font-semibold text-ink-muted">
              Filter grade
            </label>
            <select
              id="grade-filter"
              value={selectedGrade}
              onChange={(e) => setSelectedGrade(e.target.value)}
              className={DESIGN_PRESETS.select + " w-auto min-w-[10rem] text-xs"}
            >
              <option value="all">All grades</option>
              {gradeMetrics.map((g) => (
                <option key={g.code} value={g.code}>
                  {g.grade} ({g.code})
                </option>
              ))}
            </select>
          </div>
        </div>

        <DataTable
          caption="Grade-by-grade academic performance"
          columns={gradeColumns}
          rows={filteredGrades}
          rowKey={(g) => g.code}
          empty={
            <EmptyState
              title="No grade metrics yet"
              help="Class performance appears here once classes and analytics are available."
            />
          }
        />
      </section>

      <section className={`${DESIGN_PRESETS.sectionCard} space-y-4`}>
        <div className="flex flex-col gap-2 border-b border-border pb-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-2">
            <GraduationCap size={18} className="text-ink-muted" aria-hidden />
            <div>
              <h2 className="font-heading text-base font-bold text-ink">
                Faculty engagement & turnaround
              </h2>
              <p className="text-xs text-ink-muted">
                {facultyMetrics.length
                  ? `${facultyMetrics.length} teachers in the current roster.`
                  : "Teachers appear here when the roster is available."}
              </p>
            </div>
          </div>
        </div>

        {facultyMetrics.length === 0 ? (
          <EmptyState
            title="No faculty metrics yet"
            help="Teacher engagement data appears after the faculty roster loads."
          />
        ) : (
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
            {facultyMetrics.map((f) => (
              <div key={f.id} className={`${DESIGN_PRESETS.card} space-y-1.5 p-3.5`}>
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs font-semibold text-ink-muted">{f.id}</span>
                  <span className="text-xs font-medium text-ink-muted">{f.activeRate} active</span>
                </div>
                <h3 className="truncate font-heading text-sm font-bold text-ink">{f.name}</h3>
                <p className="text-xs text-ink-muted">{f.grade}</p>
                <div className="flex items-center justify-between border-t border-border pt-1.5 text-xs text-ink-muted">
                  <span>Avg turnaround</span>
                  <span className="font-semibold text-ink">{f.turnaroundHours}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
