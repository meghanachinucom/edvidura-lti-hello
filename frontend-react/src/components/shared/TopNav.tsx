import { useState } from "react";
import { Link, useLocation } from "@tanstack/react-router";
import {
  Activity,
  BarChart3,
  BookOpen,
  Building2,
  ChevronDown,
  ClipboardCheck,
  ClipboardList,
  FileText,
  GraduationCap,
  Layers,
  Library,
  Lightbulb,
  ListChecks,
  Menu,
  MessageCircle,
  Radio,
  Route,
  School,
  Settings2,
  ShieldCheck,
  Sparkles,
  Users,
  Video,
  X,
  LogOut,
  ArrowLeft,
  Box,
  type LucideIcon,
} from "lucide-react";
import { t, useLocale } from "@/i18n";
import { isNavItemActive, roleMoreNav, rolePrimaryNav, type NavItem } from "@/data/nav";
import { useRole } from "@/components/shell/RoleContext";
import { LanguageSelector } from "@/components/shared/VoiceControls";

const routeIcons: Record<string, LucideIcon> = {
  "/home": School,
  "/lessons": BookOpen,
  "/active-quizzes": ClipboardList,
  "/learn/gap": ListChecks,
  "/learn/coach": MessageCircle,
  "/learn/flashcards": ClipboardCheck,
  "/learn/micro": Video,
  "/manuals": Library,
  "/learn/analytics": BarChart3,
  "/learn/activity": Activity,
  "/xr-store": Box,
  "/teacher/attempts": ClipboardCheck,
  "/practice-journey": Route,
  "/teacher/content": FileText,
  "/teacher/analytics": BarChart3,
  "/teacher/activity": Activity,
  "/teacher/manuals": Library,
  "/teacher/studio": Video,
  "/lti-integration": Radio,
  "/teacher/ai": Sparkles,
  "/teacher/coach/insights": Lightbulb,
  "/teacher/coach/shortcuts": MessageCircle,
  "/teacher/skills": GraduationCap,
  "/teacher/sme": ShieldCheck,
  "/teacher/dct": Video,
  "/student-directory": Users,
  "/institutions": Building2,
  "/school-admin": School,
  "/school-admin/teachers": GraduationCap,
  "/school-admin/classes": Layers,
  "/school-admin/students": Users,
  "/school-admin/analytics": BarChart3,
  "/school-admin/activity": Activity,
  "/institution-detail": Settings2,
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
      aria-current={selected ? "page" : undefined}
      title={t(item.labelKey)}
      onClick={onNavigate}
      className={`group relative flex min-h-11 items-center gap-2.5 rounded-control px-3 py-2 text-[14px] leading-snug transition-colors tablet:justify-center tablet:px-0 desktop:justify-start desktop:px-3 ${
        selected
          ? "bg-selected font-semibold text-ink"
          : "font-medium text-ink-muted hover:bg-surface-container-low hover:text-ink"
      }`}
    >
      <Icon
        aria-hidden
        size={18}
        strokeWidth={selected ? 2.25 : 1.75}
        className={`shrink-0 ${selected ? "text-secondary" : "text-ink-muted group-hover:text-ink"}`}
      />
      <span className="tablet:hidden desktop:inline">{t(item.labelKey)}</span>
      <span
        role="tooltip"
        className="pointer-events-none absolute left-full top-1/2 z-50 ml-2 hidden -translate-y-1/2 whitespace-nowrap rounded-control bg-topbar px-3 py-2 text-xs text-white shadow-md tablet:group-hover:block tablet:group-focus-visible:block desktop:hidden"
      >
        {t(item.labelKey)}
      </span>
    </Link>
  );
}

