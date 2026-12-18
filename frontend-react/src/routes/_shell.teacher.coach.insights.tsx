import { useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import { Lightbulb, Send, CheckCircle2, Video } from "lucide-react";
import { t } from "@/i18n";
import { PageHeading } from "@/components/shared/PageHeading";
import { StatusBanner } from "@/components/shared/StatusBanner";
import { EmptyState } from "@/components/shared/EmptyState";
import { api } from "@/lib/api";
import { seedFallbackEnabled } from "@/lib/seedFallback";
import { DESIGN_PRESETS } from "@/lib/designSystem";

export const Route = createFileRoute("/_shell/teacher/coach/insights")({
  head: () => ({
    meta: [
      { title: "Coach Doubts & Pedagogical Insights" + t("app.titleSuffix") },
      {
        name: "description",
        content:
          "AI Tutor doubt analytics, most-missed concepts, and 1-click remedial reel dispatch.",
      },
      {
        property: "og:title",
        content: "Coach Doubts & Pedagogical Insights" + t("app.titleSuffix"),
      },
      {
        property: "og:description",
        content:
          "AI Tutor doubt analytics, most-missed concepts, and 1-click remedial reel dispatch.",
      },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: CoachInsightsPage,
});

interface TopDoubt {
  id: string;
  rank: number;
  question: string;
  concept: string;
  frequency: number;
  remediationTopic: string;
  takeaway: string;
  published?: boolean;
}

const SEED_DOUBTS: TopDoubt[] = [
  {
    id: "d-1",
    rank: 1,
    question:
      "Why does the inequality sign flip when dividing or multiplying by a negative number?",
    concept: "Inequalities & Directional Signs",
    frequency: 7,
    remediationTopic: "Inequality Sign Flips Explained",
    takeaway:
      "Multiplying or dividing by a negative mirrors the number line across zero, reversing which side is greater.",
    published: false,
  },
  {
    id: "d-2",
    rank: 2,
    question:
      "How to isolate variables when terms with x appear on BOTH sides of the equals sign?",
    concept: "Two-Sided Linear Equations",
    frequency: 5,
    remediationTopic: "Moving Variables to One Side",
    takeaway:
      "Collect all variable terms on one side by adding or subtracting the smaller variable term first.",
    published: false,
  },
  {
    id: "d-3",
    rank: 3,
    question: "What is the difference between -x² and (-x)² in algebraic order of operations?",
    concept: "Exponents & Grouping Symbols",
    frequency: 4,
    remediationTopic: "Negative Base vs Negative Expression",
    takeaway:
      "Exponents apply only to what they touch directly unless parentheses group the negative sign inside.",
    published: false,
  },
  {
    id: "d-4",
    rank: 4,
    question: "How to distribute fractional multipliers like 1/2(4x - 6)?",
    concept: "Distributive Property with Fractions",
    frequency: 4,
    remediationTopic: "Distributing Fractions Step-by-Step",
    takeaway:
      "Multiply the numerator into each term inside, then divide each term by the denominator.",
    published: false,
  },
  {
    id: "d-5",
    rank: 5,
    question: "Setting up equations from word problems involving rates and fixed entry fees.",
    concept: "Algebraic Modeling & Word Problems",
    frequency: 3,
    remediationTopic: "Translating Words to Equation Form: Total = Flat Fee + (Rate × Quantity)",
    takeaway:
      "Identify the starting constant (flat fee) and attach the variable to the rate that varies per event.",
    published: false,
  },
];

export function CoachInsightsPage() {
  const [doubts, setDoubts] = useState<TopDoubt[]>(() =>
    seedFallbackEnabled() ? SEED_DOUBTS : [],
  );

  const [publishingId, setPublishingId] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const handlePublishRemedialReel = async (doubt: TopDoubt) => {
    setPublishingId(doubt.id);
    setSuccessMsg(null);
    try {
      await api.post("/api/v1/app/dct/plans", {
        title: doubt.remediationTopic,
        topic: `Algebra I · ${doubt.concept}`,
        category: "algebra",
        target_skill: doubt.concept,
        takeaway: doubt.takeaway,
        question: `Check: ${doubt.question}`,
        options: ["Concept understood", "Need more practice", "Review lesson notes", "Ask Vidura"],
        answer: "A",
        duration: "45s",
      });
      setDoubts((prev) => prev.map((d) => (d.id === doubt.id ? { ...d, published: true } : d)));
      setSuccessMsg(
        `Published remedial concept reel "${doubt.remediationTopic}" directly to Class 8 student reels feed!`,
      );
    } catch (err: any) {
      if (seedFallbackEnabled()) {
        setDoubts((prev) => prev.map((d) => (d.id === doubt.id ? { ...d, published: true } : d)));
        setSuccessMsg(`Published remedial reel "${doubt.remediationTopic}" to Class 8.`);
      } else {
        setSuccessMsg(err?.message || "Failed to publish remedial reel.");
      }
    } finally {
      setPublishingId(null);
    }
  };

  return (
    <div className={DESIGN_PRESETS.pageContainer}>
      <PageHeading
        text="Coach insights"
        context="Common Ask Vidura doubts and one-click remedial reels for your classes."
        action={
          <Link
            to="/teacher/dct"
            className={`${DESIGN_PRESETS.btnPrimary} inline-flex items-center gap-2 text-xs`}
          >
            <Video size={15} aria-hidden />
            <span>Micro-learning studio</span>
          </Link>
        }
      />

      {successMsg && (
        <StatusBanner variant="success">
          {successMsg}{" "}
          <button type="button" onClick={() => setSuccessMsg(null)} className="underline">
            Dismiss
          </button>
        </StatusBanner>
      )}

      <div className={DESIGN_PRESETS.kpiGrid}>
        <article className={DESIGN_PRESETS.kpiCard}>
          <span className="block text-xs font-semibold uppercase tracking-wide text-ink-muted">
            Tracked doubts
          </span>
          <p className="mt-1 font-heading text-2xl font-extrabold text-ink">{doubts.length}</p>
          <span className="text-xs text-ink-muted">In this insights list</span>
        </article>
        <article className={DESIGN_PRESETS.kpiCard}>
          <span className="block text-xs font-semibold uppercase tracking-wide text-ink-muted">
            Total prompts
          </span>
          <p className="mt-1 font-heading text-2xl font-extrabold text-ink">
            {doubts.reduce((n, d) => n + d.frequency, 0)}
          </p>
          <span className="text-xs text-ink-muted">Sum of listed frequencies</span>
        </article>
        <article className={DESIGN_PRESETS.kpiCard}>
          <span className="block text-xs font-semibold uppercase tracking-wide text-ink-muted">
            Top concept
          </span>
          <p className="mt-1 truncate font-heading text-lg font-extrabold text-ink">
            {doubts[0]?.concept ?? "—"}
          </p>
          <span className="text-xs text-ink-muted">
            {doubts[0] ? `${doubts[0].frequency} prompts` : "No doubts loaded"}
          </span>
        </article>
        <article className={DESIGN_PRESETS.kpiCard}>
          <span className="block text-xs font-semibold uppercase tracking-wide text-ink-muted">
            Reels published
          </span>
          <p className="mt-1 font-heading text-2xl font-extrabold text-ink">
            {doubts.filter((d) => d.published).length}
          </p>
          <span className="text-xs text-ink-muted">From this page</span>
        </article>
      </div>

      <section className={`${DESIGN_PRESETS.sectionCard} space-y-4`}>
        <div className="flex items-center gap-2 border-b border-border pb-3">
          <Lightbulb size={18} className="text-ink-muted" aria-hidden />
          <div>
            <h2 className="font-heading text-base font-bold text-ink">Common doubts</h2>
            <p className="text-xs text-ink-muted">Ranked by frequency from Ask Vidura sessions.</p>
          </div>
        </div>

        {doubts.length === 0 ? (
          <EmptyState
            title="No coach doubts yet"
            help="Doubts appear here when learners ask Vidura about class topics."
          />
        ) : (
          <div className="space-y-3">
            {doubts.map((doubt) => (
              <div
                key={doubt.id}
                className="flex flex-col justify-between gap-4 rounded-control border border-border bg-page-bg p-4 md:flex-row md:items-center"
              >
                <div className="flex items-start gap-3">
                  <span className="flex size-7 shrink-0 items-center justify-center rounded-control border border-border bg-surface font-heading text-xs font-bold text-ink">
                    #{doubt.rank}
                  </span>
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded-control border border-border bg-surface px-2 py-0.5 text-xs font-semibold text-ink">
                        {doubt.concept}
                      </span>
                      <span className="text-xs text-ink-muted">{doubt.frequency} prompts</span>
                    </div>
                    <h3 className="text-sm font-bold text-ink">"{doubt.question}"</h3>
                    <p className="text-xs leading-relaxed text-ink-muted">{doubt.takeaway}</p>
                  </div>
                </div>

                <div className="flex shrink-0 items-center gap-2 border-t border-border pt-2 md:border-t-0 md:pt-0">
                  {doubt.published ? (
                    <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-ink">
                      <CheckCircle2 size={14} aria-hidden />
                      Reel published
                    </span>
                  ) : (
                    <button
                      type="button"
                      disabled={publishingId === doubt.id}
                      onClick={() => handlePublishRemedialReel(doubt)}
                      className={`${DESIGN_PRESETS.btnPrimary} inline-flex items-center gap-1.5 text-xs`}
                    >
                      <Send size={13} aria-hidden />
                      <span>
                        {publishingId === doubt.id ? "Publishing…" : "Publish remedial reel"}
                      </span>
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
