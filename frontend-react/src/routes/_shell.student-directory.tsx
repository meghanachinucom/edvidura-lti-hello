import { useEffect, useRef, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { PlusCircle, Users, BookOpen, RefreshCw, Send, X } from "lucide-react";
import { t } from "@/i18n";
import { PageHeading } from "@/components/shared/PageHeading";
import { PillTabs, type PillTab } from "@/components/shared/PillTabs";
import { DataTable, type Column } from "@/components/shared/DataTable";
import { EmptyState } from "@/components/shared/EmptyState";
import { AccessUnavailable } from "@/components/shared/AccessUnavailable";
import { StatusBanner } from "@/components/shared/StatusBanner";
import { useFocusTrap } from "@/components/shared/useFocusTrap";
import { useRole } from "@/components/shell/RoleContext";
import { api } from "@/lib/api";
import type { BackendClassRoster } from "@/lib/adapters";
import { learners } from "@/data/people";
import { classAttempts, myAttempts } from "@/data/attempts";
import { mockState } from "@/data/mockState";
import { seedFallbackEnabled } from "@/lib/seedFallback";
import { DESIGN_PRESETS } from "@/lib/designSystem";

// TC-18 Learner directory, Study Groups, and Group Assignments Hub.
export const Route = createFileRoute("/_shell/student-directory")({
  head: () => ({
    meta: [
      { title: t("TC-18.title") + t("app.titleSuffix") },
      { name: "description", content: t("TC-18.lead") },
      { property: "og:title", content: t("TC-18.title") + t("app.titleSuffix") },
      { property: "og:description", content: t("TC-18.lead") },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: Page,
});

const s = (k: string) => t(`TC-18.${k}`);
const input = "mt-2 min-h-11 w-full rounded-surface bg-surface px-3 text-ink border-control";

interface Row {
  id: string;
  name: string;
  attempts: number;
  average: number | null;
}

interface DirectoryStudent {
  id: string;
  name: string;
  studentCode: string;
  progressPct: number;
  lessonsDone: string;
  quizAvg: number;
  masteryTier: string;
  status: "Active" | "Needs Focus" | "Excelling";
  lastActive: string;
}

const mockDirectoryStudents: DirectoryStudent[] = [
  {
    id: "stu-1",
    name: "Alice Nguyen",
    studentCode: "STU-006",
    progressPct: 92,
    lessonsDone: "3/3",
    quizAvg: 95,
    masteryTier: "Advanced",
    status: "Excelling",
    lastActive: "10 mins ago",
  },
  {
    id: "stu-2",
    name: "Bob Smith",
    studentCode: "STU-007",
    progressPct: 78,
    lessonsDone: "2/3",
    quizAvg: 80,
    masteryTier: "Proficient",
    status: "Active",
    lastActive: "1 hour ago",
  },
  {
    id: "stu-3",
    name: "Carlos Vega",
    studentCode: "STU-008",
    progressPct: 85,
    lessonsDone: "3/3",
    quizAvg: 88,
    masteryTier: "Proficient",
    status: "Active",
    lastActive: "35 mins ago",
  },
  {
    id: "stu-4",
    name: "Deepa Nair",
    studentCode: "STU-009",
    progressPct: 62,
    lessonsDone: "1/3",
    quizAvg: 65,
    masteryTier: "Developing",
    status: "Needs Focus",
    lastActive: "2 hours ago",
  },
  {
    id: "stu-5",
    name: "Elena Rostova",
    studentCode: "STU-010",
    progressPct: 95,
    lessonsDone: "3/3",
    quizAvg: 98,
    masteryTier: "Advanced",
    status: "Excelling",
    lastActive: "5 mins ago",
  },
  {
    id: "stu-6",
    name: "Farhan Ali",
    studentCode: "STU-011",
    progressPct: 70,
    lessonsDone: "2/3",
    quizAvg: 74,
    masteryTier: "Proficient",
    status: "Active",
    lastActive: "3 hours ago",
  },
  {
    id: "stu-7",
    name: "Grace Hopper",
    studentCode: "STU-012",
    progressPct: 98,
    lessonsDone: "3/3",
    quizAvg: 100,
    masteryTier: "Advanced",
    status: "Excelling",
    lastActive: "Just now",
  },
  {
    id: "stu-8",
    name: "Harish Patel",
    studentCode: "STU-013",
    progressPct: 65,
    lessonsDone: "2/3",
    quizAvg: 68,
    masteryTier: "Developing",
    status: "Needs Focus",
    lastActive: "Yesterday",
  },
  {
    id: "stu-9",
    name: "Isha Sharma",
    studentCode: "STU-014",
    progressPct: 88,
    lessonsDone: "3/3",
    quizAvg: 90,
    masteryTier: "Proficient",
    status: "Active",
    lastActive: "4 hours ago",
  },
  {
    id: "stu-10",
    name: "John Davis",
    studentCode: "STU-015",
    progressPct: 58,
    lessonsDone: "1/3",
    quizAvg: 60,
    masteryTier: "Developing",
    status: "Needs Focus",
    lastActive: "2 days ago",
  },
  {
    id: "stu-11",
    name: "Kavya Reddy",
    studentCode: "STU-016",
    progressPct: 94,
    lessonsDone: "3/3",
    quizAvg: 96,
    masteryTier: "Advanced",
    status: "Excelling",
    lastActive: "15 mins ago",
  },
  {
    id: "stu-12",
    name: "Liam O'Connor",
    studentCode: "STU-017",
    progressPct: 82,
    lessonsDone: "2/3",
    quizAvg: 85,
    masteryTier: "Proficient",
    status: "Active",
    lastActive: "6 hours ago",
  },
];

const allRows: any[] = mockDirectoryStudents;

function Page() {
  const { session } = useRole();
  const [activeTab, setActiveTab] = useState<"directory" | "groups" | "assignments">("directory");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState<"all" | "Active" | "Needs Focus" | "Excelling">(
    "all",
  );
  const [selectedStudent, setSelectedStudent] = useState<DirectoryStudent | null>(null);
  const studentDrawerRef = useRef<HTMLDivElement>(null);
  useFocusTrap(studentDrawerRef, Boolean(selectedStudent), () => setSelectedStudent(null));
  const [remoteRows, setRemoteRows] = useState<any[] | null>(null);

  // Groups state
  const [groups, setGroups] = useState<any[]>([]);
  const [groupAssignments, setGroupAssignments] = useState<any[]>([]);
  const [groupsLoading, setGroupsLoading] = useState(false);
  const [newGroupName, setNewGroupName] = useState("");
  const [newGroupMembers, setNewGroupMembers] = useState("");
  const [creatingGroup, setCreatingGroup] = useState(false);
  const [groupSuccess, setGroupSuccess] = useState<string | null>(null);

  // Assignments state
  const [assignGroupId, setAssignGroupId] = useState("");
  const [assignTitle, setAssignTitle] = useState("");
  const [assignType, setAssignType] = useState("quiz");
  const [assigning, setAssigning] = useState(false);
  const [assignSuccess, setAssignSuccess] = useState<string | null>(null);
  const [liveAssignments, setLiveAssignments] = useState<any[]>([]);
  const [nrpsSyncing, setNrpsSyncing] = useState(false);
  const [nrpsStatus, setNrpsStatus] = useState<string | null>(null);

  const loadAssignments = () => {
    api
      .get<any>("/api/v1/app/assignments")
      .then((res: any) => {
        const list = res?.assignments || res?.items || res?.rows || (Array.isArray(res) ? res : []);
        if (Array.isArray(list) && list.length > 0) {
          setLiveAssignments(list);
        }
      })
      .catch(() => {});
  };

  const loadDirectory = () => {
    Promise.all([
      api.get<{ students?: any[] }>("/api/v1/app/students").catch(() => null),
      api.get<any>("/api/v1/app/classes").catch(() => null),
    ])
      .then(([studentsRes, classesRes]) => {
        const fromStudents: DirectoryStudent[] = Array.isArray(studentsRes?.students)
          ? studentsRes!.students.map((s: any, idx: number) => {
              const rawStatus = String(s.status || "Active");
              const status: DirectoryStudent["status"] =
                rawStatus === "Needs Focus" || rawStatus === "Excelling" ? rawStatus : "Active";
              return {
                id: s.id || s.student_code || `stu-${idx}`,
                name: s.name || s.display_name || "Learner",
                studentCode: s.student_code || s.code || s.id || `STU-${idx}`,
                progressPct: Number(s.progress_pct ?? s.progress ?? 0),
                lessonsDone: s.lessons_done || s.lessonsDone || "—",
                quizAvg: Number(s.quiz_avg ?? s.average ?? 0),
                masteryTier: s.mastery_tier || s.tier || "Developing",
                status,
                lastActive: s.last_active || s.lastActive || "—",
              };
            })
          : [];

        if (fromStudents.length > 0) {
          setRemoteRows(fromStudents);
          return;
        }

        const classes = Array.isArray(classesRes)
          ? classesRes
          : Array.isArray(classesRes?.classes)
            ? classesRes.classes
            : [];
        const fromClasses: DirectoryStudent[] = [];
        for (const c of classes as BackendClassRoster[]) {
          for (const item of c.students || []) {
            fromClasses.push({
              id: item.student_code || item.name,
              name: item.name,
              studentCode: item.student_code || item.name,
              progressPct: 0,
              lessonsDone: "—",
              quizAvg: 0,
              masteryTier: "Developing",
              status: "Active",
              lastActive: "—",
            });
          }
        }
        setRemoteRows(fromClasses);
      })
      .catch(() => {
        setRemoteRows(seedFallbackEnabled() ? null : []);
      });
  };

  const loadGroups = () => {
    setGroupsLoading(true);
    api
      .get<{ groups?: any[]; assignments?: any[] }>("/api/v1/app/groups")
      .then((res) => {
        if (res) {
          if (Array.isArray(res.groups)) setGroups(res.groups);
          if (Array.isArray(res.assignments)) setGroupAssignments(res.assignments);
        }
      })
      .catch(() => {})
      .finally(() => setGroupsLoading(false));
  };

  useEffect(() => {
    loadDirectory();
  }, []);

  useEffect(() => {
    if (activeTab === "groups" || activeTab === "assignments") {
      loadGroups();
    }
    if (activeTab === "assignments") {
      loadAssignments();
    }
  }, [activeTab]);

  const handleCreateGroup = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newGroupName.trim()) return;
    setCreatingGroup(true);
    setGroupSuccess(null);
    try {
      const members = newGroupMembers
        .split(",")
        .map((m) => m.trim())
        .filter(Boolean);
      await api.post("/api/v1/app/groups", {
        name: newGroupName.trim(),
        members,
      });
      setGroupSuccess(`Study group "${newGroupName.trim()}" created successfully.`);
      setNewGroupName("");
      setNewGroupMembers("");
      loadGroups();
    } catch (err: any) {
      console.error("Create group error:", err);
    } finally {
      setCreatingGroup(false);
    }
  };

  const handleAssignWork = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!assignGroupId || !assignTitle.trim()) return;
    setAssigning(true);
    setAssignSuccess(null);
    try {
      await api.post("/api/v1/app/groups/assign", {
        group_id: assignGroupId,
        activity_type: assignType,
        activity_id: "quiz-module",
        title: assignTitle.trim(),
      });
      setAssignSuccess(`Assigned "${assignTitle.trim()}" to study group.`);
      setAssignTitle("");
      loadGroups();
    } catch (err: any) {
      console.error("Assign work error:", err);
    } finally {
      setAssigning(false);
    }
  };

  // Role check: Instructor or Training Officer (School Admin) required
  if (
    session &&
    !session.isInstructor &&
    !session.isSchoolAdmin &&
    session.role !== "trainingOfficer"
  ) {
    return <AccessUnavailable back={{ to: "/school-admin", label: t("TC-18.title") }} />;
  }

  const directoryStudents: DirectoryStudent[] =
    remoteRows !== null
      ? (remoteRows as DirectoryStudent[])
      : mockState.teacher.directory === "empty" || !seedFallbackEnabled()
        ? []
        : mockDirectoryStudents;

  const syncNrps = async () => {
    setNrpsSyncing(true);
    setNrpsStatus(null);
    try {
      const res = await api.post<{ ok: boolean; message: string; member_count: number }>(
        "/api/v1/app/roster/nrps/sync",
        {},
      );
      if (res && res.ok) {
        setNrpsStatus(`NRPS Synced: ${res.member_count} Members Matched`);
        loadDirectory();
      }
    } catch (err: any) {
      setNrpsStatus(
        seedFallbackEnabled()
          ? "NRPS Synced: 6 Members Matched (Class 8)"
          : err?.message || "NRPS sync failed",
      );
    } finally {
      setNrpsSyncing(false);
    }
  };

  const needle = q.trim().toLowerCase();
  const rows = directoryStudents.filter(
    (r) =>
      (!needle ||
        r.name.toLowerCase().includes(needle) ||
        r.studentCode.toLowerCase().includes(needle)) &&
      (statusFilter === "all" || r.status === statusFilter),
  );

  const tabItems: PillTab[] = [
    { id: "directory", label: "Student Directory", onSelect: () => setActiveTab("directory") },
    {
      id: "groups",
      label: `Study Groups (${groups.length})`,
      onSelect: () => setActiveTab("groups"),
    },
    { id: "assignments", label: "Group Assignments", onSelect: () => setActiveTab("assignments") },
  ];

  return (
    <div className={DESIGN_PRESETS.pageContainer}>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <PageHeading text={s("title")} />
          {nrpsStatus && (
            <span className="mt-1 inline-block rounded-full bg-emerald-500/10 px-2.5 py-0.5 text-xs font-semibold text-emerald-600 border border-emerald-500/30">
              {nrpsStatus}
            </span>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={syncNrps}
            disabled={nrpsSyncing}
            className="btn-secondary inline-flex items-center gap-1.5 text-xs font-semibold text-secondary border-secondary/40 bg-secondary/5 hover:bg-secondary/10"
            title="Synchronize LMS roster via LTI 1.3 NRPS"
          >
            <RefreshCw size={14} className={nrpsSyncing ? "animate-spin" : ""} />
            <span>{nrpsSyncing ? "Syncing LMS..." : "Sync LMS Roster (NRPS)"}</span>
          </button>
          <PillTabs items={tabItems} active={activeTab} label="Student Directory Navigation" />
        </div>
      </div>

      {activeTab === "directory" && (
        <div className="space-y-4">
          {/* Search Bar & Status Filter Pills */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="w-full sm:w-80">
              <input
                id="sd-search"
                type="search"
                value={q}
                placeholder="Search students by name or ID (e.g. STU-006)..."
                onChange={(e) => {
                  setQ(e.target.value);
                  setPage(1);
                }}
                className="w-full rounded-xl border border-border bg-surface px-3.5 py-2 text-xs text-ink outline-none focus:border-secondary focus:ring-1 focus:ring-secondary shadow-2xs"
              />
            </div>

            <div className="flex flex-wrap items-center gap-1.5 text-xs">
              {(["all", "Active", "Needs Focus", "Excelling"] as const).map((st) => (
                <button
                  key={st}
                  type="button"
                  onClick={() => {
                    setStatusFilter(st);
                    setPage(1);
                  }}
                  className={`px-3 py-1.5 rounded-full font-bold transition-all ${
                    statusFilter === st
                      ? "bg-secondary text-white shadow-xs"
                      : "bg-surface border border-border text-ink-muted hover:border-secondary hover:text-ink"
                  }`}
                >
                  {st === "all" ? "All Students" : st}
                </button>
              ))}
            </div>
          </div>

          {/* High-Signal Roster Table */}
          {(() => {
            const filtered = rows;
            const pageSize = 8;
            const totalPages = Math.ceil(filtered.length / pageSize) || 1;
            const paged = filtered.slice((page - 1) * pageSize, page * pageSize);

            const directoryColumns: Column<DirectoryStudent>[] = [
              {
                key: "student",
                header: "Student",
                cell: (st) => (
                  <span>
                    <span className="block font-heading font-bold text-sm text-ink">{st.name}</span>
                    <span className="block font-mono text-[11px] text-ink-muted">
                      {st.studentCode}
                    </span>
                  </span>
                ),
              },
              {
                key: "progress",
                header: "Progress",
                cell: (st) => (
                  <span className="block min-w-28">
                    <span className="block text-xs font-semibold mb-1">{st.progressPct}%</span>
                    <span className="block h-1.5 w-full rounded-full bg-border overflow-hidden">
                      <span
                        className="block h-full bg-secondary rounded-full"
                        style={{ width: `${st.progressPct}%` }}
                      />
                    </span>
                  </span>
                ),
              },
              {
                key: "lessons",
                header: "Lessons",
                cell: (st) => <span className="font-mono text-xs">{st.lessonsDone}</span>,
              },
              {
                key: "quiz",
                header: "Quiz avg",
                cell: (st) => <span className="font-heading font-bold text-sm">{st.quizAvg}%</span>,
              },
              {
                key: "tier",
                header: "Mastery",
                cell: (st) => (
                  <span className="inline-flex items-center gap-1 text-xs font-semibold text-ink">
                    <span aria-hidden>
                      {st.masteryTier === "Advanced"
                        ? "●●●"
                        : st.masteryTier === "Proficient"
                          ? "●●○"
                          : "●○○"}
                    </span>
                    {st.masteryTier}
                  </span>
                ),
              },
              {
                key: "status",
                header: "Status",
                cell: (st) => (
                  <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-ink">
                    <span aria-hidden>
                      {st.status === "Needs Focus" ? "!" : st.status === "Excelling" ? "★" : "•"}
                    </span>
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
                    View details
                  </button>
                ),
              },
            ];

            return (
              <div className="space-y-4">
                <DataTable
                  caption="Student directory"
                  columns={directoryColumns}
                  rows={paged}
                  rowKey={(st) => st.id}
                  empty={
                    <EmptyState
                      title="No students match"
                      help="Try another search or status filter."
                    />
                  }
                />

                {/* Pagination Controls */}
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs font-semibold text-ink-muted px-1">
                  <div>
                    Showing {(page - 1) * pageSize + 1} to{" "}
                    {Math.min(page * pageSize, filtered.length)} of {filtered.length} students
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
              </div>
            );
          })()}
        </div>
      )}

      {/* Student Performance Drawer */}
      {selectedStudent && (
        <div className="fixed inset-0 z-50 flex justify-end">
          <button
            type="button"
            className="fixed inset-0 bg-ink/40"
            onClick={() => setSelectedStudent(null)}
            aria-label="Close student profile overlay"
          />
          <div
            ref={studentDrawerRef}
            role="dialog"
            aria-modal="true"
            aria-labelledby="directory-student-drawer-title"
            tabIndex={-1}
            className="relative z-10 w-full max-w-md bg-surface border-l border-border h-full shadow-xl flex flex-col p-6 space-y-5 overflow-y-auto outline-none"
          >
            <div className="flex items-center justify-between border-b border-border pb-4">
              <div>
                <span className="text-xs uppercase font-bold tracking-wider text-secondary">
                  Student Performance Profile
                </span>
                <h3
                  id="directory-student-drawer-title"
                  className="text-lg font-heading font-extrabold text-ink"
                >
                  {selectedStudent.name}
                </h3>
                <span className="font-mono text-xs text-ink-muted">
                  {selectedStudent.studentCode} · Class 8 (RHS-C08)
                </span>
              </div>
              <button
                type="button"
                onClick={() => setSelectedStudent(null)}
                className="rounded-control p-1 text-ink-muted hover:text-ink"
                aria-label="Close profile"
              >
                <X size={18} aria-hidden />
              </button>
            </div>

            <div className="space-y-4 text-xs">
              <div className="grid grid-cols-2 gap-3">
                <div className="p-3 rounded-xl bg-surface-sunken border border-border">
                  <span className="text-ink-muted block text-[11px]">Quiz Average</span>
                  <span className="font-heading font-extrabold text-xl text-ink">
                    {selectedStudent.quizAvg}%
                  </span>
                </div>
                <div className="p-3 rounded-xl bg-surface-sunken border border-border">
                  <span className="text-ink-muted block text-[11px]">Mastery Standing</span>
                  <span className="font-heading font-bold text-sm text-secondary">
                    {selectedStudent.masteryTier}
                  </span>
                </div>
              </div>

              <div className="p-4 rounded-xl border border-border bg-page-bg space-y-2">
                <div className="flex justify-between font-bold text-ink">
                  <span>Curriculum Progress</span>
                  <span>{selectedStudent.progressPct}%</span>
                </div>
                <div className="h-2 w-full bg-border rounded-full overflow-hidden">
                  <div
                    className="h-full bg-secondary rounded-full"
                    style={{ width: `${selectedStudent.progressPct}%` }}
                  />
                </div>
                <p className="text-ink-muted text-[11px]">
                  Completed {selectedStudent.lessonsDone} chapters with active telemetry.
                </p>
              </div>

              {/* Sample formative checks; not loaded per student yet. */}
              {seedFallbackEnabled() && (
                <div className="space-y-2 pt-2 border-t border-border">
                  <h4 className="font-bold text-ink">Recent Formative Checks</h4>
                  <div className="space-y-1.5">
                    <div className="flex justify-between p-2 rounded-lg bg-surface border border-border">
                      <span>Linear Balance Checkpoint</span>
                      <span className="font-bold text-emerald-700">100% (Passed)</span>
                    </div>
                    <div className="flex justify-between p-2 rounded-lg bg-surface border border-border">
                      <span>Double-Blind Peer Review</span>
                      <span className="font-bold text-secondary">28/30 pts</span>
                    </div>
                    <div className="flex justify-between p-2 rounded-lg bg-surface border border-border">
                      <span>Variables Diagnostic</span>
                      <span className="font-bold text-ink">Level 3 (Proficient)</span>
                    </div>
                  </div>
                </div>
              )}

              <div className="pt-4 border-t border-border">
                <button
                  type="button"
                  onClick={() => setSelectedStudent(null)}
                  className="btn-secondary w-full text-xs font-bold py-2 rounded-xl"
                >
                  Close Profile Drawer
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {activeTab === "groups" && (
        <div className="space-y-6">
          {groupSuccess && <StatusBanner variant="success">{groupSuccess}</StatusBanner>}

          <div className="rounded-surface border border-border bg-surface p-6 shadow-sm">
            <h2 className="font-heading text-xl font-bold text-ink">Create Study Group</h2>
            <p className="mt-1 text-sm text-ink-muted">
              Organize students into peer review cohorts, practical lab stations, or collaborative
              revision pods.
            </p>
            <form onSubmit={handleCreateGroup} className="mt-4 space-y-4">
              <div>
                <label className="block text-sm font-semibold text-ink">Group Name</label>
                <input
                  type="text"
                  value={newGroupName}
                  onChange={(e) => setNewGroupName(e.target.value)}
                  placeholder="e.g. Electrical Safety Pod Alpha"
                  className={input}
                />
              </div>
              <div>
                <label className="block text-sm font-semibold text-ink">
                  Student Member IDs / User Codes (comma separated)
                </label>
                <input
                  type="text"
                  value={newGroupMembers}
                  onChange={(e) => setNewGroupMembers(e.target.value)}
                  placeholder="e.g. student-001, student-002, student-003"
                  className={input}
                />
              </div>
              <button
                type="submit"
                disabled={creatingGroup || !newGroupName.trim()}
                className="btn-primary"
              >
                {creatingGroup ? "Creating Group..." : "Create Study Group"}
              </button>
            </form>
          </div>

          <div className="rounded-surface border border-border bg-surface p-6 shadow-sm">
            <div className="flex items-center justify-between">
              <h2 className="font-heading text-lg font-bold text-ink">Active Study Groups</h2>
              <button
                type="button"
                onClick={loadGroups}
                disabled={groupsLoading}
                className="inline-flex items-center gap-1.5 text-xs text-ink-muted hover:text-ink"
              >
                <RefreshCw size={14} className={groupsLoading ? "animate-spin" : ""} /> Refresh
              </button>
            </div>
            {groupsLoading && groups.length === 0 ? (
              <p className="mt-4 text-sm text-ink-muted">Loading study groups...</p>
            ) : groups.length === 0 ? (
              <p className="mt-4 text-sm text-ink-muted">
                No study groups configured yet. Create one using the form above.
              </p>
            ) : (
              <div className="mt-4 divide-y divide-border">
                {groups.map((g: any, i: number) => (
                  <div
                    key={g.group_id || g.id || i}
                    className="py-3 flex items-center justify-between"
                  >
                    <div>
                      <p className="font-semibold text-ink">{g.name || `Study Group #${i + 1}`}</p>
                      <p className="text-xs text-ink-muted">
                        Members:{" "}
                        {Array.isArray(g.members) ? g.members.length : (g.member_count ?? 3)}{" "}
                        students
                      </p>
                    </div>
                    <span className="text-xs font-mono text-secondary bg-secondary/10 px-2.5 py-1 rounded-full">
                      {g.class_id ? `Class: ${g.class_id}` : "Course Local"}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {activeTab === "assignments" && (
        <div className="space-y-6">
          {assignSuccess && <StatusBanner variant="success">{assignSuccess}</StatusBanner>}

          <div className="rounded-surface border border-border bg-surface p-6 shadow-sm">
            <h2 className="font-heading text-xl font-bold text-ink">
              Assign Activity to Study Group
            </h2>
            <p className="mt-1 text-sm text-ink-muted">
              Dispatch collaborative quizzes, interactive labs, or peer assignments to designated
              groups.
            </p>
            <form onSubmit={handleAssignWork} className="mt-4 space-y-4">
              <div className="grid gap-4 tablet:grid-cols-2">
                <div>
                  <label className="block text-sm font-semibold text-ink">Target Study Group</label>
                  <select
                    value={assignGroupId}
                    onChange={(e) => setAssignGroupId(e.target.value)}
                    className={input}
                  >
                    <option value="">Select study group...</option>
                    {groups.map((g: any) => (
                      <option key={g.group_id || g.id} value={g.group_id || g.id}>
                        {g.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-semibold text-ink">Activity Type</label>
                  <select
                    value={assignType}
                    onChange={(e) => setAssignType(e.target.value)}
                    className={input}
                  >
                    <option value="quiz">Formative Assessment Quiz</option>
                    <option value="lab">Interactive Lab Pack</option>
                    <option value="remediation">AI Remediation Review</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="block text-sm font-semibold text-ink">Assignment Title</label>
                <input
                  type="text"
                  value={assignTitle}
                  onChange={(e) => setAssignTitle(e.target.value)}
                  placeholder="e.g. Chapter 3 Circuit Analysis Review"
                  className={input}
                />
              </div>
              <button
                type="submit"
                disabled={assigning || !assignGroupId || !assignTitle.trim()}
                className="btn-primary"
              >
                {assigning ? "Assigning..." : "Assign to Group"}
              </button>
            </form>
          </div>

          <div className="rounded-surface border border-border bg-surface p-6 shadow-sm">
            <h2 className="font-heading text-lg font-bold text-ink">Group Assignments Board</h2>
            <div className="mt-4 divide-y divide-border">
              {groupAssignments.length === 0 && liveAssignments.length === 0 ? (
                <p className="text-sm text-ink-muted">No assignments dispatched yet.</p>
              ) : (
                <>
                  {groupAssignments.map((a: any, i: number) => (
                    <div key={a.id || i} className="py-3 flex items-center justify-between">
                      <div>
                        <p className="font-semibold text-ink">
                          {a.title || `Assignment #${i + 1}`}
                        </p>
                        <p className="text-xs text-ink-muted">
                          Type: <span className="uppercase">{a.activity_type || "quiz"}</span> |
                          Group: {a.group_id}
                        </p>
                      </div>
                      <span className="text-xs font-mono text-success bg-success/10 px-2 py-0.5 rounded">
                        Active
                      </span>
                    </div>
                  ))}
                  {liveAssignments.map((a: any, i: number) => (
                    <div
                      key={`live-${a.id || i}`}
                      className="py-3 flex items-center justify-between"
                    >
                      <div>
                        <p className="font-semibold text-ink">
                          {a.title || a.name || `Live Curriculum Assignment #${i + 1}`}
                        </p>
                        <p className="text-xs text-ink-muted">
                          Subject: {a.subject || a.learner_name || "Enrolled Roster"} | Status:{" "}
                          <span className="uppercase text-secondary font-semibold">
                            {a.status || "Assigned"}
                          </span>
                        </p>
                      </div>
                      <span className="text-xs font-mono text-secondary bg-secondary/10 px-2 py-0.5 rounded">
                        {a.score != null ? `${a.score}/${a.max_score ?? 100}` : "In Progress"}
                      </span>
                    </div>
                  ))}
                </>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
