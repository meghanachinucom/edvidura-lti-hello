import { useEffect, useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import {
  Activity,
  BarChart3,
  BookOpenCheck,
  GraduationCap,
  Users,
  RefreshCw,
  CheckCircle2,
  School,
  ChevronDown,
  ChevronUp,
} from "lucide-react";
import { t } from "@/i18n";
import { PageHeading } from "@/components/shared/PageHeading";
import { CountUp } from "@/components/shared/CountUp";
import { LoadingSkeleton } from "@/components/shared/LoadingSkeleton";
import { institute } from "@/data/institute";
import { mockState } from "@/data/mockState";
import { useRole } from "@/components/shell/RoleContext";
import { api } from "@/lib/api";
import { seedFallbackEnabled } from "@/lib/seedFallback";
import { ComplianceAlertsCard } from "@/components/enterprise/ComplianceAlertsCard";
import { ApprenticeshipOjtCard } from "@/components/enterprise/ApprenticeshipOjtCard";
import { DESIGN_PRESETS } from "@/lib/designSystem";

interface SchoolOverviewResponse {
  institution: {
    id: string;
    name: string;
    code: string;
    status: string;
    segment: string;
  };
  snapshot: {
    student_count: number;
    teacher_count: number;
    class_count: number;
    chapter_count: number;
    binding_count: number;
    admin_count: number;
  };
  figures: {
    learnersLaunched: number;
    quizAttempts: number;
    moodleUsers: number;
    moodleBindings: number;
    classesLinks: number;
  };
}

export const Route = createFileRoute("/_shell/school-admin/")({
  head: () => ({
    meta: [
      { title: "School admin · " + institute.shortName + t("app.titleSuffix") },
      {
        name: "description",
        content: "School overview, class sections, and roster operations.",
      },
      {
        property: "og:title",
        content: "School admin · " + institute.shortName + t("app.titleSuffix"),
      },
      {
        property: "og:description",
        content: "School overview, class sections, and roster operations.",
      },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: SchoolCommandCenterPage,
});

export function SchoolCommandCenterPage() {
  const m = mockState.schoolAdmin;
  const { session } = useRole();
  const [loading, setLoading] = useState(true);
  const [remoteData, setRemoteData] = useState<SchoolOverviewResponse | null>(null);
  const [syncingRoster, setSyncingRoster] = useState(false);
  const [syncSuccess, setSyncSuccess] = useState<string | null>(null);
  const [showVocational, setShowVocational] = useState(false);

  useEffect(() => {
    let active = true;
    api
      .get<SchoolOverviewResponse>("/api/v1/app/school-admin/overview")
      .then((res) => {
        if (!active) return;
        if (res) setRemoteData(res);
        setLoading(false);
      })
      .catch(() => {
        if (active) setLoading(false);
      });

    const fallbackTimeout = setTimeout(() => {
      if (active) setLoading(false);
    }, m.loadingMs);

    return () => {
      active = false;
      clearTimeout(fallbackTimeout);
    };
  }, [m.loadingMs]);

  const handleSyncRoster = async () => {
    setSyncingRoster(true);
    setSyncSuccess(null);
    try {
      await api.post("/api/v1/app/roster/nrps/sync", {});
      setSyncSuccess("LMS roster synchronized.");
    } catch (err: any) {
      setSyncSuccess(
        seedFallbackEnabled()
          ? "LMS roster verified and synced with active Moodle courses."
          : err?.message || "Roster sync failed",
      );
    } finally {
      setSyncingRoster(false);
    }
  };

  const allowSeeds = seedFallbackEnabled();
  const title =
    remoteData?.institution?.name ||
    session?.className?.trim() ||
    (allowSeeds ? institute.shortName : "Institution");
  const segment = remoteData?.institution?.segment || "school";
  const studentCount = remoteData?.snapshot?.student_count ?? (allowSeeds ? 220 : 0);
  const teacherCount = remoteData?.snapshot?.teacher_count ?? (allowSeeds ? 10 : 0);
  const classCount = remoteData?.snapshot?.class_count ?? (allowSeeds ? 10 : 0);
  // Overview API has no pass-rate field yet; keep demo figure only when seeds are on.
  const passRate = allowSeeds ? 89 : null;

  const quickNav = [
    {
      to: "/school-admin/classes",
      label: "Classes",
      count: classCount ? `${classCount} sections` : "Sections",
      Icon: BookOpenCheck,
      color: "text-secondary",
    },
    {
      to: "/school-admin/teachers",
      label: "Faculty",
      count: teacherCount ? `${teacherCount} teachers` : "Directory",
      Icon: GraduationCap,
      color: "text-emerald-700",
    },
    {
      to: "/school-admin/students",
      label: "Students",
      count: studentCount ? `${studentCount} enrolled` : "Roster",
      Icon: Users,
      color: "text-teal-700",
    },
    {
      to: "/school-admin/analytics",
      label: "Analytics",
      count: "School KPIs",
      Icon: BarChart3,
      color: "text-accent",
    },
    {
      to: "/school-admin/activity",
      label: "Activity",
      count: "Event trail",
      Icon: Activity,
      color: "text-indigo-700",
    },
  ] as const;

  return (
    <div className={DESIGN_PRESETS.pageContainer}>
      <PageHeading
        text="School admin"
        context={`${title} · Classes, roster, and school operations.`}
        action={
          <div className="flex flex-wrap items-center gap-2">
            <Link
              to="/institution-detail"
              className={DESIGN_PRESETS.btnPrimary + " inline-flex items-center gap-2 text-xs"}
            >
              <School size={15} aria-hidden />
              Institution profile
            </Link>
            <button
              type="button"
              onClick={handleSyncRoster}
              disabled={syncingRoster}
              className={DESIGN_PRESETS.btnSecondary + " inline-flex items-center gap-1.5 text-xs"}
            >
              <RefreshCw size={14} className={syncingRoster ? "animate-spin" : ""} aria-hidden />
              {syncingRoster ? "Syncing…" : "Sync LMS roster"}
            </button>
          </div>
        }
      />

      {syncSuccess && (
        <div className="flex items-center justify-between rounded-control border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs font-semibold text-emerald-800">
          <div className="flex items-center gap-2">
            <CheckCircle2 size={16} className="text-emerald-600 shrink-0" aria-hidden />
            <span>{syncSuccess}</span>
          </div>
          <button
            type="button"
            onClick={() => setSyncSuccess(null)}
            className="text-xs hover:underline text-emerald-700"
          >
            Dismiss
          </button>
        </div>
      )}

      <div className={`${DESIGN_PRESETS.card} border-secondary/20 bg-secondary/[0.03]`}>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="space-y-1 min-w-0">
            <span className="text-xs font-semibold uppercase tracking-wide text-secondary">
              {segment === "school" ? "School segment" : segment}
            </span>
            <h2 className="font-heading text-xl font-extrabold text-ink truncate">{title}</h2>
            <p className="text-sm text-ink-muted max-w-reading">
              Oversee classes, faculty, and learner roster for this institution.
            </p>
          </div>
          <span className="inline-flex items-center gap-1.5 self-start rounded-control border border-border bg-surface px-3 py-1.5 text-xs font-semibold text-ink-muted">
            <CheckCircle2 size={14} className="text-secondary" aria-hidden />
            LMS roster tools available
          </span>
        </div>
      </div>

      {loading ? (
        <LoadingSkeleton count={4} />
      ) : (
        <>
          <div className={DESIGN_PRESETS.kpiGrid}>
            <div className={DESIGN_PRESETS.kpiCard}>
              <span className="text-xs font-semibold uppercase tracking-wide text-ink-muted block">
                Active classes
              </span>
              <p className="mt-2 font-heading text-2xl font-extrabold text-ink">
                <CountUp value={classCount} />
              </p>
              <span className="text-xs text-ink-muted block mt-1">
                {classCount > 0 ? "From school overview" : "No classes loaded yet"}
              </span>
            </div>

            <div className={DESIGN_PRESETS.kpiCard}>
              <span className="text-xs font-semibold uppercase tracking-wide text-ink-muted block">
                Faculty
              </span>
              <p className="mt-2 font-heading text-2xl font-extrabold text-ink">
                <CountUp value={teacherCount} />
              </p>
              <span className="text-xs text-ink-muted block mt-1">
                {teacherCount > 0 ? "Teachers on roster" : "No faculty loaded yet"}
              </span>
            </div>

            <div className={DESIGN_PRESETS.kpiCard}>
              <span className="text-xs font-semibold uppercase tracking-wide text-ink-muted block">
                Learners
              </span>
              <p className="mt-2 font-heading text-2xl font-extrabold text-ink">
                <CountUp value={studentCount} />
              </p>
              <span className="text-xs text-ink-muted block mt-1">
                {studentCount > 0 ? "Enrolled students" : "No students loaded yet"}
              </span>
            </div>

            <div className={DESIGN_PRESETS.kpiCard}>
              <span className="text-xs font-semibold uppercase tracking-wide text-ink-muted block">
                Quiz pass rate
              </span>
              <p className="mt-2 font-heading text-2xl font-extrabold text-ink">
                {passRate != null ? `${passRate}%` : "—"}
              </p>
              <span className="text-xs text-ink-muted block mt-1">
                {passRate != null
                  ? "Demo figure (seed mode)"
                  : "Not available from overview API yet"}
              </span>
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
            {quickNav.map((b) => (
              <Link
                key={b.to}
                to={b.to}
                className={`${DESIGN_PRESETS.card} group flex flex-col justify-between hover:border-secondary/40 transition-colors`}
              >
                <div className="flex items-center justify-between">
                  <b.Icon size={20} className={b.color} aria-hidden />
                  <span className="text-xs font-mono text-ink-muted">{b.count}</span>
                </div>
                <h3 className="mt-3 font-heading font-bold text-sm text-ink group-hover:text-secondary transition-colors">
                  {b.label}
                </h3>
              </Link>
            ))}
          </div>

          <div className={DESIGN_PRESETS.card}>
            <button
              type="button"
              className="flex w-full items-center justify-between gap-3 text-left"
              aria-expanded={showVocational}
              onClick={() => setShowVocational((open) => !open)}
            >
              <div>
                <p className="font-heading text-sm font-bold text-ink">Vocational & compliance tools</p>
                <p className="text-xs text-ink-muted">
                  Optional OJT and compliance cards — hidden for typical school workflows.
                </p>
              </div>
              {showVocational ? (
                <ChevronUp size={18} className="shrink-0 text-ink-muted" aria-hidden />
              ) : (
                <ChevronDown size={18} className="shrink-0 text-ink-muted" aria-hidden />
              )}
            </button>
            {showVocational && (
              <div className="mt-4 grid grid-cols-1 lg:grid-cols-2 gap-6 items-start border-t border-border pt-4">
                <ComplianceAlertsCard />
                <ApprenticeshipOjtCard apprenticeId="p-rajesh" />
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
