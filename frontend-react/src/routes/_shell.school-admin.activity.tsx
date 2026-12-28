import { useEffect, useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import { ChevronLeft, Download, Search, CheckCircle2 } from "lucide-react";
import { t } from "@/i18n";
import { PageHeading } from "@/components/shared/PageHeading";
import { downloadBlob } from "@/lib/download";
import { formatIST } from "@/lib/time";
import { api } from "@/lib/api";
import { seedFallbackEnabled } from "@/lib/seedFallback";
import { LoadingSkeleton } from "@/components/shared/LoadingSkeleton";
import { EmptyState } from "@/components/shared/EmptyState";
import { DESIGN_PRESETS } from "@/lib/designSystem";

interface AuditEvent {
  id: string;
  category: "roster" | "grade" | "launch" | "security" | "blueprint";
  categoryLabel: string;
  action: string;
  actor: string;
  target: string;
  timestamp: string;
  status: "Verified" | "Logged" | "Action Required" | "Unknown";
  hash: string;
  details: string;
}

const mockAuditEvents: AuditEvent[] = [
  {
    id: "aud-001",
    category: "roster",
    categoryLabel: "Roster Sync",
    action: "LTI 1.3 NRPS Full Roster Sync",
    actor: "LMS Service Worker (Moodle 4.x)",
    target: "Class 8 (RHS-C08) · 220 Active Learners",
    timestamp: "2026-11-21T09:15:00Z",
    status: "Verified",
    hash: "sha256-e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    details: "Synchronized 220 active students across Grades 1–10. All user roles and section memberships matched.",
  },
  {
    id: "aud-002",
    category: "grade",
    categoryLabel: "Grade Passback",
    action: "LTI Assignment & Grade Service (AGS) Line Item Score Sync",
    actor: "EdVidura Evaluation Engine",
    target: "Alice Nguyen (STU-006) · Linear Balance Checkpoint",
    timestamp: "2026-11-21T08:45:00Z",
    status: "Verified",
    hash: "sha256-5f4dcc3b5aa765d61d8327deb882cf99",
    details: "Score 100/100 (5/5 pts) posted back to LMS gradebook with timestamp and telemetry audit proof.",
  },
  {
    id: "aud-003",
    category: "blueprint",
    categoryLabel: "Blueprint Sync",
    action: "Curriculum Blueprint & National Standards Re-indexing",
    actor: "Admin: S. Narayanan",
    target: "Class 8 Mathematics NEP Framework",
    timestamp: "2026-11-21T07:30:00Z",
    status: "Verified",
    hash: "sha256-7d4a2b91c8932ef1",
    details: "Mapped 12 core competencies to lesson modules, textbooks, and interactive concept checks.",
  },
  {
    id: "aud-004",
    category: "security",
    categoryLabel: "Security & Keys",
    action: "JWKS Public Keyset Periodic Rotation",
    actor: "Security Guardian Daemon",
    target: "LTI 1.3 Advantage Platform Binding",
    timestamp: "2026-11-20T23:00:00Z",
    status: "Verified",
    hash: "sha256-8a9b2c3d4e5f6071",
    details: "Generated new 2048-bit RSA keypair. Published keyset updated with zero downtime.",
  },
  {
    id: "aud-005",
    category: "launch",
    categoryLabel: "LTI Launch",
    action: "Deep-Linking Content Selection Launch",
    actor: "Instructor: Priya Sharma",
    target: "Algebra I: Foundations (Chapter 2)",
    timestamp: "2026-11-20T16:20:00Z",
    status: "Verified",
    hash: "sha256-1122334455667788",
    details: "Embedded chapter lesson into Moodle course section with authenticated JWT token.",
  },
  {
    id: "aud-006",
    category: "roster",
    categoryLabel: "Roster Sync",
    action: "Section Enrollment Provisioning",
    actor: "Registrar Sync Script",
    target: "Grade 9 & 10 Vocational Apprenticeship Section",
    timestamp: "2026-11-20T14:10:00Z",
    status: "Verified",
    hash: "sha256-aabbccddeeff0011",
    details: "Enrolled 45 learners into technical trade training tracks with verified OJT hours log.",
  },
];

export const Route = createFileRoute("/_shell/school-admin/activity")({
  head: () => ({
    meta: [
      { title: "School activity" + t("app.titleSuffix") },
      { name: "description", content: "Roster sync, grade passback, and launch events from school operations." },
    ],
  }),
  component: Page,
});

function mapAuditRow(row: any, idx: number): AuditEvent {
  return {
    id: String(row.id || row.attempt_id || `aud-${idx}`),
    category: "grade",
    categoryLabel: "Grade / Seal",
    action: String(row.action || row.event || row.summary || "Sealed attempt audit event"),
    actor: String(row.actor || row.teacher || row.actor_name || "EdVidura"),
    target: String(row.target || row.learner || row.attempt_id || "Attempt"),
    timestamp: String(row.timestamp || row.created_at || new Date().toISOString()),
    status:
      row.status === "Action Required"
        ? "Action Required"
        : row.seal_ok === true
          ? "Verified"
          : row.seal_ok === false
            ? "Logged"
            : "Unknown",
    hash: String(row.hash || row.seal || row.receipt || "—"),
    details: String(row.details || row.message || row.note || "AuditPro sealed attempt trail"),
  };
}

function Page() {
  const [selectedCategory, setSelectedCategory] = useState<string>("all");
  const [search, setSearch] = useState("");
  const [remoteEvents, setRemoteEvents] = useState<AuditEvent[] | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    api
      .get<{ events?: any[]; items?: any[]; rows?: any[] }>("/api/v1/app/audit-pro?limit=40")
      .then((res) => {
        if (!active) return;
        const list = Array.isArray(res?.events)
          ? res.events
          : Array.isArray(res?.items)
            ? res.items
            : Array.isArray(res?.rows)
              ? res.rows
              : Array.isArray(res)
                ? res
                : [];
        setRemoteEvents(list.map(mapAuditRow));
      })
      .catch(() => {
        if (active) setRemoteEvents(seedFallbackEnabled() ? null : []);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const events =
    remoteEvents !== null ? remoteEvents : seedFallbackEnabled() ? mockAuditEvents : [];

  const filtered = events.filter((ev) => {
    const matchesCat = selectedCategory === "all" || ev.category === selectedCategory;
    const matchesSearch =
      !search.trim() ||
      ev.action.toLowerCase().includes(search.toLowerCase()) ||
      ev.target.toLowerCase().includes(search.toLowerCase()) ||
      ev.actor.toLowerCase().includes(search.toLowerCase());
    return matchesCat && matchesSearch;
  });

  const exportCsv = () => {
    const headers = ["Timestamp", "Category", "Action", "Actor", "Target", "Status", "Hash"];
    const lines = filtered.map((ev) => [
      `"${formatIST(ev.timestamp)}"`,
      `"${ev.categoryLabel}"`,
      `"${ev.action.replaceAll('"', '""')}"`,
      `"${ev.actor.replaceAll('"', '""')}"`,
      `"${ev.target.replaceAll('"', '""')}"`,
      `"${ev.status}"`,
      `"${ev.hash}"`,
    ]);
    const csv = [headers.join(","), ...lines.map((l) => l.join(","))].join("\n");
    downloadBlob(new Blob([csv], { type: "text/csv;charset=utf-8" }), "school-audit-trail.csv");
  };

  if (loading && remoteEvents === null) {
    return (
      <div className={DESIGN_PRESETS.pageContainer}>
        <LoadingSkeleton count={5} />
      </div>
    );
  }

  return (
    <div className={DESIGN_PRESETS.pageContainer}>
      {/* Navigation & Header */}
      <div className="flex flex-col gap-4">
        <Link
          to="/school-admin"
          className="inline-flex min-h-11 items-center gap-1.5 text-xs font-bold text-ink underline"
        >
          <ChevronLeft aria-hidden size={16} />
          <span>Back to School Command Center</span>
        </Link>

        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-border pb-4">
          <PageHeading
            text="School activity"
            context="Roster sync, grade passback, and launch events from live operations."
          />
          <button
            type="button"
            onClick={exportCsv}
            className="btn-secondary inline-flex items-center gap-2 text-xs font-bold py-2.5 px-4 self-start sm:self-auto shadow-2xs"
          >
            <Download size={14} />
            <span>Export Audit CSV</span>
          </button>
        </div>
      </div>

      <section aria-label="Activity summary" className={DESIGN_PRESETS.kpiGrid}>
        <article className={DESIGN_PRESETS.kpiCard}>
          <p className="text-xs font-semibold uppercase tracking-wide text-ink-muted">Events shown</p>
          <p className="mt-1 font-heading text-2xl font-extrabold text-ink">{filtered.length}</p>
          <p className="mt-1 text-xs text-ink-muted">After current filters</p>
        </article>
        <article className={DESIGN_PRESETS.kpiCard}>
          <p className="text-xs font-semibold uppercase tracking-wide text-ink-muted">Roster events</p>
          <p className="mt-1 font-heading text-2xl font-extrabold text-ink">
            {events.filter((e) => e.category === "roster").length}
          </p>
        </article>
        <article className={DESIGN_PRESETS.kpiCard}>
          <p className="text-xs font-semibold uppercase tracking-wide text-ink-muted">Grade events</p>
          <p className="mt-1 font-heading text-2xl font-extrabold text-ink">
            {events.filter((e) => e.category === "grade").length}
          </p>
        </article>
        <article className={DESIGN_PRESETS.kpiCard}>
          <p className="text-xs font-semibold uppercase tracking-wide text-ink-muted">Launch events</p>
          <p className="mt-1 font-heading text-2xl font-extrabold text-ink">
            {events.filter((e) => e.category === "launch").length}
          </p>
        </article>
      </section>

      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div
          role="group"
          aria-label="Filter activity by category"
          className="flex flex-wrap items-center gap-1.5 text-xs"
        >
          {[
            { id: "all", label: "All" },
            { id: "roster", label: "Roster" },
            { id: "grade", label: "Grades" },
            { id: "blueprint", label: "Blueprint" },
            { id: "security", label: "Security" },
            { id: "launch", label: "Launch" },
          ].map((cat) => (
            <button
              key={cat.id}
              type="button"
              aria-pressed={selectedCategory === cat.id}
              onClick={() => setSelectedCategory(cat.id)}
              className={`px-3 py-1.5 rounded-control font-semibold border transition-all ${
                selectedCategory === cat.id
                  ? "bg-secondary text-white border-secondary"
                  : "bg-surface border-border text-ink-muted hover:text-ink"
              }`}
            >
              {cat.label}
            </button>
          ))}
        </div>

        <div className="relative w-full sm:w-72">
          <Search size={14} className="absolute left-3 top-3 text-ink-muted" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search audit trail..."
            className="w-full rounded-xl border border-border bg-surface pl-9 pr-3 py-2 text-xs text-ink outline-none focus:border-secondary shadow-2xs"
          />
        </div>
      </div>

      {/* Spacious Audit Timeline Cards with Verified Status */}
      <div className="space-y-4">
        {filtered.length === 0 ? (
          <EmptyState
            title="No matching activity"
            help="Try another category filter or clear the search to see the full operations log."
          />
        ) : (
          filtered.map((ev) => (
            <div
              key={ev.id}
              className="rounded-2xl border border-border bg-surface p-5 space-y-3.5 shadow-xs hover:border-secondary/40 transition-colors"
            >
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-border/80 pb-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-secondary/10 text-secondary border border-secondary/20">
                    {ev.categoryLabel}
                  </span>
                  <h3 className="font-heading font-extrabold text-base text-ink">
                    {ev.action}
                  </h3>
                </div>

                <div className="flex items-center gap-2">
                  <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-bold bg-emerald-100 text-emerald-800 border border-emerald-300">
                    <CheckCircle2 size={13} className="text-emerald-700" />
                    <span>{ev.status}</span>
                  </span>
                  <span className="text-xs font-mono text-ink-muted">{formatIST(ev.timestamp)}</span>
                </div>
              </div>

              <p className="text-xs text-ink-muted leading-relaxed font-medium">
                {ev.details}
              </p>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1 text-xs">
                <div className="p-2.5 rounded-xl bg-page-bg border border-border">
                  <span className="text-[11px] text-ink-muted block">Initiator / Actor:</span>
                  <span className="font-semibold text-ink">{ev.actor}</span>
                </div>
                <div className="p-2.5 rounded-xl bg-page-bg border border-border">
                  <span className="text-[11px] text-ink-muted block">Target Resource:</span>
                  <span className="font-semibold text-secondary">{ev.target}</span>
                </div>
              </div>

              <div className="flex items-center justify-between pt-2 border-t border-border/80 text-[11px] text-ink-muted font-mono">
                <span className="truncate max-w-md">Seal: {ev.hash}</span>
                <span className="font-semibold text-secondary">ID: {ev.id}</span>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
