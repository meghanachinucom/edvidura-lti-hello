import { useEffect, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { GraduationCap, BookOpen, ShieldCheck, ArrowRight } from "lucide-react";
import { BrandLogo, IconTile } from "@/components/brand";

export const Route = createFileRoute("/review")({
  head: () => ({
    meta: [
      { title: "EdVidura — Senior Review Gateway" },
      {
        name: "description",
        content:
          "Direct access gateway for senior management review of EdVidura LTI 1.3 learning tool.",
      },
    ],
  }),
  component: ReviewGateway,
});

function ReviewGateway() {
  const [demoEnabled, setDemoEnabled] = useState(false);

  useEffect(() => {
    let active = true;
    // Invalid persona returns 400 when demo launch is on and 404 when it is off.
    // This probe does not mint a session.
    fetch("/api/v1/auth/demo-launch?persona=__probe__", { credentials: "same-origin" })
      .then((res) => {
        if (active) setDemoEnabled(res.status === 400);
      })
      .catch(() => {
        if (active) setDemoEnabled(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="flex min-h-screen flex-col bg-page-bg">
      <header className="brand-sidebar px-6 py-4 text-white">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-4">
            <BrandLogo markSize={40} wordmarkSize={24} onDark />
            <p className="hidden border-l border-white/15 pl-4 text-xs font-semibold text-teal-300 sm:block">
              Senior Review Gateway · Riverside High
            </p>
          </div>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-teal-300/40 bg-teal-500/20 px-3 py-1 text-xs font-bold text-teal-100">
            <span className="size-1.5 animate-pulse rounded-full bg-orange-500" />
            <span>Production Deployment Ready</span>
          </span>
        </div>
      </header>

      <main className="flex-1 px-4 py-12 flex items-center justify-center">
        <div className="mx-auto max-w-5xl w-full space-y-10">
          <div className="text-center space-y-2.5">
            <h1 className="font-heading text-2xl sm:text-4xl font-extrabold tracking-[-0.03em] text-ink">
              EdVidura Management Review Portal
            </h1>
            <p className="text-sm sm:text-base font-medium text-ink-muted max-w-2xl mx-auto leading-relaxed">
              Welcome, senior leadership. Choose an authorized persona below to launch an authentic,
              database-backed LTI 1.3 session into Riverside High School Class 8 Algebra I (
              <code className="bg-slate-100 px-2 py-0.5 rounded-md text-xs font-mono font-medium text-slate-700">
                RHS-C08
              </code>
              ).
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 items-stretch">
            {/* 1. Learner */}
            <div className="flex flex-col justify-between rounded-surface border border-border bg-surface p-6 shadow-card hover:-translate-y-0.5 hover:shadow-raised transition-all">
              <div className="space-y-4">
                <IconTile tone="teal" size={48}>
                  <GraduationCap size={26} strokeWidth={1.75} aria-hidden />
                </IconTile>
                <div>
                  <span className="eyebrow">Persona 1 · Student Learner</span>
                  <h2 className="text-lg font-bold text-ink mt-0.5 font-heading">Alice Nguyen</h2>
                  <p className="text-xs text-ink-muted font-mono">Subject ID: 6 · Class 8</p>
                </div>
                <p className="text-sm text-ink-muted leading-relaxed font-normal">
                  Class 8 Algebra lessons, interactive practice quizzes, Living Interactive
                  Textbooks with multi-lingual audio narration, concept reels, 3D Spatial Labs, and
                  Ask Vidura Guided Mastery Tutor.
                </p>
              </div>
              {demoEnabled ? (
                <a
                  href="/api/v1/auth/demo-launch?persona=learner"
                  className="btn-primary mt-6 w-full"
                >
                  <span>Launch as Learner</span>
                  <ArrowRight size={14} aria-hidden />
                </a>
              ) : (
                <p className="mt-6 text-xs text-ink-muted">Demo launch is disabled on this deployment.</p>
              )}
            </div>

            {/* 2. Instructor */}
            <div className="flex flex-col justify-between rounded-surface border border-border bg-surface p-6 shadow-card hover:-translate-y-0.5 hover:shadow-raised transition-all">
              <div className="space-y-4">
                <IconTile tone="blue" size={48}>
                  <BookOpen size={26} strokeWidth={1.75} aria-hidden />
                </IconTile>
                <div>
                  <span className="eyebrow">Persona 2 · Faculty Instructor</span>
                  <h2 className="text-lg font-bold text-ink mt-0.5 font-heading">Priya Sharma</h2>
                  <p className="text-xs text-ink-muted font-mono">Teacher ID: TCH-08 · Algebra</p>
                </div>
                <p className="text-sm text-ink-muted leading-relaxed font-normal">
                  Class quiz results, Unified Rubric Grader, Content Studio (create & publish
                  lessons, attach video checkpoints), cohort analytics, 3D lab telemetry, and live
                  activity monitor.
                </p>
              </div>
              {demoEnabled ? (
                <a
                  href="/api/v1/auth/demo-launch?persona=instructor"
                  className="btn-primary mt-6 w-full"
                >
                  <span>Launch as Instructor</span>
                  <ArrowRight size={14} aria-hidden />
                </a>
              ) : (
                <p className="mt-6 text-xs text-ink-muted">Demo launch is disabled on this deployment.</p>
              )}
            </div>

            {/* 3. School Admin */}
            <div className="flex flex-col justify-between rounded-surface border border-border bg-surface p-6 shadow-card hover:-translate-y-0.5 hover:shadow-raised transition-all">
              <div className="space-y-4">
                <IconTile tone="orange" size={48}>
                  <ShieldCheck size={26} strokeWidth={1.75} aria-hidden />
                </IconTile>
                <div>
                  <span className="eyebrow">Persona 3 · Administrator</span>
                  <h2 className="text-lg font-bold text-ink mt-0.5 font-heading">Alex Morgan</h2>
                  <p className="text-xs text-ink-muted font-mono">
                    Admin Code: ADM-01 · Riverside High
                  </p>
                </div>
                <p className="text-sm text-ink-muted leading-relaxed font-normal">
                  Institutional command center, compliance alerts, student directory with roster
                  synchronization, multi-campus management, school profile settings, and operational
                  audit trails.
                </p>
              </div>
              <p className="mt-6 w-full rounded-surface border border-border bg-canvas px-3 py-3 text-center text-xs text-ink-muted leading-relaxed">
                School-admin demo is not available via public link. Operators use a
                secured POST with a server-side access code (never in the URL).
              </p>
            </div>
          </div>
        </div>
      </main>

      <footer className="border-t border-border bg-surface px-6 py-4 text-center text-xs text-ink-muted">
        EdVidura &copy; 2026 · Integrated Learning Tool for Moodle LMS · Single Unified Deployment
      </footer>
    </div>
  );
}
