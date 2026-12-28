import { useEffect, useRef, useState, type ComponentType } from "react";
import { Link, useLocation } from "@tanstack/react-router";
import {
  Activity,
  Building2,
  ChevronDown,
  ClipboardCheck,
  FileText,
  GraduationCap,
  Library,
  Lightbulb,
  ListChecks,
  Menu,
  MessageCircle,
  Route,
  Video,
  X,
  LogOut,
  ArrowLeft,
  type LucideIcon,
} from "lucide-react";
import { t, useLocale } from "@/i18n";
import { isNavItemActive, roleMoreNav, rolePrimaryNav, type NavItem } from "@/data/nav";
import { useRole } from "@/components/shell/RoleContext";
import { LanguageSelector } from "@/components/shared/VoiceControls";
import {
  BrandLogo,
  BrandMark,
  IconBlocks,
  IconBook,
  IconCap,
  IconChart,
  IconChevron,
  IconCog,
  IconCube,
  IconHome,
  IconLink,
  IconQuiz,
  IconShield,
  IconSpark,
  IconUsers,
} from "@/components/brand";

type NavIcon = ComponentType<{ size?: number; strokeWidth?: number; className?: string }>;

/** Approved brand icons for the core routes; lucide (same 1.75 stroke) for the long tail. */
const routeIcons: Record<string, NavIcon | LucideIcon> = {
  "/home": IconHome,
  "/lessons": IconBook,
  "/active-quizzes": IconQuiz,
  "/learn/gap": ListChecks,
  "/learn/coach": MessageCircle,
  "/learn/flashcards": ClipboardCheck,
  "/learn/micro": Video,
  "/manuals": Library,
  "/learn/analytics": IconChart,
  "/learn/activity": Activity,
  "/xr-store": IconCube,
  "/teacher/attempts": ClipboardCheck,
  "/practice-journey": Route,
  "/teacher/content": FileText,
  "/teacher/analytics": IconChart,
  "/teacher/activity": Activity,
  "/teacher/manuals": Library,
  "/teacher/studio": Video,
  "/lti-integration": IconLink,
  "/teacher/ai": IconSpark,
  "/teacher/coach/insights": Lightbulb,
  "/teacher/coach/shortcuts": MessageCircle,
  "/teacher/skills": GraduationCap,
  "/teacher/sme": IconShield,
  "/teacher/dct": Video,
  "/student-directory": IconUsers,
  "/institutions": Building2,
  "/school-admin": IconHome,
  "/school-admin/teachers": IconUsers,
  "/school-admin/classes": IconCap,
  "/school-admin/students": IconUsers,
  "/school-admin/analytics": IconChart,
  "/school-admin/activity": Activity,
  "/institution-detail": IconCog,
  "/blocks": IconBlocks,
};

function NavLink({
  item,
  selected,
  onNavigate,
}: {
  item: NavItem;
  selected: boolean;
  onNavigate: () => void;
}) {
  const Icon = routeIcons[item.to] ?? FileText;
  return (
    <Link
      to={item.to}
      data-nav
      data-selected={selected ? "true" : "false"}
      activeOptions={{ exact: true }}
      aria-current={selected ? "page" : undefined}
      title={t(item.labelKey)}
      onClick={onNavigate}
      className="sb-link group tablet:justify-center tablet:px-0 desktop:justify-start desktop:px-3"
    >
      <Icon
        aria-hidden
        size={20}
        strokeWidth={1.75}
        className={`shrink-0 ${selected ? "opacity-100" : "opacity-85"}`}
      />
      <span className="tablet:hidden desktop:inline">{t(item.labelKey)}</span>
      <span
        role="tooltip"
        className="pointer-events-none absolute left-full top-1/2 z-50 ml-2 hidden -translate-y-1/2 whitespace-nowrap rounded-control bg-ink px-3 py-2 text-xs text-white shadow-md tablet:group-hover:block tablet:group-focus-visible:block desktop:hidden"
      >
        {t(item.labelKey)}
      </span>
    </Link>
  );
}

