/**
 * EdVidura Master Design System Registry
 *
 * Single source of truth for design tokens, typography, component presets,
 * and global styling conventions derived from origin/feature/frontend.
 *
 * All screens must consume these tokens and classes to ensure consistent
 * global propagation of future design and theme changes.
 */

export const DESIGN_TOKENS = {
  colors: {
    pageBg: "var(--page-bg)",
    surface: "var(--surface)",
    surfaceRaised: "var(--surface-raised)",
    ink: "var(--ink)",
    inkMuted: "var(--ink-muted)",
    border: "var(--border)",
    borderControl: "var(--border-control)",
    accent: "var(--accent)",
    accentInk: "var(--accent-ink)",
    secondary: "var(--secondary)",
    highlight: "var(--highlight)",
    success: "var(--success)",
    warning: "var(--warning)",
    error: "var(--error)",
    focusRing: "var(--focus-ring)",
    primary: "var(--primary)",
    topbar: "var(--topbar)",
    buttonMain: "var(--button-main)",
    selected: "var(--selected)",
    accentText: "var(--accent-text)",
  },
  /** Approved brand palette (teal primary, warm orange accent, cool neutrals). */
  brand: {
    teal: {
      950: "var(--teal-950)",
      900: "var(--teal-900)",
      800: "var(--teal-800)",
      700: "var(--teal-700)",
      600: "var(--teal-600)",
      500: "var(--teal-500)",
      300: "var(--teal-300)",
      100: "var(--teal-100)",
      50: "var(--teal-50)",
    },
    orange: {
      700: "var(--orange-700)",
      600: "var(--orange-600)",
      500: "var(--orange-500)",
      300: "var(--orange-300)",
      100: "var(--orange-100)",
      50: "var(--orange-50)",
    },
    semantic: {
      success: "var(--success-fill)",
      warning: "var(--warning-fill)",
      danger: "var(--danger-fill)",
      info: "var(--info-fill)",
    },
  },
  shadows: {
    card: "var(--shadow-1)",
    raised: "var(--shadow-2)",
    focusGlow: "var(--ring-glow)",
  },
  radii: {
    surface: "18px", // var(--radius-surface): cards, KPI tiles
    panel: "24px", // var(--radius-panel): modals, hero panels
    control: "10px", // var(--radius-control): buttons, inputs
    full: "9999px",
  },
  typography: {
    fontSans: "var(--font-sans)",
    fontHeading: "var(--font-heading)",
    fontMono: "var(--font-mono)",
    weights: {
      normal: 400,
      medium: 500,
      semibold: 600,
      bold: 700,
      extrabold: 800,
    },
  },
  breakpoints: {
    mobileMax: 639,
    tablet: 640,
    desktop: 1280,
  },
  layout: {
    maxContentWidth: "960px", // max-w-content
    maxReadingWidth: "68ch", // max-w-reading
    touchMinHeight: "44px", // min-h-11
  },
} as const;

/**
 * Standard CSS class presets for building screens.
 * Use these presets across all routes to guarantee uniform styling and
 * instantaneous propagation when global tokens or rules are adjusted.
 */
export const DESIGN_PRESETS = {
  // Page Containers
  pageContainer: "mx-auto w-full max-w-content space-y-6 px-4 pb-28 pt-8 tablet:pb-8",
  pageHeaderRow: "flex items-center justify-between gap-4",

  // Grid & Multi-Column Layouts
  studioGrid: "studio-grid",
  kpiGrid: "grid grid-cols-2 gap-4 tablet:flex tablet:flex-wrap tablet:gap-10",

  // Cards & Containers
  card: "rounded-surface border border-border bg-surface p-5 shadow-card",
  sectionCard: "section-card rounded-surface border border-border bg-surface p-5",
  kpiCard: "kpi-figure rounded-surface border border-border bg-surface p-5",

  // Form Controls (min 44px accessible touch target)
  input:
    "min-h-11 w-full rounded-control border border-border-control bg-surface px-3 py-2 text-ink focus-visible:border-teal-500 focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-teal-500/35",
  select:
    "min-h-11 w-full rounded-control border border-border-control bg-surface px-3 text-ink focus-visible:border-teal-500 focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-teal-500/35",
  textarea:
    "w-full rounded-control border border-border-control bg-surface px-3 py-2 text-ink focus-visible:border-teal-500 focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-teal-500/35",

  // Action Buttons
  btnPrimary: "btn-primary",
  btnSecondary: "btn-secondary",
  btnAccent: "btn-accent",
  btnGhost: "btn-ghost",
  btnDanger: "btn-danger",
  iconBtn: "icon-btn inline-flex min-h-11 min-w-11 items-center justify-center rounded-control",

  // Badges & Status
  badgeDraft:
    "inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold bg-tertiary-container text-tertiary",
  badgeSuccess:
    "inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold bg-secondary-container text-secondary",

  // Typography Elements
  heading1: "font-heading text-2xl font-extrabold tracking-[-0.025em] text-ink tablet:text-3xl",
  heading2: "font-heading text-lg font-bold tracking-tight text-ink tablet:text-[22px]",
  eyebrow: "eyebrow",
  leadParagraph: "max-w-reading text-ink",
  mutedNote: "text-sm text-ink-muted",
  metricNumber: "kpi-figure dd text-2xl font-extrabold text-metric tablet:text-3xl",
} as const;