export function TopNav() {
  useLocale();
  const { session, signOut, role } = useRole();
  const { pathname } = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);
  const primary = rolePrimaryNav[role];
  const more = roleMoreNav[role];
  const moreActive = more.some((item) => isNavItemActive(pathname, item.to));
  const [moreOpen, setMoreOpen] = useState(moreActive);

  const closeMobile = () => setMobileOpen(false);

  return (
    <>
      <button
        type="button"
        className="fixed left-3 top-3 z-40 inline-flex size-11 items-center justify-center rounded-control border border-border bg-surface text-ink shadow-sm tablet:hidden"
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
          className="fixed inset-0 z-40 bg-ink/40 tablet:hidden"
          aria-label={t("sidebar.closeMenu")}
          onClick={closeMobile}
        />
      )}
      <aside
        className={`${mobileOpen ? "translate-x-0" : "-translate-x-full"} fixed inset-y-0 left-0 z-50 flex w-60 flex-col border-r border-border bg-surface text-ink shadow-sm transition-transform duration-200 tablet:translate-x-0 tablet:w-[72px] desktop:w-60`}
      >
        <div className="flex h-14 shrink-0 items-center justify-between border-b border-border px-4 tablet:justify-center tablet:px-0 desktop:justify-start desktop:px-4">
          <Link
            to="/"
            onClick={closeMobile}
            className="group flex items-center gap-2.5 tablet:hidden desktop:flex"
            title="EdVidura"
          >
            <div className="flex size-8 shrink-0 items-center justify-center rounded-control bg-secondary text-white font-heading font-bold text-sm">
              EV
            </div>
            <span className="font-heading text-base font-bold tracking-tight text-ink">
              EdVidura
            </span>
          </Link>
          <Link
            to="/"
            onClick={closeMobile}
            className="hidden tablet:flex desktop:hidden items-center justify-center"
            title="EdVidura"
          >
            <div className="flex size-9 items-center justify-center rounded-control bg-secondary text-white font-heading font-bold text-sm">
              EV
            </div>
          </Link>
          <button
            type="button"
            className="inline-flex size-11 items-center justify-center rounded-control text-ink tablet:hidden"
            aria-label={t("sidebar.closeMenu")}
            onClick={closeMobile}
          >
            <X aria-hidden size={20} />
          </button>
        </div>

        <nav
          id="role-navigation"
          aria-label={t("nav.primary")}
          className="min-h-0 flex-1 overflow-y-auto px-2 py-3 tablet:px-1.5 desktop:px-2"
        >
          <p className="mb-1.5 px-3 text-[11px] font-semibold uppercase tracking-wide text-ink-muted tablet:hidden desktop:block">
            {t("nav.primarySection")}
          </p>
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
            <div className="mt-4 border-t border-border pt-3">
              <button
                type="button"
                className="mb-1.5 flex w-full min-h-11 items-center justify-between gap-2 rounded-control px-3 py-2 text-left text-[11px] font-semibold uppercase tracking-wide text-ink-muted hover:bg-surface-container-low tablet:justify-center tablet:px-0 desktop:justify-between desktop:px-3"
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

        <div className="shrink-0 border-t border-border bg-surface p-2.5 tablet:px-1.5 desktop:p-3">
          <div className="mb-2 px-1 tablet:hidden desktop:block">
            <LanguageSelector className="w-full justify-between" />
          </div>
          <div className="mb-2.5 px-2 text-sm font-semibold text-ink tablet:hidden desktop:block">
            <div className="truncate">{session?.name}</div>
            <div className="text-xs font-medium text-ink-muted">{t(`roles.${role}`)}</div>
          </div>
          <a
            className="group relative flex min-h-11 items-center rounded-control px-2 text-[13px] font-medium text-ink-muted hover:bg-surface-container-low hover:text-ink tablet:justify-center tablet:px-0 desktop:justify-start desktop:px-2"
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
            <ArrowLeft aria-hidden size={17} className="hidden tablet:block desktop:hidden" />
            <span className="tablet:hidden desktop:inline">
              {session?.lmsReturnUrl?.includes("localhost:8085")
                ? t("nav.backToMoodle")
                : "Review Portal / Personas"}
            </span>
          </a>
          <button
            type="button"
            className="group relative flex min-h-11 w-full items-center rounded-control px-2 text-left text-[13px] font-medium text-ink-muted hover:bg-surface-container-low hover:text-ink tablet:justify-center tablet:px-0 desktop:justify-start desktop:px-2"
            title={t("nav.signOut")}
            onClick={() => signOut()}
          >
            <LogOut aria-hidden size={17} className="hidden tablet:block desktop:hidden" />
            <span className="tablet:hidden desktop:inline">{t("nav.signOut")}</span>
          </button>
        </div>
      </aside>
    </>
  );
}