function initialsOf(value: string | undefined): string {
  const parts = (value ?? "")
    .trim()
    .split(/[\s._-]+/)
    .filter(Boolean);
  if (parts.length === 0) return "EV";
  const first = parts[0] ?? "";
  const last = parts[parts.length - 1] ?? "";
  if (parts.length === 1) return first.slice(0, 2).toUpperCase();
  return ((first[0] ?? "") + (last[0] ?? "")).toUpperCase();
}

export function TopNav() {
  useLocale();
  const { session, signOut, role } = useRole();
  const { pathname } = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [narrow, setNarrow] = useState(false);
  const asideRef = useRef<HTMLElement>(null);
  const menuButtonRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    const mq = window.matchMedia("(max-width: 767px)");
    const sync = () => setNarrow(mq.matches);
    sync();
    mq.addEventListener("change", sync);
    return () => mq.removeEventListener("change", sync);
  }, []);

  useEffect(() => {
    if (!mobileOpen) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setMobileOpen(false);
        menuButtonRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    const first = asideRef.current?.querySelector<HTMLElement>("a, button");
    first?.focus();
    return () => window.removeEventListener("keydown", onKey);
  }, [mobileOpen]);
  const primary = rolePrimaryNav[role];
  const more = roleMoreNav[role];
  const moreActive = more.some((item) => isNavItemActive(pathname, item.to));
  const [moreOpen, setMoreOpen] = useState(moreActive);

  const closeMobile = () => setMobileOpen(false);
  const roleLabel = t(`roles.${role}`);

  return (
    <>
      <button
        ref={menuButtonRef}
        type="button"
        className="fixed left-3 top-3 z-40 inline-flex size-11 items-center justify-center rounded-control border border-border bg-surface text-ink shadow-card tablet:hidden"
        aria-label={mobileOpen ? t("sidebar.closeMenu") : t("sidebar.openMenu")}
        aria-expanded={mobileOpen}
        aria-controls="role-navigation"
        onClick={() => setMobileOpen((open) => !open)}
      >
        {mobileOpen ? <X aria-hidden size={20} /> : <Menu aria-hidden size={22} />}
      </button>
      {mobileOpen && (
        <button
          type="button"
          className="fixed inset-0 z-40 bg-teal-950/60 tablet:hidden"
          aria-label={t("sidebar.closeMenu")}
          onClick={closeMobile}
        />
      )}
      <aside
        ref={asideRef}
        inert={narrow && !mobileOpen ? true : undefined}
        aria-hidden={narrow && !mobileOpen ? true : undefined}
        className={`${mobileOpen ? "translate-x-0" : "-translate-x-full"} brand-sidebar fixed inset-y-0 left-0 z-50 flex w-64 flex-col transition-transform duration-200 tablet:translate-x-0 tablet:w-[72px] desktop:w-60`}
      >
        <div className="flex shrink-0 items-center justify-between px-[22px] pb-3 pt-5 tablet:justify-center tablet:px-0 desktop:justify-start desktop:px-[22px]">
          <Link
            to="/"
            data-nav
            onClick={closeMobile}
            className="flex items-center tablet:hidden desktop:flex"
            title="EdVidura"
            aria-label="EdVidura"
          >
            <BrandLogo markSize={40} wordmarkSize={24} onDark />
          </Link>
          <Link
            to="/"
            data-nav
            onClick={closeMobile}
            className="hidden tablet:flex desktop:hidden items-center justify-center"
            title="EdVidura"
            aria-label="EdVidura"
          >
            <BrandMark size={40} />
          </Link>
          <button
            type="button"
            className="inline-flex size-11 items-center justify-center rounded-control text-white hover:bg-white/10 tablet:hidden"
            aria-label={t("sidebar.closeMenu")}
            onClick={closeMobile}
          >
            <X aria-hidden size={20} />
          </button>
        </div>

        {session?.className ? (
          <div className="mx-3.5 mb-3 sb-card flex items-center gap-2.5 p-2.5 tablet:hidden desktop:flex">
            <span
              aria-hidden
              className="grid size-[34px] shrink-0 place-items-center rounded-[9px] bg-gradient-to-br from-orange-300 to-orange-500 font-heading text-[13px] font-extrabold text-teal-950"
            >
              {initialsOf(session.className)}
            </span>
            <span className="min-w-0 flex-1">
              <span className="block truncate font-heading text-[13.5px] font-bold leading-tight text-white">
                {session.className}
              </span>
              <span className="block truncate text-xs text-sidebar-ink/80">{roleLabel}</span>
            </span>
            <IconChevron size={18} className="shrink-0 opacity-60" />
          </div>
        ) : null}

        <nav
          id="role-navigation"
          aria-label={t("nav.primary")}
          className="min-h-0 flex-1 overflow-y-auto px-3.5 pb-3 tablet:px-3 desktop:px-3.5"
        >
          <p className="sb-label pt-1 tablet:hidden desktop:block">{t("nav.primarySection")}</p>
          <ul className="space-y-0.5">
            {primary.map((item) => (
              <li key={item.to}>
                <NavLink
                  item={item}
                  selected={isNavItemActive(pathname, item.to)}
                  onNavigate={closeMobile}
                />
              </li>
            ))}
          </ul>

          {more.length > 0 && (
            <div className="mt-2">
              <button
                type="button"
                className="sb-label flex w-full min-h-11 items-center justify-between gap-2 rounded-control text-left hover:bg-white/5 tablet:justify-center tablet:px-0 desktop:justify-between desktop:px-3"
                aria-expanded={moreOpen}
                onClick={() => setMoreOpen((v) => !v)}
              >
                <span className="tablet:hidden desktop:inline">{t("nav.moreSection")}</span>
                <ChevronDown
                  aria-hidden
                  size={16}
                  className={`shrink-0 transition-transform ${moreOpen ? "rotate-180" : ""}`}
                />
              </button>
              {moreOpen && (
                <ul className="space-y-0.5">
                  {more.map((item) => (
                    <li key={item.to}>
                      <NavLink
                        item={item}
                        selected={isNavItemActive(pathname, item.to)}
                        onNavigate={closeMobile}
                      />
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </nav>

        <div className="shrink-0 border-t border-white/10 p-3 tablet:px-2 desktop:p-3">
          <div className="mb-2 tablet:hidden desktop:block">
            <LanguageSelector className="w-full justify-between text-sidebar-ink [&_svg]:text-sidebar-ink" />
          </div>
          <div className="sb-card mb-2 flex items-center gap-2.5 p-2.5 tablet:hidden desktop:flex">
            <span
              aria-hidden
              className="grid size-9 shrink-0 place-items-center rounded-full bg-gradient-to-br from-teal-300 to-teal-600 font-heading text-[13px] font-extrabold text-teal-950"
            >
              {initialsOf(session?.name)}
            </span>
            <span className="min-w-0">
              <span className="block truncate font-heading text-[13.5px] font-bold text-white">
                {session?.name}
              </span>
              <span className="block truncate text-xs text-sidebar-ink/80">{roleLabel}</span>
            </span>
          </div>
          <a
            data-nav
            className="sb-link group text-[13px] tablet:justify-center tablet:px-0 desktop:justify-start desktop:px-3"
            title={
              session?.lmsReturnUrl?.includes("localhost:8085")
                ? t("nav.backToMoodle")
                : "Switch Persona / Review Portal"
            }
            href={
              session?.lmsReturnUrl?.includes("localhost:8085") ? session.lmsReturnUrl : "/review"
            }
            onClick={(e) => {
              e.preventDefault();
              const dest = session?.lmsReturnUrl?.includes("localhost:8085")
                ? session.lmsReturnUrl
                : "/review";
              window.location.href = dest;
            }}
          >
            <ArrowLeft
              aria-hidden
              size={18}
              strokeWidth={1.75}
              className="hidden tablet:block desktop:hidden"
            />
            <span className="tablet:hidden desktop:inline">
              {session?.lmsReturnUrl?.includes("localhost:8085")
                ? t("nav.backToMoodle")
                : "Review Portal / Personas"}
            </span>
          </a>
          <button
            type="button"
            className="sb-link group w-full text-left text-[13px] tablet:justify-center tablet:px-0 desktop:justify-start desktop:px-3"
            title={t("nav.signOut")}
            onClick={() => signOut()}
          >
            <LogOut
              aria-hidden
              size={18}
              strokeWidth={1.75}
              className="hidden tablet:block desktop:hidden"
            />
            <span className="tablet:hidden desktop:inline">{t("nav.signOut")}</span>
          </button>
        </div>
      </aside>
    </>
  );
}
