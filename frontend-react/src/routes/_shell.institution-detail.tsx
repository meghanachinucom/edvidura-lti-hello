import type React from "react";
import { useEffect, useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import { Building2, Save, ArrowLeft } from "lucide-react";
import { t } from "@/i18n";
import { PageHeading } from "@/components/shared/PageHeading";
import { ErrorAlert } from "@/components/shared/ErrorAlert";
import { StatusBanner } from "@/components/shared/StatusBanner";
import { api } from "@/lib/api";
import { DESIGN_PRESETS } from "@/lib/designSystem";

export const Route = createFileRoute("/_shell/institution-detail")({
  head: () => ({
    meta: [
      { title: "Institution profile" + t("app.titleSuffix") },
      {
        name: "description",
        content: "Institution profile, accreditation details, and LTI 1.3 LMS settings.",
      },
      {
        property: "og:title",
        content: "Institution profile" + t("app.titleSuffix"),
      },
      {
        property: "og:description",
        content: "Institution profile, accreditation details, and LTI 1.3 LMS settings.",
      },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: InstitutionProfilePage,
});

const inputClass = DESIGN_PRESETS.input;

export function InstitutionProfilePage() {
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saveSuccess, setSaveSuccess] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);

  const [instName, setInstName] = useState("");
  const [instLocation, setInstLocation] = useState("");
  const [instBoard, setInstBoard] = useState("");
  const [defaultLang, setDefaultLang] = useState("en-IN");
  const [passThreshold, setPassThreshold] = useState(70);
  const [accreditationCode, setAccreditationCode] = useState("");
  const [academicYear, setAcademicYear] = useState("");

  const loadInstitution = () => {
    setLoading(true);
    setLoadError(null);
    api
      .get<{ institution?: any }>("/api/v1/app/institution")
      .then((res) => {
        const inst = res?.institution;
        if (!inst) {
          setLoadError("Institution profile could not be loaded. You can still edit and retry save.");
          return;
        }
        if (inst.name) setInstName(String(inst.name));
        if (inst.location) setInstLocation(String(inst.location));
        if (inst.board) setInstBoard(String(inst.board));
        if (inst.default_language) setDefaultLang(String(inst.default_language));
        if (inst.passing_threshold != null) setPassThreshold(Number(inst.passing_threshold));
        if (inst.accreditation_code) setAccreditationCode(String(inst.accreditation_code));
        if (inst.academic_year) setAcademicYear(String(inst.academic_year));
      })
      .catch(() => {
        setLoadError("Could not reach the institution service. Check your connection and try again.");
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadInstitution();
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSaveSuccess(null);
    setSaveError(null);
    try {
      await api.put("/api/v1/app/institution", {
        name: instName.trim(),
        location: instLocation.trim(),
        board: instBoard.trim(),
        default_language: defaultLang,
        passing_threshold: Number(passThreshold),
        accreditation_code: accreditationCode.trim(),
        academic_year: academicYear.trim(),
      });
      setSaveSuccess("Institution settings saved.");
    } catch {
      setSaveError("Could not save institution settings. Please try again.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className={DESIGN_PRESETS.pageContainer}>
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <Link
            to="/school-admin"
            className="mb-1 inline-flex min-h-11 items-center gap-1.5 text-xs font-semibold text-ink underline"
          >
            <ArrowLeft size={13} aria-hidden />
            <span>Back to school admin</span>
          </Link>
          <PageHeading
            text="Institution profile"
            context="Campus identity, evaluation defaults, and LMS binding for this school."
          />
        </div>
        <Link
          to="/institutions"
          className={`${DESIGN_PRESETS.btnSecondary} inline-flex items-center gap-1.5 text-xs`}
        >
          <Building2 size={14} aria-hidden />
          <span>Campus directory</span>
        </Link>
      </div>

      {loadError && <ErrorAlert message={loadError} onRetry={loadInstitution} />}
      {saveError && <ErrorAlert message={saveError} />}
      {saveSuccess && (
        <StatusBanner variant="success">
          {saveSuccess}{" "}
          <button type="button" onClick={() => setSaveSuccess(null)} className="underline">
            Dismiss
          </button>
        </StatusBanner>
      )}

      <section className={`${DESIGN_PRESETS.sectionCard} space-y-4`}>
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div>
            <h2 className="font-heading text-xl font-bold text-ink">
              {instName || (loading ? "Loading…" : "Institution")}
            </h2>
            <p className="mt-0.5 text-xs text-ink-muted">
              {accreditationCode ? (
                <>
                  Accreditation: <span className="font-mono text-ink">{accreditationCode}</span>
                  {academicYear ? <> · Academic year: {academicYear}</> : null}
                </>
              ) : (
                "Profile fields load from the institution API when available."
              )}
            </p>
          </div>
          <span className="inline-flex items-center gap-1.5 rounded-control border border-border bg-page-bg px-3 py-1.5 text-xs font-semibold text-ink">
            LTI 1.3 Advantage
          </span>
        </div>

        <div className="grid grid-cols-2 gap-3 border-t border-border pt-3 md:grid-cols-4">
          <div className={DESIGN_PRESETS.kpiCard}>
            <span className="block text-xs font-semibold uppercase tracking-wide text-ink-muted">
              Passing threshold
            </span>
            <p className="mt-0.5 font-heading text-xl font-bold text-ink">{passThreshold}%</p>
            <span className="text-xs text-ink-muted">Mastery cutoff</span>
          </div>
          <div className={DESIGN_PRESETS.kpiCard}>
            <span className="block text-xs font-semibold uppercase tracking-wide text-ink-muted">
              Default language
            </span>
            <p className="mt-0.5 font-heading text-xl font-bold text-ink">{defaultLang}</p>
            <span className="text-xs text-ink-muted">UI locale</span>
          </div>
          <div className={DESIGN_PRESETS.kpiCard}>
            <span className="block text-xs font-semibold uppercase tracking-wide text-ink-muted">
              Board
            </span>
            <p className="mt-0.5 truncate font-heading text-base font-bold text-ink">
              {instBoard || "—"}
            </p>
            <span className="text-xs text-ink-muted">Affiliation</span>
          </div>
          <div className={DESIGN_PRESETS.kpiCard}>
            <span className="block text-xs font-semibold uppercase tracking-wide text-ink-muted">
              Location
            </span>
            <p className="mt-0.5 truncate font-heading text-base font-bold text-ink">
              {instLocation || "—"}
            </p>
            <span className="text-xs text-ink-muted">Campus address</span>
          </div>
        </div>
      </section>

      <section className={`${DESIGN_PRESETS.sectionCard} space-y-5`}>
        <div className="border-b border-border pb-3">
          <h3 className="font-heading text-base font-bold text-ink">Profile & governance</h3>
          <p className="text-xs text-ink-muted">
            Update institutional defaults, evaluation cutoffs, and primary language.
          </p>
        </div>

        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-ink" htmlFor="inst-name">
                Institution name *
              </label>
              <input
                id="inst-name"
                type="text"
                required
                value={instName}
                onChange={(e) => setInstName(e.target.value)}
                className={inputClass}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-ink" htmlFor="inst-location">
                Campus address
              </label>
              <input
                id="inst-location"
                type="text"
                value={instLocation}
                onChange={(e) => setInstLocation(e.target.value)}
                className={inputClass}
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-semibold text-ink" htmlFor="inst-board">
                Educational board
              </label>
              <input
                id="inst-board"
                type="text"
                value={instBoard}
                onChange={(e) => setInstBoard(e.target.value)}
                className={inputClass}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-ink" htmlFor="inst-lang">
                Default UI language
              </label>
              <select
                id="inst-lang"
                value={defaultLang}
                onChange={(e) => setDefaultLang(e.target.value)}
                className={DESIGN_PRESETS.select}
              >
                <option value="en-IN">English (India)</option>
                <option value="hi-IN">Hindi (हिंदी)</option>
                <option value="te-IN">Telugu (తెలుగు)</option>
                <option value="ta-IN">Tamil (தமிழ்)</option>
                <option value="mr-IN">Marathi (मराठी)</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-ink" htmlFor="inst-pass">
                Minimum quiz passing score (%)
              </label>
              <input
                id="inst-pass"
                type="number"
                min={50}
                max={95}
                value={passThreshold}
                onChange={(e) => setPassThreshold(Number(e.target.value))}
                className={inputClass}
              />
            </div>
          </div>

          <div className="flex justify-end border-t border-border pt-3">
            <button
              type="submit"
              disabled={saving}
              className={`${DESIGN_PRESETS.btnPrimary} inline-flex items-center gap-2 text-xs`}
            >
              <Save size={15} aria-hidden />
              <span>{saving ? "Saving…" : "Save institution settings"}</span>
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
