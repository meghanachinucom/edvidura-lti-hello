import { useEffect } from "react";
import { Outlet, useLocation, useNavigate } from "@tanstack/react-router";
import { TopNav } from "@/components/shared/TopNav";
import { SessionExpired } from "@/components/shared/SessionExpired";
import { isSessionExpired, screenState } from "@/data/mockState";
import { AccessUnavailable } from "@/components/shared/AccessUnavailable";
import { t, useLocale, phrases } from "@/i18n";
import { accessPage, allowedFor, roleHome } from "@/data/nav";
import { AskViduraPanel } from "@/components/learner/AskViduraPanel";
import { LearnerTabs } from "@/components/learner/LearnerTabs";
import { TeacherTabs } from "@/components/teacher/TeacherTabs";
import { AdminTabs } from "@/components/admin/AdminTabs";
import { FocusStreakPill } from "@/components/enterprise/FocusStreakPill";
import { enterpriseChromeEnabled } from "@/lib/enterpriseChrome";
import { useRole } from "./RoleContext";

function DOMTranslationBridge() {
  const { locale } = useLocale();

  useEffect(() => {
    if (typeof window === "undefined") return;
    const mainEl = document.getElementById("main");
    if (!mainEl) return;

    const dict = phrases[locale] || {};
    const hasTranslations = Object.keys(dict).length > 0;

    const translateNode = (node: Node) => {
      if (node.nodeType === Node.TEXT_NODE && node.nodeValue) {
        const text = node.nodeValue.trim();
        if (!text) return;
        const parent = node.parentElement;
        if (!parent) return;

        const tag = parent.tagName.toLowerCase();
        if (tag === "script" || tag === "style" || tag === "textarea" || tag === "input") return;

        if (locale === "en") {
          const orig = parent.getAttribute("data-orig-text");
          if (orig) {
            node.nodeValue = orig;
            parent.removeAttribute("data-orig-text");
          }
        } else if (hasTranslations) {
          const translation = dict[text];
          if (translation) {
            if (!parent.hasAttribute("data-orig-text")) {
              parent.setAttribute("data-orig-text", text);
            }
            node.nodeValue = translation;
          }
        }
      } else if (node.nodeType === Node.ELEMENT_NODE) {
        node.childNodes.forEach(translateNode);
      }
    };

    translateNode(mainEl);

    const observer = new MutationObserver((mutations) => {
      mutations.forEach((mutation) => {
        mutation.addedNodes.forEach(translateNode);
      });
    });

    observer.observe(mainEl, { childList: true, subtree: true });

    return () => {
      observer.disconnect();
    };
  }, [locale]);

  return null;
}

export function AppShell() {
  const { session, role, isLoading } = useRole();
  const { pathname } = useLocation();
  const navigate = useNavigate();

  useEffect(() => {
    if (!isLoading && !session) {
      void navigate({ to: "/", replace: true });
    }
  }, [isLoading, session, navigate]);

  const isUnauthorized = !session || !role || !allowedFor(role, pathname);
  const isExpired = Boolean(session && isSessionExpired(pathname));
  const isUnavailable = pathname === accessPage || screenState(pathname) === "unavailable";
  const blocked = isUnauthorized || isUnavailable;
  const onCoachPage = pathname === "/learn/coach" || pathname.startsWith("/learn/coach/");

  useEffect(() => {
    if (!isLoading && session && isUnauthorized && pathname !== accessPage) {
      void navigate({ to: accessPage, replace: true });
    }
  }, [isLoading, session, isUnauthorized, pathname, navigate]);

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-page-bg">
        <div className="flex flex-col items-center gap-3">
          <div className="w-8 h-8 border-4 border-secondary border-t-transparent rounded-full animate-spin" />
          <span className="text-sm font-semibold text-ink-muted">Loading session...</span>
        </div>
      </div>
    );
  }

  if (!session) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-page-bg">
        <div className="flex flex-col items-center gap-3 text-center p-6">
          <span className="text-sm font-semibold text-ink-muted">
            Redirecting to Moodle LMS launch...
          </span>
          <a href="/" className="text-sm text-secondary hover:underline">
            Click here if not redirected
          </a>
        </div>
      </div>
    );
  }

  if (isExpired) {
    return (
      <main id="main">
        <SessionExpired />
      </main>
    );
  }

  if (!role || !(role in roleHome)) {
    return (
      <main id="main" className="min-h-screen flex items-center justify-center bg-page-bg">
        <AccessUnavailable back={{ to: "/", label: t("SH-03.back") }} />
      </main>
    );
  }

  return (
    <div className="min-h-screen bg-page-bg">
      <DOMTranslationBridge />
      <a href="#main" className="skip-link">
        {t("app.skip")}
      </a>
      <TopNav />
      <div className="min-h-screen pt-0 tablet:pl-[72px] desktop:pl-60">
        {/* FocusStreakPill shows a simulated streak; nothing is measured. */}
        {role === "learner" && !blocked && enterpriseChromeEnabled() && (
          <div className="sticky top-0 z-20 flex h-10 items-center justify-end border-b border-border/50 bg-page-bg/90 px-4 backdrop-blur-xs">
            <FocusStreakPill />
          </div>
        )}
        <main id="main" className="min-h-[calc(100vh-56px)] pb-20 tablet:pb-0">
          {blocked ? (
            <AccessUnavailable back={{ to: roleHome[role], label: t("SH-03.back") }} />
          ) : (
            <Outlet />
          )}
        </main>
        <footer className="hidden border-t border-border px-4 py-4 text-center text-sm text-ink-muted tablet:block">
          {t("app.footer")}
        </footer>
      </div>

      {!blocked && role === "learner" && <LearnerTabs />}
      {!blocked && role === "instructor" && <TeacherTabs />}
      {!blocked && role === "trainingOfficer" && <AdminTabs />}

      {/* Quick Ask FAB — hidden on full coach page (canonical experience is /learn/coach). */}
      {role === "learner" && !blocked && !onCoachPage && <AskViduraPanel />}
    </div>
  );
}
