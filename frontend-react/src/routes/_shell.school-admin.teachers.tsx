import { useEffect, useRef, useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import {
  ExternalLink,
  Mail,
  Search,
  XCircle,
  ArrowRight,
  X,
} from "lucide-react";
import { PageHeading } from "@/components/shared/PageHeading";
import { ConfirmDialog } from "@/components/shared/ConfirmDialog";
import { StatusBanner } from "@/components/shared/StatusBanner";
import { ErrorAlert } from "@/components/shared/ErrorAlert";
import { EmptyState } from "@/components/shared/EmptyState";
import { LoadingSkeleton } from "@/components/shared/LoadingSkeleton";
import { useFocusTrap } from "@/components/shared/useFocusTrap";
import { instructorAccess } from "@/data/schoolAdmin";
import { personById } from "@/data/people";
import { useRole } from "@/components/shell/RoleContext";
import { api } from "@/lib/api";
import { seedFallbackEnabled } from "@/lib/seedFallback";
import { DESIGN_PRESETS } from "@/lib/designSystem";

export const Route = createFileRoute("/_shell/school-admin/teachers")({ component: Page });

interface BackendTeacher {
  id?: string;
  teacher_code: string;
  name: string;
  email: string;
  status?: string;
}

const faculty = instructorAccess.map((row, i) => ({
  ...row,
  name: personById(row.personId)?.name ?? "Faculty member",
  email: ["suresh.iyer@edvidura.edu", "farhan.qureshi@edvidura.edu"][i],
  phone: ["+91 98765 43210", "+91 98765 43211"][i],
  subject: ["Mathematics", "STEM and Sciences"][i],
  curricula: row.classes.map((x) => (x === "ELE-A" ? "Domestic Wiring" : "Electrical Safety")),
  learners: i ? 28 : 32,
}));

const filters = ["All", "Mathematics", "STEM and Sciences", "Computer Science"];

function Page() {
  const { session } = useRole();
  const token = session?.token || "";
  const instUrl = token
    ? `/institution-detail?token=${encodeURIComponent(token)}`
    : "/institution-detail";

  const [filter, setFilter] = useState("All");
  const [query, setQuery] = useState("");
  const [confirm, setConfirm] = useState(false);
  const [showAddModal, setShowAddModal] = useState(false);
  const [selectedFaculty, setSelectedFaculty] = useState<any | null>(null);
  const [newCode, setNewCode] = useState("");
  const [newName, setNewName] = useState("");
  const [newEmail, setNewEmail] = useState("");
  const [appointing, setAppointing] = useState(false);
  const [appointSuccess, setAppointSuccess] = useState<string | null>(null);
  const [appointError, setAppointError] = useState<string | null>(null);
  const [syncingSso, setSyncingSso] = useState(false);
  const [syncMessage, setSyncMessage] = useState<string | null>(null);
  const [syncError, setSyncError] = useState<string | null>(null);

  const [remoteTeachers, setRemoteTeachers] = useState<any[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const profileDialogRef = useRef<HTMLDivElement>(null);
  useFocusTrap(profileDialogRef, Boolean(selectedFaculty), () => setSelectedFaculty(null));

  const loadTeachers = () => {
    setLoading(true);
    setLoadError(null);
    api
      .get<{ teachers?: any[] }>("/api/v1/app/teachers")
      .then((res) => {
        setRemoteTeachers(Array.isArray(res?.teachers) ? res.teachers : []);
      })
      .catch((err: any) => {
        if (seedFallbackEnabled()) {
          setRemoteTeachers(null);
        } else {
          setRemoteTeachers([]);
          setLoadError(err?.message || "Could not load faculty.");
        }
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadTeachers();
  }, []);

  const handleAppoint = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newCode.trim() || !newName.trim() || !newEmail.trim()) return;
    setAppointing(true);
    setAppointSuccess(null);
    setAppointError(null);
    try {
      await api.post("/api/v1/app/teachers", {
        teacher_code: newCode.trim(),
        name: newName.trim(),
        email: newEmail.trim(),
      });
      setAppointSuccess(`Appointed ${newName.trim()} to the faculty roster.`);
      setNewCode("");
      setNewName("");
      setNewEmail("");
      setShowAddModal(false);
      loadTeachers();
    } catch (err: any) {
      setAppointError(
        err?.message || "Could not appoint faculty. Check your session and try again.",
      );
    } finally {
      setAppointing(false);
    }
  };

  const handleSyncSso = async () => {
    setConfirm(false);
    setSyncingSso(true);
    setSyncMessage(null);
    setSyncError(null);
    try {
      await api.post("/api/v1/app/roster/nrps/sync", {});
      setSyncMessage("LMS roster synchronized. Faculty list refreshed.");
      loadTeachers();
    } catch (err: any) {
      setSyncError(
        seedFallbackEnabled()
          ? "Demo mode: SSO sync simulated locally."
          : err?.message || "SSO / NRPS sync failed. Try again or check LMS connection.",
      );
      if (seedFallbackEnabled()) {
        setSyncMessage("Demo mode: SSO sync simulated locally.");
        setSyncError(null);
      }
    } finally {
      setSyncingSso(false);
    }
  };

  const remoteFaculty = (remoteTeachers ?? []).map((rt, idx) => ({
    personId: rt.id || `remote-${idx}`,
    name: rt.name || "Teacher",
    email: rt.email || "",
    phone: rt.phone || "",
    subject: rt.subject || rt.status || "Faculty",
    curricula: Array.isArray(rt.classes)
      ? rt.classes.map((c: any) => c.class_code || c.code || c).filter(Boolean)
      : [],
    learners: typeof rt.learner_count === "number" ? rt.learner_count : null,
    classes: [],
  }));
  const combinedFaculty =
    remoteTeachers !== null
      ? remoteFaculty
      : seedFallbackEnabled()
        ? [...faculty, ...remoteFaculty]
        : [];

  const rows = combinedFaculty.filter(
    (f) =>
      (filter === "All" || f.subject === filter) &&
      `${f.name} ${f.email} ${f.subject}`.toLowerCase().includes(query.toLowerCase()),
  );

  return (
    <div className={DESIGN_PRESETS.pageContainer}>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <PageHeading
          text="Faculty"
          context="Appoint teachers to the school roster. Sync pulls identities from the LMS (NRPS)."
          action={
            <Link
              to="/institution-detail"
              className={DESIGN_PRESETS.btnSecondary + " inline-flex items-center gap-2 text-sm"}
            >
              <ExternalLink size={16} aria-hidden />
              Institution profile
            </Link>
          }
        />
      </div>

      {appointSuccess && <StatusBanner variant="success">{appointSuccess}</StatusBanner>}
      {syncMessage && <StatusBanner variant="success">{syncMessage}</StatusBanner>}
      {loadError && <ErrorAlert message={loadError} onRetry={loadTeachers} />}
      {appointError && <ErrorAlert message={appointError} />}
      {syncError && <ErrorAlert message={syncError} />}

      <div className="flex flex-wrap gap-3">
        <button
          type="button"
          onClick={() => {
            setAppointError(null);
            setShowAddModal(true);
          }}
          className={DESIGN_PRESETS.btnPrimary}
        >
          Appoint faculty
        </button>
        <button
          type="button"
          className={DESIGN_PRESETS.btnSecondary}
          disabled={syncingSso}
          onClick={() => setConfirm(true)}
        >
          {syncingSso ? "Syncing…" : "Sync SSO"}
        </button>
      </div>

      {showAddModal && (
        <form
          onSubmit={handleAppoint}
          className={`${DESIGN_PRESETS.card} space-y-4`}
          aria-labelledby="appoint-faculty-title"
        >
          <div className="flex items-center justify-between">
            <h2 id="appoint-faculty-title" className="font-heading text-lg font-bold text-ink">
              Appoint faculty
            </h2>
            <button
              type="button"
              onClick={() => setShowAddModal(false)}
              className="text-ink-muted hover:text-ink"
              aria-label="Close appoint form"
            >
              <XCircle size={18} aria-hidden />
            </button>
          </div>
          {appointError && <ErrorAlert message={appointError} />}
          <div className="grid gap-4 tablet:grid-cols-3">
            <div>
              <label className="block text-sm font-semibold text-ink" htmlFor="teacher-code">
                Teacher code
              </label>
              <input
                id="teacher-code"
                type="text"
                required
                value={newCode}
                onChange={(e) => setNewCode(e.target.value)}
                placeholder="e.g. TCH-04"
                className={DESIGN_PRESETS.input + " mt-1"}
              />
            </div>
            <div>
              <label className="block text-sm font-semibold text-ink" htmlFor="teacher-name">
                Full name
              </label>
              <input
                id="teacher-name"
                type="text"
                required
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                placeholder="e.g. Dr. Ananya Sharma"
                className={DESIGN_PRESETS.input + " mt-1"}
              />
            </div>
            <div>
              <label className="block text-sm font-semibold text-ink" htmlFor="teacher-email">
                Email
              </label>
              <input
                id="teacher-email"
                type="email"
                required
                value={newEmail}
                onChange={(e) => setNewEmail(e.target.value)}
                placeholder="teacher@school.edu"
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
              disabled={appointing}
              className={DESIGN_PRESETS.btnPrimary + " text-sm"}
            >
              {appointing ? "Appointing…" : "Save"}
            </button>
          </div>
        </form>
      )}

      <div className="relative">
        <Search size={18} className="absolute left-3 top-3.5 text-ink-muted" aria-hidden />
        <input
          aria-label="Search faculty"
          placeholder="Search faculty"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          className={DESIGN_PRESETS.input + " pl-10"}
        />
      </div>
      <div role="group" aria-label="Filter by subject" className="flex flex-wrap gap-2">
        {filters.map((x) => (
          <button
            key={x}
            type="button"
            aria-pressed={filter === x}
            onClick={() => setFilter(x)}
            className={`rounded-control border px-3 py-2 text-sm ${
              filter === x
                ? "border-secondary bg-secondary/10 text-ink font-semibold"
                : "border-border bg-surface text-ink-muted"
            }`}
          >
            {x}
          </button>
        ))}
      </div>
      {loading && remoteTeachers === null ? (
        <LoadingSkeleton count={6} />
      ) : rows.length === 0 ? (
        <EmptyState
          title="No faculty match"
          help="Appoint faculty or clear filters. Sync SSO to refresh the LMS roster."
          action={
            <button
              type="button"
              onClick={() => {
                setAppointError(null);
                setShowAddModal(true);
              }}
              className={DESIGN_PRESETS.btnPrimary}
            >
              Appoint faculty
            </button>
          }
        />
      ) : (
      <div className="grid gap-4 tablet:grid-cols-2 desktop:grid-cols-3">
        {rows.map((f) => (
          <article
            key={f.personId}
            className={`${DESIGN_PRESETS.card} space-y-4`}
          >
            <header className="flex items-start gap-3 border-b border-border pb-3">
              <div className="grid size-12 shrink-0 place-items-center rounded-full bg-secondary-container text-secondary font-heading font-bold text-base">
                {f.name
                  .split(" ")
                  .map((x: string) => x[0])
                  .join("")
                  .slice(0, 2)}
              </div>
              <div className="min-w-0 flex-1">
                <h2 className="font-heading text-lg font-bold text-ink">{f.name}</h2>
                <p className="text-secondary text-sm font-semibold">{f.subject}</p>
              </div>
            </header>
            <div className="space-y-1.5 text-sm text-ink-muted">
              {f.email ? (
                <div className="flex items-center gap-2">
                  <Mail size={16} aria-hidden />
                  <a href={`mailto:${f.email}`} className="text-ink underline">
                    {f.email}
                  </a>
                </div>
              ) : (
                <p>No email on file</p>
              )}
              {f.phone ? <p>{f.phone}</p> : null}
            </div>
            {f.curricula?.length > 0 && (
              <div className="border-t border-border pt-3">
                <p className="text-xs uppercase tracking-wider text-ink-muted">Classes</p>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {f.curricula.map((c: string) => (
                    <span
                      key={c}
                      className="rounded-control bg-surface-sunken px-2 py-1 text-xs text-ink border border-border"
                    >
                      {c}
                    </span>
                  ))}
                </div>
              </div>
            )}
            <footer className="flex items-center justify-between border-t border-border pt-3 text-sm">
              <span className="text-ink-muted">
                {f.learners != null ? `${f.learners} learners` : "Learner count —"}
              </span>
              <button
                type="button"
                onClick={() => setSelectedFaculty(f)}
                className="text-secondary font-medium underline"
              >
                Manage profile
              </button>
            </footer>
          </article>
        ))}
      </div>
      )}

      {selectedFaculty && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 p-4">
          <button
            type="button"
            className="absolute inset-0"
            onClick={() => setSelectedFaculty(null)}
            aria-label="Close faculty profile"
          />
          <div
            ref={profileDialogRef}
            role="dialog"
            aria-modal="true"
            aria-labelledby="faculty-profile-title"
            tabIndex={-1}
            className={`${DESIGN_PRESETS.card} relative z-10 w-full max-w-md space-y-4 shadow-xl outline-none`}
          >
            <div className="flex items-center justify-between border-b border-border pb-3">
              <div>
                <h3 id="faculty-profile-title" className="font-heading text-lg font-bold text-ink">
                  {selectedFaculty.name}
                </h3>
                <p className="text-xs text-secondary font-medium">{selectedFaculty.subject}</p>
              </div>
              <button
                type="button"
                onClick={() => setSelectedFaculty(null)}
                className="rounded-control p-1 text-ink-muted hover:bg-page-bg hover:text-ink"
                aria-label="Close profile"
              >
                <X size={18} aria-hidden />
              </button>
            </div>

            <div className="space-y-2 text-sm text-ink">
              <p>
                <span className="font-semibold text-ink-muted">Email:</span>{" "}
                {selectedFaculty.email || "—"}
              </p>
              {selectedFaculty.phone ? (
                <p>
                  <span className="font-semibold text-ink-muted">Phone:</span>{" "}
                  {selectedFaculty.phone}
                </p>
              ) : null}
              <p>
                <span className="font-semibold text-ink-muted">Learners:</span>{" "}
                {selectedFaculty.learners != null ? selectedFaculty.learners : "—"}
              </p>
            </div>

            <div className="border-t border-border pt-4 flex flex-col gap-2">
              <Link
                to="/school-admin/classes"
                onClick={() => setSelectedFaculty(null)}
                className={DESIGN_PRESETS.btnPrimary + " inline-flex items-center justify-center gap-1.5 text-xs"}
              >
                View classes
                <ArrowRight size={13} aria-hidden />
              </Link>
              <Link
                to="/institution-detail"
                onClick={() => setSelectedFaculty(null)}
                className={DESIGN_PRESETS.btnSecondary + " inline-flex items-center justify-center gap-1.5 text-xs"}
              >
                Institution SSO settings
                <ExternalLink size={13} aria-hidden />
              </Link>
            </div>
          </div>
        </div>
      )}
      <ConfirmDialog
        open={confirm}
        title="Sync LMS roster (NRPS)"
        body="Refresh faculty and course assignments from the linked LMS Names and Role Provisioning Service."
        confirmLabel="Sync now"
        cancelLabel="Cancel"
        onConfirm={() => {
          void handleSyncSso();
        }}
        onCancel={() => setConfirm(false)}
      />
    </div>
  );
}
