import { useId } from "react";
import { Link } from "@tanstack/react-router";
import { t } from "@/i18n";
import { questionFailRates, skillGaps } from "@/data/teacherInsights";

/**
 * M4 Quiet Class Radar: item fail rates as bars with always-visible values.
 * Counts and rates only — never learner names.
 */
export function QuietClassRadar({
  onSkillHighlight,
}: {
  onSkillHighlight?: (code: string | null) => void;
}) {
  const id = useId();
  const s = (k: string, v?: Record<string, string | number>) => t(`TC-01.${k}`, v);
  return (
    <section
      aria-labelledby={`${id}-t`}
      className="rounded-surface border border-border bg-surface p-4"
    >
      <h2 id={`${id}-t`} className="font-heading text-[22px] text-ink">
        {s("radarTitle")}
      </h2>
      <p className="mt-1 text-sm text-ink-muted">{s("radarCaption")}</p>
      <ul className="mt-4 space-y-3">
        {questionFailRates.map((q) => (
          <li
            key={q.id}
            onMouseEnter={() => onSkillHighlight?.(q.skillCode)}
            onMouseLeave={() => onSkillHighlight?.(null)}
            onFocus={() => onSkillHighlight?.(q.skillCode)}
            onBlur={(event) => {
              if (!event.currentTarget.contains(event.relatedTarget)) onSkillHighlight?.(null);
            }}
          >
            <div className="flex items-baseline justify-between gap-2">
              <span className="text-ink">{q.label}</span>
              <span className="tabular-nums text-sm font-semibold text-ink">
                {s("radarPct", { pct: q.failRate })}
              </span>
            </div>
            <div
              tabIndex={0}
              role="img"
              aria-label={s("radarBar", { label: q.label, pct: q.failRate })}
              className="mt-1 h-6 w-full rounded-surface bg-page-bg outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <div
                className="h-full rounded-surface bg-accent"
                style={{ width: `${Math.max(q.failRate, 2)}%` }}
              />
            </div>
            <div className="mt-1 flex min-h-8 flex-wrap items-center gap-x-3 text-sm">
              <span className="font-semibold text-accent-text">
                {skillGaps.find((skill) => skill.code === q.skillCode)?.title}
              </span>
              <Link
                to="/teacher/dct"
                className="inline-flex min-h-8 items-center text-secondary underline"
              >
                {t("pass2.microDrill")}
              </Link>
            </div>
          </li>
        ))}
      </ul>
      <table className="mt-4 w-full border-collapse text-sm text-ink">
        <caption className="sr-only">{s("radarTitle")}</caption>
        <thead>
          <tr className="border-b border-border text-left">
            <th scope="col" className="py-2 pr-2 font-semibold">
              Item
            </th>
            <th scope="col" className="py-2 pr-2 font-semibold">
              Skill
            </th>
            <th scope="col" className="py-2 font-semibold">
              Fail rate
            </th>
          </tr>
        </thead>
        <tbody>
          {questionFailRates.map((q) => (
            <tr key={`row-${q.id}`} className="border-b border-border last:border-0">
              <td className="py-2 pr-2">{q.label}</td>
              <td className="py-2 pr-2">
                {skillGaps.find((skill) => skill.code === q.skillCode)?.title ?? q.skillCode}
              </td>
              <td className="py-2 tabular-nums">{s("radarPct", { pct: q.failRate })}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
