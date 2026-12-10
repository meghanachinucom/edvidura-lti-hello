import { useEffect, useState } from "react";
import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import {
  BookOpen,
  Volume2,
  Layers,
  ArrowRight,
  Headphones,
  Search,
} from "lucide-react";
import { t } from "@/i18n";
import { PageHeading } from "@/components/shared/PageHeading";
import { EmptyState } from "@/components/shared/EmptyState";
import { LoadingSkeleton } from "@/components/shared/LoadingSkeleton";
import { ErrorAlert } from "@/components/shared/ErrorAlert";
import { VoiceListenButton } from "@/components/shared/VoiceControls";
import { type CoverTone, type EbookCategory, type Ebook, ebooks } from "@/data/ebooks";
import { mockState } from "@/data/mockState";
import { api } from "@/lib/api";
import { seedFallbackEnabled } from "@/lib/seedFallback";
import { adaptEbook, type BackendManualItem } from "@/lib/adapters";
import { DESIGN_PRESETS } from "@/lib/designSystem";

// LR-14 Living Interactive Textbooks Library
export const Route = createFileRoute("/_shell/manuals/")({
  head: () => ({
    meta: [
      { title: t("LR-14.title") + t("app.titleSuffix") },
      { name: "description", content: t("LR-14.empty") },
      { property: "og:title", content: t("LR-14.title") + t("app.titleSuffix") },
      { property: "og:description", content: t("LR-14.title") },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: Page,
});

const s = (k: string, v?: Record<string, string | number>) => t(`LR-14.${k}`, v);

const COVER_STYLES: Record<
  CoverTone,
  { bg: string; badge: string; text: string; subtext: string; iconColor: string }
> = {
  accent: {
    bg: "bg-gradient-to-br from-sky-100 via-blue-50 to-sky-100 border-b border-sky-200/80",
    badge: "bg-sky-200/80 text-sky-900 border border-sky-300/60",
    text: "text-slate-900",
    subtext: "text-slate-600",
    iconColor: "text-sky-700",
  },
  focus: {
    bg: "bg-gradient-to-br from-teal-100 via-emerald-50 to-teal-100 border-b border-teal-200/80",
    badge: "bg-teal-200/80 text-teal-900 border border-teal-300/60",
    text: "text-slate-900",
    subtext: "text-slate-600",
    iconColor: "text-teal-700",
  },
  amber: {
    bg: "bg-gradient-to-br from-amber-100 via-orange-50 to-amber-100 border-b border-amber-200/80",
    badge: "bg-amber-200/80 text-amber-900 border border-amber-300/60",
    text: "text-slate-900",
    subtext: "text-slate-600",
    iconColor: "text-amber-800",
  },
  emerald: {
    bg: "bg-gradient-to-br from-emerald-100 via-green-50 to-emerald-100 border-b border-emerald-200/80",
    badge: "bg-emerald-200/80 text-emerald-900 border border-emerald-300/60",
    text: "text-slate-900",
    subtext: "text-slate-600",
    iconColor: "text-emerald-800",
  },
  ink: {
    bg: "bg-gradient-to-br from-indigo-100 via-violet-50 to-indigo-100 border-b border-indigo-200/80",
    badge: "bg-indigo-200/80 text-indigo-900 border border-indigo-300/60",
    text: "text-slate-900",
    subtext: "text-slate-600",
    iconColor: "text-indigo-800",
  },
};

const CATEGORY_LABELS: Record<EbookCategory, string> = {
  maths: "Mathematics",
  physical: "Physical Sciences",
  vocational: "Technical & Vocational",
  cs: "Computer Science & AI",
  life: "Life Values & Ethics",
};

function Page() {
  const navigate = useNavigate();
  const [manuals, setManuals] = useState<Ebook[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [chip, setChip] = useState<"all" | EbookCategory>("all");
  const [query, setQuery] = useState("");

  useEffect(() => {
    let active = true;
    async function fetchManuals() {
      try {
        setLoading(true);
        setError(null);
        if (mockState.library.list === "empty") {
          if (active) {
            setManuals([]);
            setLoading(false);
          }
          return;
        }
        const res = await api.get<{ manuals: BackendManualItem[] }>("/api/v1/app/manuals");
        if (active) {
          const remote = Array.isArray(res?.manuals) ? res.manuals.map(adaptEbook) : [];
          setManuals(remote.length > 0 ? remote : seedFallbackEnabled() ? ebooks : []);
        }
      } catch (err: unknown) {
        if (active) {
          if (seedFallbackEnabled()) {
            setManuals(ebooks);
          } else {
            setError(err instanceof Error ? err.message : "Failed to load manuals catalogue");
            setManuals([]);
          }
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    fetchManuals();
    return () => {
      active = false;
    };
  }, []);

  const presentCategories = Array.from(
    new Set(manuals.map((b) => b.category).filter(Boolean)),
  ) as EbookCategory[];
  const chips: Array<"all" | EbookCategory> = ["all", ...presentCategories];

  const list = manuals.filter(
    (b) =>
      (chip === "all" || b.category === chip) &&
      (b.title.toLowerCase().includes(query.trim().toLowerCase()) ||
        b.description.toLowerCase().includes(query.trim().toLowerCase())),
  );

  return (
    <div className={DESIGN_PRESETS.pageContainer}>
      <PageHeading
        text="eBooks"
        context="Open a manual to read with audiobook and concept checks when available."
      />

      <div className="flex flex-col gap-4 tablet:flex-row tablet:items-center tablet:justify-between">
        <div role="group" aria-label="Filter textbooks by subject" className="flex flex-wrap gap-2">
          {chips.map((c) => (
            <button
              key={c}
              type="button"
              aria-pressed={chip === c}
              onClick={() => setChip(c)}
              className={`min-h-10 rounded-control px-3 text-xs font-semibold transition-all border ${
                chip === c
                  ? "bg-secondary text-white border-secondary"
                  : "bg-surface border-border text-ink-muted hover:text-ink"
              }`}
            >
              {c === "all" ? "All" : CATEGORY_LABELS[c]}
            </button>
          ))}
        </div>

        <div className="relative w-full tablet:max-w-xs">
          <label htmlFor="ebook-search" className="sr-only">
            Search textbooks
          </label>
          <div className="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3 text-ink-muted">
            <Search size={16} aria-hidden />
          </div>
          <input
            id="ebook-search"
            type="search"
            placeholder="Search by title or topic…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className={DESIGN_PRESETS.input + " pl-9"}
          />
        </div>
      </div>

      {loading ? (
        <div className="space-y-4">
          <LoadingSkeleton count={3} />
        </div>
      ) : error ? (
        <ErrorAlert message={error} />
      ) : manuals.length === 0 ? (
        <EmptyState title={s("empty")} help={s("emptyHelp")} />
      ) : list.length === 0 ? (
        <EmptyState title="No matches" help="Try another subject filter or search term." />
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {list.map((b) => {
            const pct = b.currentPage && b.pages ? Math.round((b.currentPage / b.pages) * 100) : 0;
            const chapters = b.chaptersCount;
            const style = COVER_STYLES[b.cover] || COVER_STYLES.accent;
            return (
              <div
                key={b.id}
                className={`${DESIGN_PRESETS.card} group flex flex-col justify-between overflow-hidden p-0 hover:border-secondary/40 transition-colors`}
              >
                <div className={`relative p-4 ${style.bg}`}>
                  <div className="flex items-center justify-between gap-2 text-xs font-semibold">
                    <span className={`rounded-control px-2 py-0.5 font-mono font-bold ${style.badge}`}>
                      {CATEGORY_LABELS[b.category] || b.subjectCode || "Manual"}
                    </span>
                    {b.hasAudiobook ? (
                      <span
                        className={`inline-flex items-center gap-1 rounded-control px-2 py-0.5 text-xs font-bold ${style.badge}`}
                      >
                        <Headphones size={12} className={style.iconColor} aria-hidden /> Audio
                      </span>
                    ) : null}
                  </div>

                  <h3
                    className={`mt-3 font-heading text-lg font-extrabold leading-snug line-clamp-2 ${style.text}`}
                  >
                    {b.title}
                  </h3>

                  {b.author ? (
                    <p className={`mt-1 text-xs line-clamp-1 font-semibold ${style.subtext}`}>
                      {b.author}
                    </p>
                  ) : null}

                  <div
                    className={`mt-3 flex items-center gap-3 text-xs font-semibold ${style.subtext}`}
                  >
                    {chapters != null ? (
                      <span className="flex items-center gap-1">
                        <Layers size={13} className={style.iconColor} aria-hidden /> {chapters}{" "}
                        chapters
                      </span>
                    ) : null}
                    {b.pages ? (
                      <span className="flex items-center gap-1">
                        <BookOpen size={13} className={style.iconColor} aria-hidden /> {b.pages} pages
                      </span>
                    ) : null}
                  </div>
                </div>

                {/* Card Body */}
                <div className="flex flex-1 flex-col justify-between p-5 space-y-4">
                  <p className="text-sm text-slate-600 leading-relaxed line-clamp-2">
                    {b.description}
                  </p>

                  {/* Progress Indicator */}
                  <div className="space-y-1.5 pt-2 border-t border-slate-100">
                    <div className="flex justify-between items-center text-xs font-semibold text-slate-700">
                      <span>{pct > 0 ? `Progress: ${pct}%` : "Not Started"}</span>
                      <span className="text-slate-500 font-mono">
                        {b.currentPage ? `Page ${b.currentPage} of ${b.pages}` : `${b.pages} pages`}
                      </span>
                    </div>
                    <div
                      className="h-2 w-full overflow-hidden rounded-full bg-slate-100"
                      role="progressbar"
                      aria-valuenow={pct}
                      aria-valuemin={0}
                      aria-valuemax={100}
                    >
                      <div
                        className="h-full rounded-full bg-secondary transition-all duration-300"
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </div>

                  {/* Action Buttons */}
                  <div className="grid grid-cols-2 gap-2 pt-1">
                    <Link
                      to="/manuals/$manualId"
                      params={{ manualId: b.id }}
                      className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-secondary px-3 py-2.5 text-xs font-bold text-white shadow-xs transition hover:bg-secondary/90"
                    >
                      <span>Open Book</span>
                      <ArrowRight size={13} />
                    </Link>

                    <button
                      type="button"
                      onClick={() => {
                        void navigate({
                          to: "/manuals/$manualId",
                          params: { manualId: b.id },
                        });
                      }}
                      className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-xs font-semibold text-slate-800 transition hover:bg-slate-100 hover:text-slate-900"
                    >
                      <Volume2 size={14} className="text-secondary" />
                      <span>Listen Aloud</span>
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
