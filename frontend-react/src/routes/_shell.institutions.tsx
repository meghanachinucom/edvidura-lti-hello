import { useEffect, useState, useMemo } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import {
  Building2,
  PlusCircle,
  Search,
  Radio,
  Users,
  CheckCircle2,
  ArrowRight,
} from "lucide-react";
import { t } from "@/i18n";
import { PageHeading } from "@/components/shared/PageHeading";
import { api } from "@/lib/api";
import { seedFallbackEnabled } from "@/lib/seedFallback";
import type { BackendSchoolOverview } from "@/lib/adapters";
import { DESIGN_PRESETS } from "@/lib/designSystem";

export const Route = createFileRoute("/_shell/institutions")({
  head: () => ({
    meta: [
      { title: "Campus directory" + t("app.titleSuffix") },
      {
        name: "description",
        content: "Setup directory for partner campuses and LTI 1.3 LMS bindings.",
      },
      {
        property: "og:title",
        content: "Campus directory" + t("app.titleSuffix"),
      },
      {
        property: "og:description",
        content: "Setup directory for partner campuses and LTI 1.3 LMS bindings.",
      },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: MultiCampusDirectoryPage,
});

interface CampusItem {
  id: string;
  name: string;
  code: string;
  location: string;
  studentsCount: number;
  teachersCount: number;
  classesCount: number;
  moodleSite: string;
  blueprintSynced: boolean;
  status: "Active" | "Onboarding";
}

const seedCampuses: CampusItem[] = [
  {
    id: "inst-riverside",
    name: "Riverside High School (Main Campus)",
    code: "RIVERSIDE",
    location: "Sector 4, Hyderabad",
    studentsCount: 220,
    teachersCount: 10,
    classesCount: 10,
    moodleSite: "http://localhost:8085",
    blueprintSynced: true,
    status: "Active",
  },
  {
    id: "inst-west",
    name: "Riverside West High School",
    code: "RHS-WEST",
    location: "Gachibowli Campus, Hyderabad",
    studentsCount: 240,
    teachersCount: 12,
    classesCount: 12,
    moodleSite: "https://moodle.west.riverside.edu",
    blueprintSynced: true,
    status: "Active",
  },
  {
    id: "inst-greenvalley",
    name: "Green Valley Public School",
    code: "GVPS-01",
    location: "Bengaluru North Campus",
    studentsCount: 180,
    teachersCount: 8,
    classesCount: 8,
    moodleSite: "https://lms.greenvalley.edu.in",
    blueprintSynced: false,
    status: "Onboarding",
  },
];

export function MultiCampusDirectoryPage() {
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<"all" | "Active" | "Onboarding">("all");

  const [campuses, setCampuses] = useState<CampusItem[]>(seedFallbackEnabled() ? seedCampuses : []);

  useEffect(() => {
    api
      .get<BackendSchoolOverview>("/api/v1/app/school-admin/overview")
      .then((res) => {
        const inst = res?.institution;
        if (!inst) return;
        if (seedFallbackEnabled()) {
          setCampuses((prev) =>
            prev.map((c) =>
              c.code === "RIVERSIDE"
                ? { ...c, name: inst.name || c.name, code: inst.code || c.code }
                : c,
            ),
          );
          return;
        }
        const snap = res.snapshot ?? {};
        setCampuses([
          {
            id: inst.id || inst.code || "tenant",
            name: inst.name || "",
            code: inst.code || "",
            location: "",
            studentsCount: Number(snap.student_count ?? 0),
            teachersCount: Number(snap.teacher_count ?? 0),
            classesCount: Number(snap.class_count ?? 0),
            moodleSite: inst.moodle_site || inst.lms_url || "",
            blueprintSynced: false,
            status: Number(snap.binding_count ?? 0) > 0 ? "Active" : "Onboarding",
          },
        ]);
      })
      .catch(() => {});
  }, []);

  const filteredCampuses = useMemo(() => {
    return campuses.filter((c) => {
      const matchSearch =
        !search.trim() ||
        c.name.toLowerCase().includes(search.toLowerCase()) ||
        c.code.toLowerCase().includes(search.toLowerCase()) ||
        c.location.toLowerCase().includes(search.toLowerCase());
      const matchStatus = statusFilter === "all" || c.status === statusFilter;
      return matchSearch && matchStatus;
    });
  }, [campuses, search, statusFilter]);

  const totalCampuses = campuses.length;
  const totalLearners = campuses.reduce((sum, c) => sum + c.studentsCount, 0);
  const activeLtiCount = campuses.filter((c) => c.status === "Active").length;
  const syncedBlueprints = campuses.filter((c) => c.blueprintSynced).length;

  const onboardingCount = campuses.filter((c) => c.status === "Onboarding").length;

  return (
    <div className={DESIGN_PRESETS.pageContainer}>
      <PageHeading
        text="Campus directory"
        context="Setup for partner campuses and LTI 1.3 bindings. Available under More — not day-to-day navigation."
        action={
          <Link
            to="/onboard"
            className={`${DESIGN_PRESETS.btnPrimary} inline-flex items-center gap-1.5 text-xs`}
          >
            <PlusCircle size={15} aria-hidden />
            <span>Onboard institution</span>
          </Link>
        }
      />

      <div className={DESIGN_PRESETS.kpiGrid}>
        <article className={DESIGN_PRESETS.kpiCard}>
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
              Campuses
            </span>
            <Building2 size={16} className="text-ink-muted" aria-hidden />
          </div>
          <p className="mt-1 font-heading text-2xl font-extrabold text-ink">{totalCampuses}</p>
          <span className="text-xs text-ink-muted">In this directory</span>
        </article>

        <article className={DESIGN_PRESETS.kpiCard}>
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
              Learners
            </span>
            <Users size={16} className="text-ink-muted" aria-hidden />
          </div>
          <p className="mt-1 font-heading text-2xl font-extrabold text-ink">{totalLearners}</p>
          <span className="text-xs text-ink-muted">Across listed campuses</span>
        </article>

        <article className={DESIGN_PRESETS.kpiCard}>
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
              Synced blueprints
            </span>
            <CheckCircle2 size={16} className="text-ink-muted" aria-hidden />
          </div>
          <p className="mt-1 font-heading text-2xl font-extrabold text-ink">
            {syncedBlueprints} / {totalCampuses}
          </p>
          <span className="text-xs text-ink-muted">Curriculum sync status</span>
        </article>

        <article className={DESIGN_PRESETS.kpiCard}>
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
              Active LTI
            </span>
            <Radio size={16} className="text-ink-muted" aria-hidden />
          </div>
          <p className="mt-1 font-heading text-2xl font-extrabold text-ink">{activeLtiCount}</p>
          <span className="text-xs text-ink-muted">LTI 1.3 connections</span>
        </article>
      </div>

      <div className={`${DESIGN_PRESETS.sectionCard} space-y-3`}>
        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
          <div className="relative flex-1">
            <Search
              size={16}
              className="absolute left-3 top-1/2 -translate-y-1/2 text-ink-muted"
              aria-hidden
            />
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search campuses by name, code, or city…"
              className={`${DESIGN_PRESETS.input} pl-9`}
            />
          </div>

          <div
            role="group"
            aria-label="Filter campuses by status"
            className="flex items-center rounded-control border border-border bg-page-bg p-0.5 text-xs font-semibold"
          >
            <button
              type="button"
              aria-pressed={statusFilter === "all"}
              onClick={() => setStatusFilter("all")}
              className={`rounded-control px-3 py-1.5 transition-all ${statusFilter === "all" ? "bg-surface font-bold text-ink" : "text-ink-muted hover:text-ink"}`}
            >
              All ({campuses.length})
            </button>
            <button
              type="button"
              aria-pressed={statusFilter === "Active"}
              onClick={() => setStatusFilter("Active")}
              className={`rounded-control px-3 py-1.5 transition-all ${statusFilter === "Active" ? "bg-surface font-bold text-ink" : "text-ink-muted hover:text-ink"}`}
            >
              Active ({activeLtiCount})
            </button>
            <button
              type="button"
              aria-pressed={statusFilter === "Onboarding"}
              onClick={() => setStatusFilter("Onboarding")}
              className={`rounded-control px-3 py-1.5 transition-all ${statusFilter === "Onboarding" ? "bg-surface font-bold text-ink" : "text-ink-muted hover:text-ink"}`}
            >
              Onboarding ({onboardingCount})
            </button>
          </div>
        </div>
      </div>

      {/* Campus Cards Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {filteredCampuses.map((campus) => (
          <div
            key={campus.id}
            className="flex flex-col justify-between rounded-surface border border-border bg-surface p-5 shadow-2xs hover:border-secondary/40 hover:shadow-xs transition-all"
          >
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs font-bold px-2 py-0.5 rounded bg-slate-100 text-slate-800">
                  {campus.code}
                </span>
                <span
                  className={`inline-flex items-center gap-1 text-xs font-bold px-2.5 py-0.5 rounded-full border ${
                    campus.status === "Active"
                      ? "bg-emerald-50 text-emerald-800 border-emerald-200"
                      : "bg-amber-50 text-amber-800 border-amber-200"
                  }`}
                >
                  <span
                    className={`size-1.5 rounded-full ${campus.status === "Active" ? "bg-emerald-500" : "bg-amber-500"}`}
                  />
                  <span>{campus.status}</span>
                </span>
              </div>

              <div>
                <h3 className="font-heading font-bold text-base text-ink">{campus.name}</h3>
                <p className="text-xs text-ink-muted mt-0.5">{campus.location}</p>
              </div>

              <div className="grid grid-cols-3 gap-2 py-2 border-y border-border text-center text-xs">
                <div>
                  <span className="text-xs uppercase font-bold text-ink-muted block">Classes</span>
                  <span className="font-bold text-ink">{campus.classesCount}</span>
                </div>
                <div>
                  <span className="text-xs uppercase font-bold text-ink-muted block">Faculty</span>
                  <span className="font-bold text-ink">{campus.teachersCount}</span>
                </div>
                <div>
                  <span className="text-xs uppercase font-bold text-ink-muted block">Learners</span>
                  <span className="font-bold text-secondary">{campus.studentsCount}</span>
                </div>
              </div>

              <div className="space-y-1 text-xs text-ink-muted">
                <div className="flex items-center justify-between">
                  <span>Curriculum Blueprint:</span>
                  <span className="font-semibold text-ink">
                    {campus.blueprintSynced ? "Synced ✓" : "Pending Sync"}
                  </span>
                </div>
                <div className="flex items-center justify-between truncate">
                  <span>LMS Binding:</span>
                  <span className="font-mono text-xs truncate max-w-[140px] text-slate-700">
                    {campus.moodleSite.replace(/^https?:\/\//, "")}
                  </span>
                </div>
              </div>
            </div>

            <div className="mt-3 flex items-center justify-between border-t border-border pt-4">
              <Link
                to="/institution-detail"
                className={`${DESIGN_PRESETS.btnPrimary} inline-flex w-full items-center justify-center gap-1.5 py-2 text-xs`}
              >
                <span>Open campus profile</span>
                <ArrowRight size={13} aria-hidden />
              </Link>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
