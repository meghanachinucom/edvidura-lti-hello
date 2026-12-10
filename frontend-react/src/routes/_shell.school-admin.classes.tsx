import { useEffect, useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import { ExternalLink, PlusCircle, Users, XCircle, RefreshCw } from "lucide-react";
import { PageHeading } from "@/components/shared/PageHeading";
import { StatusBanner } from "@/components/shared/StatusBanner";
import { ErrorAlert } from "@/components/shared/ErrorAlert";
import { EmptyState } from "@/components/shared/EmptyState";
import { LoadingSkeleton } from "@/components/shared/LoadingSkeleton";
import { useRole } from "@/components/shell/RoleContext";
import { api } from "@/lib/api";
import { seedFallbackEnabled } from "@/lib/seedFallback";
import { MasterBlueprintSyncPanel } from "@/components/enterprise/MasterBlueprintSyncPanel";
import { DESIGN_PRESETS } from "@/lib/designSystem";

export const Route = createFileRoute("/_shell/school-admin/classes")({ component: Page });

interface BackendClass {
  id?: string;
  class_code?: string;
  class_name?: string;
  name?: string;
  code?: string;
  subject?: string;
  term?: string;
  students?: Array<{ student_code?: string; name: string }>;
  enrolled?: number;
}

const defaultClasses = [
  {
    name: "Class 1",
    code: "RHS-C01",
    room: "Grade Room 1",
    teacher: "Priya Sharma (TCH-01)",
    time: "08:30–09:30",
    enrolled: 22,
    capacity: 25,
    period: "2026–27",
    synced: true,
    students: [],
  },
  {
    name: "Class 2",
    code: "RHS-C02",
    room: "Grade Room 2",
    teacher: "James Cole (TCH-02)",
    time: "09:30–10:30",
    enrolled: 22,
    capacity: 25,
    period: "2026–27",
    synced: true,
    students: [],
  },
  {
    name: "Class 3",
    code: "RHS-C03",
    room: "Grade Room 3",
    teacher: "Ana Ruiz (TCH-03)",
    time: "10:30–11:30",
    enrolled: 22,
    capacity: 25,
    period: "2026–27",
    synced: true,
    students: [],
  },
  {
    name: "Class 4",
    code: "RHS-C04",
    room: "Grade Room 4",
    teacher: "Marcus Vance (TCH-04)",
    time: "11:30–12:30",
    enrolled: 22,
    capacity: 25,
    period: "2026–27",
    synced: true,
    students: [],
  },
  {
    name: "Class 5",
    code: "RHS-C05",
    room: "Grade Room 5",
    teacher: "Sarah Chen (TCH-05)",
    time: "12:30–13:30",
    enrolled: 22,
    capacity: 25,
    period: "2026–27",
    synced: true,
    students: [],
  },
  {
    name: "Class 6",
    code: "RHS-C06",
    room: "Grade Room 6",
    teacher: "David Kim (TCH-06)",
    time: "13:30–14:30",
    enrolled: 22,
    capacity: 25,
    period: "2026–27",
    synced: true,
    students: [],
  },
  {
    name: "Class 7",
    code: "RHS-C07",
    room: "Grade Room 7",
    teacher: "Rachel Green (TCH-07)",
    time: "08:30–09:30",
    enrolled: 22,
    capacity: 25,
    period: "2026–27",
    synced: true,
    students: [],
  },
  {
    name: "Class 8 · Algebra I",
    code: "RHS-C08",
    room: "Math Lab 8 · Room 204",
    teacher: "Priya Sharma (TCH-08)",
    time: "09:30–11:00",
    enrolled: 22,
    capacity: 25,
    period: "2026–27",
    synced: true,
    students: [],
  },
  {
    name: "Class 9",
    code: "RHS-C09",
    room: "Grade Room 9",
    teacher: "Michael Scott (TCH-09)",
    time: "11:00–12:30",
    enrolled: 22,
    capacity: 25,
    period: "2026–27",
    synced: true,
    students: [],
  },
  {
    name: "Class 10",
    code: "RHS-C10",
    room: "Grade Room 10",
    teacher: "Donna Paulsen (TCH-10)",
    time: "13:00–14:30",
    enrolled: 22,
    capacity: 25,
    period: "2026–27",
    synced: true,
    students: [],
  },
];

function Page() {
  const { session } = useRole();
  const token = session?.token || "";
  const instUrl = token
    ? `/institution-detail?token=${encodeURIComponent(token)}`
    : "/institution-detail";

  const [remoteClasses, setRemoteClasses] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [showAddModal, setShowAddModal] = useState(false);
  const [classCode, setClassCode] = useState("");
  const [className, setClassName] = useState("");
  const [classSubject, setClassSubject] = useState("");
  const [classTerm, setClassTerm] = useState("Semester 1");
  const [submitting, setSubmitting] = useState(false);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [showBlueprint, setShowBlueprint] = useState(false);

  // Roster view state
  const [viewingRoster, setViewingRoster] = useState<any | null>(null);

  const loadClasses = () => {
    setLoading(true);
    setLoadError(null);
    api
      .get<any[]>("/api/v1/app/classes")
      .then((res) => {
        if (Array.isArray(res)) {
          setRemoteClasses(res);
        }
      })
      .catch((err: any) => {
        if (!seedFallbackEnabled()) {
          setLoadError(err?.message || "Could not load classes.");
          setRemoteClasses([]);
        }
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadClasses();
  }, []);

  const handleCreateClass = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!classCode.trim() || !className.trim()) return;
    setSubmitting(true);
    setSuccessMsg(null);
    setFormError(null);
    try {
      await api.post("/api/v1/app/classes", {
        class_code: classCode.trim(),
        class_name: className.trim(),
        subject: classSubject.trim(),
        term: classTerm.trim(),
      });
      setSuccessMsg(`Section "${className.trim()}" (${classCode.trim()}) registered.`);
      setClassCode("");
      setClassName("");
      setClassSubject("");
      setShowAddModal(false);
      loadClasses();
    } catch (err: any) {
      setFormError(err?.message || "Could not create class. Check your session and try again.");
    } finally {
      setSubmitting(false);
    }
  };

  const displayClasses =
    remoteClasses.length > 0
      ? remoteClasses.map((c: any) => {
          const leadTeacher = c.teachers?.[0]?.name
            ? `${c.teachers[0].name} (${c.teachers[0].teacher_code || "Lead"})`
            : c.teacher_name || "Assigned Faculty";
          const isTarget = c.class_code === "RHS-C08" || c.code === "RHS-C08";
          return {
            id: c.id,
            name: c.class_name || c.name || "Class Section",
            code: c.class_code || c.code || "SEC-01",
            room: c.room || "—",
            teacher: leadTeacher,
            time: c.schedule || "—",
            enrolled: Array.isArray(c.students) ? c.students.length : (c.enrolled ?? 0),
            capacity: typeof c.capacity === "number" ? c.capacity : null,
            period: c.term || "—",
            synced: Boolean(c.synced ?? c.binding_id),
            students: c.students || [],
            isTarget,
          };
        })
      : seedFallbackEnabled()
        ? defaultClasses
        : [];

  const totalCapacity = displayClasses.reduce(
    (sum, c) => sum + (typeof c.capacity === "number" ? c.capacity : 0),
    0,
  );
  const totalEnrolled = displayClasses.reduce((sum, c) => sum + c.enrolled, 0);
  const avgClassSize = displayClasses.length
    ? Math.round(totalEnrolled / displayClasses.length)
    : 0;
  const knownCapacity = displayClasses.some((c) => typeof c.capacity === "number" && c.capacity > 0);

  const stats = [
    ["Active sections", String(displayClasses.length)],
    ["Total enrolled", String(totalEnrolled)],
    ["Average class size", displayClasses.length ? String(avgClassSize) : "—"],
    ["Capacity", knownCapacity ? String(totalCapacity) : "—"],
  ];

  return (
    <div className={DESIGN_PRESETS.pageContainer}>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <PageHeading
          text="Classes"
          context="Create sections and review enrolment from the school roster."
        />
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={loadClasses}
            disabled={loading}
            className="btn-secondary inline-flex items-center gap-1.5 text-xs"
          >
            <RefreshCw size={14} className={loading ? "animate-spin" : ""} /> Refresh
          </button>
          <Link
            to="/institution-detail"
            className="btn-primary inline-flex items-center gap-2 text-xs"
          >
            <ExternalLink size={16} />
            Open Institution Classes Console
          </Link>
        </div>
      </div>

      <div className="flex flex-wrap gap-3">
        <button type="button" onClick={() => setShowAddModal(true)} className="btn-primary">
          Add Section / Class
        </button>
      </div>

      {successMsg && <StatusBanner variant="success">{successMsg}</StatusBanner>}
      {loadError && <ErrorAlert message={loadError} />}
      {formError && !showAddModal && <ErrorAlert message={formError} />}

      {showAddModal && (
        <form
          onSubmit={handleCreateClass}
          className={`${DESIGN_PRESETS.card} space-y-4`}
          aria-labelledby="create-class-title"
        >
          <div className="flex items-center justify-between">
            <h2 id="create-class-title" className="font-heading text-lg font-bold text-ink">
              Add class section
            </h2>
            <button
              type="button"
              onClick={() => setShowAddModal(false)}
              className="text-ink-muted hover:text-ink"
              aria-label="Close form"
            >
              <XCircle size={18} aria-hidden />
            </button>
          </div>
          {formError && <ErrorAlert message={formError} />}
          <div className="grid gap-4 tablet:grid-cols-2 desktop:grid-cols-4">
            <div>
              <label className="block text-sm font-semibold text-ink" htmlFor="class-code">
                Section code
              </label>
              <input
                id="class-code"
                type="text"
                required
                value={classCode}
                onChange={(e) => setClassCode(e.target.value)}
                placeholder="e.g. ELE-C"
                className={DESIGN_PRESETS.input + " mt-1"}
              />
            </div>
            <div>
              <label className="block text-sm font-semibold text-ink" htmlFor="class-name">
                Section name
              </label>
              <input
                id="class-name"
                type="text"
                required
                value={className}
                onChange={(e) => setClassName(e.target.value)}
                placeholder="e.g. Grade 8 · Section A"
                className={DESIGN_PRESETS.input + " mt-1"}
              />
            </div>
            <div>
              <label className="block text-sm font-semibold text-ink" htmlFor="class-subject">
                Subject
              </label>
              <input
                id="class-subject"
                type="text"
                value={classSubject}
                onChange={(e) => setClassSubject(e.target.value)}
                placeholder="e.g. Mathematics"
                className={DESIGN_PRESETS.input + " mt-1"}
              />
            </div>
            <div>
              <label className="block text-sm font-semibold text-ink" htmlFor="class-term">
                Term
              </label>
              <input
                id="class-term"
                type="text"
                value={classTerm}
                onChange={(e) => setClassTerm(e.target.value)}
                placeholder="Semester 1"
                className={DESIGN_PRESETS.input + " mt-1"}
              />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowAddModal(false)}
              className={DESIGN_PRESETS.btnSecondary + " text-sm"}
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className={DESIGN_PRESETS.btnPrimary + " text-sm"}
            >
              {submitting ? "Saving…" : "Create section"}
            </button>
          </div>
        </form>
      )}

      <div className={DESIGN_PRESETS.kpiGrid}>
        {stats.map(([label, value]) => (
          <article key={label} className={DESIGN_PRESETS.kpiCard}>
            <p className="text-xs font-semibold uppercase tracking-wide text-ink-muted">{label}</p>
            <p className="mt-2 font-heading text-xl font-bold text-ink">{value}</p>
          </article>
        ))}
      </div>

      {/* Enterprise Suite: Master Curriculum Blueprint Distribution */}
      <div className={DESIGN_PRESETS.card}>
        <button
          type="button"
          className="flex w-full items-center justify-between text-left text-sm"
          aria-expanded={showBlueprint}
          onClick={() => setShowBlueprint((open) => !open)}
        >
          <span>
            <span className="block font-heading font-bold text-ink">Curriculum blueprint tools</span>
            <span className="block text-xs text-ink-muted">Optional enterprise sync panel</span>
          </span>
          <span className="text-xs font-semibold text-secondary">
            {showBlueprint ? "Hide" : "Show"}
          </span>
        </button>
        {showBlueprint && (
          <div className="mt-4 border-t border-border pt-4">
            <MasterBlueprintSyncPanel blueprintId="bp-rhs-alg8" />
          </div>
        )}
      </div>

      {loading && remoteClasses.length === 0 && !seedFallbackEnabled() ? (
        <LoadingSkeleton count={6} />
      ) : displayClasses.length === 0 ? (
        <EmptyState
          title="No class sections yet"
          help="Create a section or sync from the LMS to populate the roster."
          action={
            <button
              type="button"
              onClick={() => {
                setFormError(null);
                setShowAddModal(true);
              }}
              className="btn-primary"
            >
              Add class section
            </button>
          }
        />
      ) : (
      <div className="grid gap-4 tablet:grid-cols-2 desktop:grid-cols-3">
        {displayClasses.map((c: any) => (
          <article
            key={c.code}
            className={`space-y-4 rounded-surface border bg-surface p-5 shadow-sm transition-all ${
              c.code === "RHS-C08" ? "border-primary ring-2 ring-primary/20" : "border-border"
            }`}
          >
            <div className="flex items-center justify-between gap-2">
              <span className="rounded-full bg-surface-raised px-3 py-1 text-xs font-semibold text-ink">
                {c.period}
              </span>
              {c.code === "RHS-C08" ? (
                <span className="rounded-full bg-primary/10 px-3 py-1 text-xs text-primary font-bold">
                  LTI 1.3 Bound · Course 10
                </span>
              ) : c.synced ? (
                <span className="rounded-full bg-success/10 px-3 py-1 text-xs text-success font-semibold">
                  LMS linked
                </span>
              ) : (
                <span className="rounded-full bg-surface-sunken px-3 py-1 text-xs text-ink-muted font-semibold border border-border">
                  No LMS link
                </span>
              )}
            </div>
            <div>
              <h2 className="font-heading text-lg font-bold text-ink">{c.name}</h2>
              <p className="text-sm text-secondary font-mono">{c.code}</p>
            </div>
            <div className="space-y-1 text-sm text-ink">
              {c.room !== "—" ? <p>{c.room}</p> : null}
              <p className="text-ink-muted">
                {c.teacher}
                {c.time !== "—" ? ` · ${c.time}` : ""}
              </p>
            </div>
            <div>
              <div className="mb-2 flex justify-between text-sm text-ink">
                <span id={`enrol-label-${c.code}`}>Enrolment</span>
                <span>
                  {c.enrolled}
                  {typeof c.capacity === "number" ? ` / ${c.capacity}` : ""}
                </span>
              </div>
              <div
                role="progressbar"
                aria-labelledby={`enrol-label-${c.code}`}
                aria-valuetext={
                  typeof c.capacity === "number"
                    ? `${c.enrolled} of ${c.capacity} enrolled`
                    : `${c.enrolled} enrolled`
                }
                aria-valuenow={c.enrolled}
                aria-valuemin={0}
                aria-valuemax={typeof c.capacity === "number" ? c.capacity : Math.max(c.enrolled, 1)}
                className="h-2 overflow-hidden rounded-full bg-surface-raised"
              >
                <div
                  className="h-full rounded-full bg-secondary"
                  style={{
                    width: `${
                      typeof c.capacity === "number" && c.capacity > 0
                        ? Math.min(100, (c.enrolled / c.capacity) * 100)
                        : 0
                    }%`,
                  }}
                />
              </div>
            </div>
            <div className="flex gap-2 border-t border-border pt-3">
              <button
                type="button"
                onClick={() => setViewingRoster(c)}
                className="btn-secondary flex-1 text-xs"
              >
                Roster ({c.enrolled})
              </button>
            </div>
          </article>
        ))}
      </div>
      )}

      {viewingRoster && (
        <div className="rounded-surface border border-border bg-surface p-6 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="font-heading text-lg font-bold text-ink">
                Enrolled Students: {viewingRoster.name} ({viewingRoster.code})
              </h3>
              <p className="text-xs text-ink-muted">
                Section Capacity: {viewingRoster.capacity} learners
              </p>
            </div>
            <button
              type="button"
              onClick={() => setViewingRoster(null)}
              className="text-ink-muted hover:text-ink"
            >
              <XCircle size={18} />
            </button>
          </div>
          {Array.isArray(viewingRoster.students) && viewingRoster.students.length > 0 ? (
            <ul className="divide-y divide-border">
              {viewingRoster.students.map((st: any, idx: number) => (
                <li key={idx} className="py-2.5 flex items-center justify-between text-sm">
                  <span className="font-semibold text-ink">{st.name}</span>
                  <span className="font-mono text-xs text-ink-muted">
                    {st.student_code || `STU-${idx + 1}`}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-ink-muted py-4 text-center">
              No students enrolled in this section yet. Enrolment is federated via LMS course
              linkage.
            </p>
          )}
        </div>
      )}
    </div>
  );
}
