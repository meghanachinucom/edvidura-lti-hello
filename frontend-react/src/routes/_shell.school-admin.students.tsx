import { useEffect, useRef, useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import { ExternalLink, RefreshCw, CheckCircle2, Search, X } from "lucide-react";
import { PageHeading } from "@/components/shared/PageHeading";
import { EmptyState } from "@/components/shared/EmptyState";
import { ErrorAlert } from "@/components/shared/ErrorAlert";
import { DataTable, type Column } from "@/components/shared/DataTable";
import { ListPageBody } from "@/components/shared/ListPageBody";
import { useFocusTrap } from "@/components/shared/useFocusTrap";
import { api } from "@/lib/api";
import { seedFallbackEnabled } from "@/lib/seedFallback";
import { DESIGN_PRESETS } from "@/lib/designSystem";

interface AdminStudent {
  id: string;
  name: string;
  studentCode: string;
  grade: string;
  progressPct: number;
  quizAvg: number;
  status: "Active" | "Review Due" | "High Performer";
  attendance: string;
  ojtHours: number;
}

const mockAdminStudents: AdminStudent[] = [
  { id: "stu-1", name: "Alice Nguyen", studentCode: "RHS-26-006", grade: "Grade 8 (RHS-C08)", progressPct: 92, quizAvg: 95, status: "High Performer", attendance: "98%", ojtHours: 24 },
  { id: "stu-2", name: "Bob Smith", studentCode: "RHS-26-007", grade: "Grade 8 (RHS-C08)", progressPct: 78, quizAvg: 80, status: "Active", attendance: "94%", ojtHours: 18 },
  { id: "stu-3", name: "Carlos Vega", studentCode: "RHS-26-008", grade: "Grade 8 (RHS-C08)", progressPct: 85, quizAvg: 88, status: "Active", attendance: "96%", ojtHours: 20 },
  { id: "stu-4", name: "Deepa Nair", studentCode: "RHS-26-009", grade: "Grade 8 (RHS-C08)", progressPct: 62, quizAvg: 65, status: "Review Due", attendance: "88%", ojtHours: 12 },
  { id: "stu-5", name: "Elena Rostova", studentCode: "RHS-26-010", grade: "Grade 9 (RHS-C09)", progressPct: 95, quizAvg: 98, status: "High Performer", attendance: "99%", ojtHours: 32 },
  { id: "stu-6", name: "Farhan Ali", studentCode: "RHS-26-011", grade: "Grade 9 (RHS-C09)", progressPct: 70, quizAvg: 74, status: "Active", attendance: "91%", ojtHours: 16 },
  { id: "stu-7", name: "Grace Hopper", studentCode: "RHS-26-012", grade: "Grade 10 (RHS-C10)", progressPct: 98, quizAvg: 100, status: "High Performer", attendance: "100%", ojtHours: 40 },
  { id: "stu-8", name: "Harish Patel", studentCode: "RHS-26-013", grade: "Grade 7 (RHS-C07)", progressPct: 65, quizAvg: 68, status: "Review Due", attendance: "89%", ojtHours: 10 },
  { id: "stu-9", name: "Isha Sharma", studentCode: "RHS-26-014", grade: "Grade 8 (RHS-C08)", progressPct: 88, quizAvg: 90, status: "Active", attendance: "95%", ojtHours: 22 },
  { id: "stu-10", name: "John Davis", studentCode: "RHS-26-015", grade: "Grade 7 (RHS-C07)", progressPct: 58, quizAvg: 60, status: "Review Due", attendance: "85%", ojtHours: 8 },
  { id: "stu-11", name: "Kavya Reddy", studentCode: "RHS-26-016", grade: "Grade 8 (RHS-C08)", progressPct: 94, quizAvg: 96, status: "High Performer", attendance: "97%", ojtHours: 26 },
  { id: "stu-12", name: "Liam O'Connor", studentCode: "RHS-26-017", grade: "Grade 9 (RHS-C09)", progressPct: 82, quizAvg: 85, status: "Active", attendance: "93%", ojtHours: 18 },
];

export const Route = createFileRoute("/_shell/school-admin/students")({
  head: () => ({
    meta: [
      { title: "Student Roster & Enrollments · Riverside High School" },
      { name: "description", content: "School-wide student directory, LMS enrollments, and statutory compliance." },
    ],
  }),
  component: Page,
});

function mapAdminStudent(s: any, idx: number): AdminStudent {
  const rawStatus = String(s.status || "Active");
  const status: AdminStudent["status"] =
    rawStatus === "High Performer" || rawStatus === "Review Due" ? rawStatus : "Active";
  return {
    id: String(s.id || s.student_code || `stu-${idx}`),
    name: String(s.name || s.display_name || "Learner"),
    studentCode: String(s.student_code || s.code || s.id || `STU-${idx}`),
    grade: String(s.grade || s.class_name || s.section || "—"),
    progressPct: Number(s.progress_pct ?? s.progress ?? 0),
    quizAvg: Number(s.quiz_avg ?? s.average ?? 0),
    status,
    attendance: String(s.attendance || "—"),
    ojtHours: Number(s.ojt_hours ?? s.ojtHours ?? 0),
  };
}

function Page() {
  const [q, setQ] = useState("");
  const [gradeFilter, setGradeFilter] = useState("all");
  const [page, setPage] = useState(1);
  const [selectedStudent, setSelectedStudent] = useState<AdminStudent | null>(null);
  const [nrpsSyncing, setNrpsSyncing] = useState(false);
  const [nrpsStatus, setNrpsStatus] = useState<string | null>(null);
  const [nrpsError, setNrpsError] = useState<string | null>(null);
  const [remoteStudents, setRemoteStudents] = useState<AdminStudent[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const drawerRef = useRef<HTMLDivElement>(null);
  useFocusTrap(drawerRef, Boolean(selectedStudent), () => setSelectedStudent(null));

  const loadStudents = () => {
    setLoading(true);
    setLoadError(null);
    api
      .get<{ students?: any[] }>("/api/v1/app/students")
      .then((res) => {
        const list = Array.isArray(res?.students) ? res.students.map(mapAdminStudent) : [];
        setRemoteStudents(list);
      })
      .catch((err: any) => {
        setRemoteStudents(seedFallbackEnabled() ? null : []);
        setLoadError(err?.message || "Failed to load students from App API.");
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadStudents();
  }, []);

  const syncNrps = async () => {
    setNrpsSyncing(true);
    setNrpsStatus(null);
    setNrpsError(null);
    try {
      const res = await api.post<{ ok: boolean; message: string; member_count: number }>(
        "/api/v1/app/roster/nrps/sync",
        {},
      );
      if (res && res.ok) {
        setNrpsStatus(
          `LMS roster synced: ${res.member_count} member${res.member_count === 1 ? "" : "s"} matched.`,
        );
        loadStudents();
      } else {
        setNrpsError(res?.message || "NRPS sync returned no roster update.");
      }
    } catch (err: any) {
      if (seedFallbackEnabled()) {
        setNrpsStatus("Demo mode: NRPS sync simulated locally (no LMS write).");
      } else {
        setNrpsError(err?.message || "NRPS sync failed. Check your session and try again.");
      }
    } finally {
      setNrpsSyncing(false);
    }
  };

  const rows =
    remoteStudents !== null
      ? remoteStudents
      : seedFallbackEnabled()
        ? mockAdminStudents
        : [];

  const filtered = rows.filter((st) => {
    const matchesQ =
      !q.trim() ||
      st.name.toLowerCase().includes(q.trim().toLowerCase()) ||
      st.studentCode.toLowerCase().includes(q.trim().toLowerCase());
    const matchesGrade = gradeFilter === "all" || st.grade.includes(gradeFilter);
    return matchesQ && matchesGrade;
  });

  const pageSize = 8;
  const totalPages = Math.ceil(filtered.length / pageSize) || 1;
  const paged = filtered.slice((page - 1) * pageSize, page * pageSize);

  return (
    <div className={DESIGN_PRESETS.pageContainer}>
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-border pb-4">
        <div>
          <PageHeading
            text="Students"
            context="School roster and LMS sync. Open a learner for progress details."
          />
          {nrpsStatus && (
            <span className="mt-1.5 inline-flex items-center gap-1.5 rounded-control bg-emerald-100 px-3 py-1 text-xs font-bold text-emerald-800 border border-emerald-300">
              <CheckCircle2 size={13} className="text-emerald-700" aria-hidden />
              <span>{nrpsStatus}</span>
            </span>
          )}
          {nrpsError && (
            <div className="mt-2">
              <ErrorAlert message={nrpsError} onRetry={() => void syncNrps()} />
            </div>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={syncNrps}
            disabled={nrpsSyncing}
            className="btn-secondary inline-flex items-center gap-1.5 text-xs font-bold text-secondary border-secondary/40 bg-secondary/5 hover:bg-secondary/10"
          >
            <RefreshCw size={14} className={nrpsSyncing ? "animate-spin" : ""} />
            <span>{nrpsSyncing ? "Syncing LMS..." : "Sync LMS Roster (NRPS)"}</span>
          </button>
          <Link to="/institution-detail" className="btn-primary inline-flex items-center gap-1.5 text-xs font-bold shadow-xs">
            <ExternalLink size={14} />
            <span>Institution Roster</span>
          </Link>
        </div>
      </div>

      {/* Filter and Search Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5 flex-1 max-w-xl">
          <div className="relative flex-1 min-w-48">
            <Search size={15} className="absolute left-3 top-3 text-ink-muted" />
            <input
              type="search"
              value={q}
              onChange={(e) => {
                setQ(e.target.value);
                setPage(1);
              }}
              placeholder="Search by student name or ID..."
              className="w-full rounded-xl border border-border bg-surface pl-9 pr-3 py-2 text-xs text-ink outline-none focus:border-secondary shadow-2xs"
            />
          </div>

          <select
            value={gradeFilter}
            onChange={(e) => {
              setGradeFilter(e.target.value);
              setPage(1);
            }}
            className="rounded-xl border border-border bg-surface px-3 py-2 text-xs font-semibold text-ink outline-none focus:border-secondary shadow-2xs"
          >
            <option value="all">All Grades (1–10)</option>
            <option value="Grade 7">Grade 7</option>
            <option value="Grade 8">Grade 8</option>
            <option value="Grade 9">Grade 9</option>
            <option value="Grade 10">Grade 10</option>
          </select>
        </div>

        <span className="text-xs text-ink-muted font-medium self-end sm:self-auto">
          {filtered.length} Learners Found
        </span>
      </div>

      {/* 8 Students per Page Paginated Table */}
      <div className="space-y-4">
        <ListPageBody
          loading={loading && remoteStudents === null}
          error={seedFallbackEnabled() ? null : loadError}
          empty={!loading && rows.length === 0}
          emptyTitle="No students on the roster"
          emptyHelp="Sync the LMS roster (NRPS) or check that learners are enrolled in Moodle."
          onRetry={loadStudents}
        >
        {(() => {
          const columns: Column<AdminStudent>[] = [
            {
              key: "student",
              header: "Student",
              cell: (st) => (
                <span>
                  <span className="block font-heading font-bold text-sm">{st.name}</span>
                  <span className="block font-mono text-[11px] text-ink-muted">{st.studentCode}</span>
                </span>
              ),
            },
            {
              key: "grade",
              header: "Grade",
              cell: (st) => <span className="text-sm text-ink-muted">{st.grade}</span>,
            },
            {
              key: "progress",
              header: "Progress",
              cell: (st) => (
                <span className="block min-w-28">
                  <span id={`stu-prog-${st.id}`} className="block text-xs font-semibold mb-1">
                    {st.progressPct}% complete
                  </span>
                  <span
                    role="progressbar"
                    aria-labelledby={`stu-prog-${st.id}`}
                    aria-valuenow={st.progressPct}
                    aria-valuemin={0}
                    aria-valuemax={100}
                    aria-valuetext={`${st.progressPct} percent complete`}
                    className="block h-1.5 w-full rounded-full bg-border overflow-hidden"
                  >
                    <span
                      className="block h-full bg-secondary rounded-full"
                      style={{ width: `${st.progressPct}%` }}
                    />
                  </span>
                </span>
              ),
            },
            {
              key: "quiz",
              header: "Quiz avg",
              cell: (st) => <span className="font-heading font-bold text-sm">{st.quizAvg}%</span>,
            },
            {
              key: "attendance",
              header: "Attendance",
              cell: (st) => <span className="font-mono text-xs">{st.attendance}</span>,
            },
            {
              key: "status",
              header: "Status",
              cell: (st) => (
                <span className="text-xs font-semibold text-ink">
                  {st.status === "Review Due" ? "! " : ""}
                  {st.status}
                </span>
              ),
            },
            {
              key: "actions",
              header: "Actions",
              cell: (st) => (
                <button
                  type="button"
                  onClick={() => setSelectedStudent(st)}
                  className={DESIGN_PRESETS.btnPrimary + " text-xs py-1 px-3"}
                >
                  View profile
                </button>
              ),
            },
          ];
          return (
            <DataTable
              caption="School student roster"
              columns={columns}
              rows={paged}
              rowKey={(st) => st.id}
              empty={
                <EmptyState title="No students match" help="Try another search or grade filter." />
              }
            />
          );
        })()}

        {/* Pagination Controls */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs font-semibold text-ink-muted px-1">
          <div>
            Showing {(page - 1) * pageSize + 1} to {Math.min(page * pageSize, filtered.length)} of {filtered.length} students
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
              className="btn-secondary py-1 px-3 text-xs font-bold rounded-lg disabled:opacity-40"
            >
              ← Prev
            </button>
            <span>
              Page {page} of {totalPages}
            </span>
            <button
              type="button"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => p + 1)}
              className="btn-secondary py-1 px-3 text-xs font-bold rounded-lg disabled:opacity-40"
            >
              Next →
            </button>
          </div>
        </div>
        </ListPageBody>
      </div>

      {selectedStudent && (
        <div className="fixed inset-0 z-50 flex justify-end">
          <button
            type="button"
            className="fixed inset-0 bg-ink/40"
            onClick={() => setSelectedStudent(null)}
            aria-label="Close student profile overlay"
          />
          <div
            ref={drawerRef}
            role="dialog"
            aria-modal="true"
            aria-labelledby="student-drawer-title"
            tabIndex={-1}
            className="relative z-10 w-full max-w-md bg-surface border-l border-border h-full shadow-xl flex flex-col p-6 space-y-5 overflow-y-auto outline-none"
          >
            <div className="flex items-center justify-between border-b border-border pb-4">
              <div>
                <span className="text-xs uppercase font-bold tracking-wider text-secondary">
                  Student profile
                </span>
                <h3 id="student-drawer-title" className="text-lg font-heading font-extrabold text-ink">
                  {selectedStudent.name}
                </h3>
                <span className="font-mono text-xs text-ink-muted">
                  {selectedStudent.studentCode} · {selectedStudent.grade}
                </span>
              </div>
              <button
                type="button"
                onClick={() => setSelectedStudent(null)}
                className="text-ink-muted hover:text-ink p-1 rounded-control"
                aria-label="Close profile"
              >
                <X size={18} aria-hidden />
              </button>
            </div>

            <div className="space-y-4 text-sm">
              <div className="grid grid-cols-2 gap-3">
                <div className={`${DESIGN_PRESETS.kpiCard} p-3`}>
                  <span className="text-ink-muted block text-xs">Quiz average</span>
                  <span className="font-heading font-extrabold text-xl text-ink">
                    {selectedStudent.quizAvg}%
                  </span>
                </div>
                <div className={`${DESIGN_PRESETS.kpiCard} p-3`}>
                  <span className="text-ink-muted block text-xs">Attendance</span>
                  <span className="font-heading font-bold text-sm text-ink">
                    {selectedStudent.attendance}
                  </span>
                </div>
              </div>

              <div className={`${DESIGN_PRESETS.card} space-y-2`}>
                <div className="flex justify-between font-bold text-ink text-sm">
                  <span id="drawer-progress-label">Curriculum completion</span>
                  <span>{selectedStudent.progressPct}%</span>
                </div>
                <div
                  role="progressbar"
                  aria-labelledby="drawer-progress-label"
                  aria-valuenow={selectedStudent.progressPct}
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-valuetext={`${selectedStudent.progressPct} percent complete`}
                  className="h-2 w-full bg-border rounded-full overflow-hidden"
                >
                  <div
                    className="h-full bg-secondary rounded-full"
                    style={{ width: `${selectedStudent.progressPct}%` }}
                  />
                </div>
                <p className="text-ink-muted text-xs">Status: {selectedStudent.status}</p>
              </div>

              <button
                type="button"
                onClick={() => setSelectedStudent(null)}
                className={DESIGN_PRESETS.btnSecondary + " w-full text-sm"}
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
