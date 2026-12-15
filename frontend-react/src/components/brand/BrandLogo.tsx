import { useId } from "react";

/**
 * EdVidura brand identity (approved concept): a rounded teal tile holding a bold "V" whose right
 * arm rises into an orange spark, paired with a light "Ed" / heavy "Vidura" wordmark.
 */

type MarkVariant = "tile" | "glyph";

export function BrandMark({
  size = 40,
  variant = "tile",
  className,
  title,
}: {
  size?: number;
  /** `tile` = gradient tile (default); `glyph` = white V + orange spark, no tile (use on teal/dark). */
  variant?: MarkVariant;
  className?: string;
  title?: string;
}) {
  const gradientId = `brand-mark-${useId().replace(/[^a-zA-Z0-9_-]/g, "")}`;
  const decorative = !title;
  if (variant === "glyph") {
    return (
      <svg
        width={size}
        height={size}
        viewBox="0 0 48 48"
        className={className}
        role={decorative ? undefined : "img"}
        aria-hidden={decorative ? true : undefined}
        aria-label={title}
        focusable="false"
      >
        <path
          d="M9.5 12.5 L22 37"
          stroke="currentColor"
          strokeWidth="6"
          strokeLinecap="round"
          fill="none"
        />
        <path
          d="M22 37 L34.6 14"
          stroke="currentColor"
          strokeWidth="6"
          strokeLinecap="round"
          fill="none"
        />
        <circle cx="38.2" cy="8.8" r="5" fill="#F27D26" />
      </svg>
    );
  }
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 48 48"
      className={className}
      role={decorative ? undefined : "img"}
      aria-hidden={decorative ? true : undefined}
      aria-label={title}
      focusable="false"
    >
      <defs>
        <linearGradient id={gradientId} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#1FA39B" />
          <stop offset="1" stopColor="#0A3E40" />
        </linearGradient>
      </defs>
      <rect width="48" height="48" rx="13" fill={`url(#${gradientId})`} />
      <path
        d="M12.5 14.5 L23 34.5"
        stroke="#fff"
        strokeWidth="5.4"
        strokeLinecap="round"
        fill="none"
      />
      <path
        d="M23 34.5 L33.2 15.6"
        stroke="#fff"
        strokeWidth="5.4"
        strokeLinecap="round"
        fill="none"
      />
      <circle cx="36.4" cy="10.6" r="4.3" fill="#F27D26" />
    </svg>
  );
}

export function BrandWordmark({
  size = 24,
  onDark = false,
  className = "",
}: {
  /** Font size in px. */
  size?: number;
  onDark?: boolean;
  className?: string;
}) {
  return (
    <span
      className={`inline-flex items-baseline font-heading leading-none ${className}`}
      style={{ fontSize: size, letterSpacing: "-0.035em" }}
    >
      <span className={`font-medium ${onDark ? "text-teal-300" : "text-teal-700"}`}>Ed</span>
      <span className={`font-extrabold ${onDark ? "text-white" : "text-ink"}`}>Vidura</span>
    </span>
  );
}

export function BrandLogo({
  markSize = 40,
  wordmarkSize = 24,
  onDark = false,
  tagline,
  markOnly = false,
  className = "",
}: {
  markSize?: number;
  wordmarkSize?: number;
  onDark?: boolean;
  tagline?: string;
  /** Collapsed sidebar / favicon-sized placements. */
  markOnly?: boolean;
  className?: string;
}) {
  if (markOnly) {
    return (
      <span className={`inline-flex ${className}`} aria-label="EdVidura">
        <BrandMark size={markSize} title="EdVidura" />
      </span>
    );
  }
  return (
    <span className={`inline-flex items-center gap-3 ${className}`}>
      <BrandMark size={markSize} />
      <span className="flex flex-col">
        <BrandWordmark size={wordmarkSize} onDark={onDark} />
        {tagline ? (
          <span
            className={`mt-1.5 font-heading text-[0.6875rem] font-semibold uppercase tracking-[0.2em] ${
              onDark ? "text-teal-300" : "text-slate-400"
            }`}
          >
            {tagline}
          </span>
        ) : null}
      </span>
    </span>
  );
}
