import { useEffect, useMemo, useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import {
  AlertTriangle,
  CheckCircle2,
  Circle,
  ClipboardList,
  HardHat,
  ImageIcon,
  MessageSquare,
  SkipForward,
  Sparkles,
  Users,
} from "lucide-react";
import { t } from "@/i18n";
import { PageHeading } from "@/components/shared/PageHeading";
import { EmptyState } from "@/components/shared/EmptyState";
import { Button } from "@/components/ui/button";
import { useRole } from "@/components/shell/RoleContext";
import { api } from "@/lib/api";
import { seedFallbackEnabled } from "@/lib/seedFallback";
import { mapApiEvidence, mapApiLearner } from "@/lib/practiceJourneyApi";
import { DESIGN_PRESETS } from "@/lib/designSystem";
import {
  FINDING_SKILL_MAP,
  MEDIA_PRESETS,
  PRACTICE_TASKS,
  PROGRAMME,
  agreementSnapshot,
  buildProgressionMap,
  buildReadinessReport,
  canUnlockNextLevel,
  defaultLearner,
  detectStallAlerts,
  queueSorted,
  runPretendCohort,
  taskById,
  type AutoMessageLog,
  type AutoRule,
  type Decision,
  type EvidenceItem,
  type FindingAction,
  type LearnerState,
  type PretendStudentRow,
  type Scenario,
  type StudentRequest,
  waitHours,
} from "@/data/practiceJourney";

type Tab = "practice" | "review" | "improve" | "progress" | "insights" | "simulate";

const WELDING_TASKS = PRACTICE_TASKS.filter((task) => task.scenario === "welding");
const WELDING_MEDIA = MEDIA_PRESETS.filter((m) => m.startsWith("weld_"));
const LEARNER_TABS: Tab[] = ["practice", "improve", "progress"];
const INSTRUCTOR_TABS: Tab[] = ["review", "insights", "simulate"];

export const Route = createFileRoute("/_shell/practice-journey")({
  head: () => ({
    meta: [
      { title: t("PJ.title") + t("app.titleSuffix") },
      { name: "description", content: t("PJ.lead") },
      { property: "og:title", content: t("PJ.title") + t("app.titleSuffix") },
      { property: "og:description", content: t("PJ.lead") },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: PracticeJourneyPage,
});

function PracticeJourneyPage() {
  const { role, session } = useRole();
  const sessionSubject = session?.username ?? "";
  const isInstructor = role === "instructor" || role === "trainingOfficer";
  const allowedTabs = isInstructor ? INSTRUCTOR_TABS : LEARNER_TABS;
  const [tab, setTab] = useState<Tab>(isInstructor ? "review" : "practice");
  const [subject, setSubject] = useState(sessionSubject);
  const [taskId, setTaskId] = useState(WELDING_TASKS[0]?.id || "weld_fillet_flat");
  const [mediaRef, setMediaRef] = useState("weld_uneven_bead_01.jpg");
  const [learner, setLearner] = useState<LearnerState>(() => defaultLearner(sessionSubject));
  const [items, setItems] = useState<EvidenceItem[]>([]);
  const [requests, setRequests] = useState<StudentRequest[]>([]);
  const [statusMsg, setStatusMsg] = useState(t("PJ.setupHint"));
  const [skipVrDefault, setSkipVrDefault] = useState(false);
  const [levelUnlocked, setLevelUnlocked] = useState<number[]>([]);
  const [autoRule, setAutoRule] = useState<AutoRule>({
    id: "rule-encourage",
    enabled: false,
    kind: "low_risk_encourage",
    label: t("PJ.autoRule.label"),
  });
  const [autoLogs, setAutoLogs] = useState<AutoMessageLog[]>([]);
  const [pretendRows, setPretendRows] = useState<PretendStudentRow[]>([]);
  const [pretendSeed, setPretendSeed] = useState(7);
  const [pretendScenario, setPretendScenario] = useState<Scenario>("welding");
  const [requestDraft, setRequestDraft] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const refreshEvidence = async (sub: string) => {
    const [evidenceRes, learnerRes] = await Promise.all([
      api
        .get<{ items?: any[] }>(
          `/api/v1/app/practice-journey/evidence?subject=${encodeURIComponent(sub)}&include_pretend=${isInstructor}`,
        )
        .catch(() => null),
      api
        .get<{ learner?: any }>(
          `/api/v1/app/practice-journey/learner?subject=${encodeURIComponent(sub)}`,
        )
        .catch(() => null),
    ]);
    const mapped = Array.isArray(evidenceRes?.items) ? evidenceRes!.items.map(mapApiEvidence) : [];
    setItems(mapped);
    if (learnerRes?.learner) setLearner(mapApiLearner(learnerRes.learner, sub));
  };

  useEffect(() => {
    let active = true;
    setLoading(true);
    refreshEvidence(subject)
      .then(() => {
        if (active) setStatusMsg(t("PJ.setupHint") + " · Live App API");
      })
      .catch(() => {
        if (active) setStatusMsg("Could not load practice journey from App API.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [subject, isInstructor]);

  useEffect(() => {
    if (!allowedTabs.includes(tab)) setTab(allowedTabs[0]!);
  }, [allowedTabs, tab]);

  const selectedTask = taskById(taskId);
  const liveQueue = useMemo(() => queueSorted(items, false), [items]);
  const pretendQueue = useMemo(() => queueSorted(items, true), [items]);
  const journey = useMemo(
    () => items.filter((i) => i.subject === subject && !i.pretend),
    [items, subject],
  );
  const latestPlan = useMemo(() => {
    const decided = [...journey].reverse().find((i) => i.plan?.length);
    return decided || null;
  }, [journey]);
  const readiness = useMemo(() => buildReadinessReport(subject, items), [subject, items]);
  const alerts = useMemo(() => detectStallAlerts(items), [items]);
  const agreement = useMemo(() => agreementSnapshot(items), [items]);
  const progression = useMemo(() => buildProgressionMap(subject, items), [subject, items]);
  const level1Gate = useMemo(() => canUnlockNextLevel(subject, items, 1), [subject, items]);

  const prereqReady =
    learner.theoryDone &&
    learner.safetyDone &&
    learner.drillsDone &&
    Boolean(learner.safetyConfirmedBy);

  const flowSteps = useMemo(() => {
    const all = [
      {
        id: "practice" as const,
        label: t("PJ.tabs.practice"),
        done: prereqReady && journey.length > 0,
        count: null as number | null,
      },
      {
        id: "review" as const,
        label: t("PJ.tabs.review"),
        done: items.some((i) => i.status === "decided" && !i.pretend),
        count: liveQueue.length || null,
      },
      {
        id: "improve" as const,
        label: t("PJ.tabs.improve"),
        done: Boolean(latestPlan?.plan?.some((s) => s.done || s.skipped)),
        count: latestPlan?.plan?.length || null,
      },
      {
        id: "progress" as const,
        label: t("PJ.tabs.progress"),
        done: journey.some((i) => i.status === "decided"),
        count: journey.length || null,
      },
      {
        id: "insights" as const,
        label: t("PJ.tabs.insights"),
        done: false,
        count: alerts.length || null,
      },
      {
        id: "simulate" as const,
        label: t("PJ.tabs.simulate"),
        done: pretendRows.length > 0,
        count: pretendQueue.length || null,
      },
    ];
    return all.filter((s) => allowedTabs.includes(s.id));
  }, [
    allowedTabs,
    prereqReady,
    journey,
    items,
    liveQueue.length,
    latestPlan,
    alerts.length,
    pretendRows.length,
    pretendQueue.length,
  ]);

  function syncSubject(next: string) {
    setSubject(next);
    setLearner((prev) => ({ ...prev, subject: next }));
  }

  async function markPrereqs() {
    setBusy(true);
    try {
      const res = await api.post<{ learner?: any }>("/api/v1/app/practice-journey/prerequisites", {
        subject,
        theory: true,
        safety: true,
        drills: true,
        safety_confirmed_by: sessionSubject,
        consent_recording: true,
      });
      if (res?.learner) setLearner(mapApiLearner(res.learner, subject));
      setStatusMsg(t("PJ.prereqOk"));
    } catch (err: any) {
      setStatusMsg(err?.message || "Failed to save prerequisites.");
    } finally {
      setBusy(false);
    }
  }

  async function submitEvidence(pretend = false) {
    if (pretend && !isInstructor) {
      setStatusMsg("Simulate is instructor-only.");
      return;
    }
    const task = taskById(taskId);
    if (!task) return;
    setBusy(true);
    try {
      const res = await api.post<{
        ok?: boolean;
        reason?: string;
        evidence?: any;
        queued?: boolean;
      }>("/api/v1/app/practice-journey/submit", {
        task_id: taskId,
        subject,
        media_ref: mediaRef,
        media_kind: task.mediaKind,
        pretend,
      });
      if (res?.evidence) {
        const mapped = mapApiEvidence(res.evidence);
        setItems((prev) => [mapped, ...prev.filter((i) => i.id !== mapped.id)]);
      } else {
        await refreshEvidence(subject);
      }
      if (!res?.ok) {
        setStatusMsg(res?.reason || t("PJ.rejectedMedia"));
        return;
      }
      setStatusMsg(pretend ? t("PJ.simulate.queued") : t("PJ.queuedOk"));
      setTab(pretend ? "simulate" : isInstructor ? "review" : "progress");
      setLearner((prev) => ({ ...prev, streakDays: prev.streakDays + 1 }));
    } catch (err: any) {
      setStatusMsg(err?.message || "Submit failed.");
    } finally {
      setBusy(false);
    }
  }

  function updateFinding(
    itemId: string,
    findingIndex: number,
    action: FindingAction,
    editedNote?: string,
  ) {
    setItems((prev) =>
      prev.map((item) => {
        if (item.id !== itemId || !item.evaluation) return item;
        const findings = item.evaluation.findings.map((f, idx) => {
          if (idx !== findingIndex) return f;
          const next = { ...f, action };
          const note = editedNote ?? f.editedNote;
          if (note != null && note !== "") return { ...next, editedNote: note };
          return next;
        });
        return { ...item, evaluation: { ...item.evaluation, findings } };
      }),
    );
  }

  async function decide(item: EvidenceItem, decision: Decision, message: string) {
    if (!isInstructor) {
      setStatusMsg("Only instructors can decide.");
      return;
    }
    setBusy(true);
    try {
      const overrides =
        item.evaluation?.findings.map((f) => ({
          skill: f.skill,
          action: f.action || "accept",
          edited_note: f.editedNote,
        })) || [];
      const res = await api.post<{ evidence?: any }>("/api/v1/app/practice-journey/decide", {
        evidence_id: item.id,
        decision,
        message,
        skip_vr: skipVrDefault,
        finding_overrides: overrides,
      });
      if (res?.evidence) {
        const mapped = mapApiEvidence(res.evidence);
        setItems((prev) => prev.map((i) => (i.id === item.id ? mapped : i)));
        setStatusMsg(t("PJ.decided", { decision }));
        if (!item.pretend) {
          if (mapped.plan?.length) {
            setTab("improve");
            // Stall reinforce → also open DCT micro feed for learners
            api
              .post("/api/v1/app/dct/plans", {
                title: mapped.plan[0]?.label || "Practice reinforce",
                topic: `Welding · ${mapped.plan[0]?.skill || "bead"}`,
                category: "welding",
                target_skill: mapped.plan[0]?.skill || "welding",
                takeaway: mapped.plan[0]?.reason || "Reinforce before next live attempt",
                question: "Ready for bench retry?",
                options: ["Yes", "Need another micro", "Ask instructor", "Skip VR"],
                answer: "A",
              })
              .catch(() => {});
          } else setTab("insights");
        }
      } else {
        await refreshEvidence(subject);
      }
    } catch (err: any) {
      setStatusMsg(err?.message || "Decide failed.");
    } finally {
      setBusy(false);
    }
  }

  function markPlanStep(evidenceId: string, stepN: number, skipped = false) {
    setItems((prev) =>
      prev.map((i) => {
        if (i.id !== evidenceId || !i.plan) return i;
        return {
          ...i,
          plan: i.plan.map((s) => (s.n === stepN ? { ...s, done: !skipped, skipped } : s)),
        };
      }),
    );
  }

  function sendStudentRequest(kind: StudentRequest["kind"]) {
    if (!requestDraft.trim()) {
      setStatusMsg(t("PJ.requests.needMessage"));
      return;
    }
    // Requests are only held on this page (no request API yet).
    if (!seedFallbackEnabled()) {
      setStatusMsg(t("shared.notSaved"));
      return;
    }
    const latest = journey[0];
    const req: StudentRequest = {
      id: `req-${Date.now()}`,
      subject,
      kind,
      message: requestDraft.trim(),
      createdAt: new Date().toISOString(),
    };
    if (latest?.id) req.evidenceId = latest.id;
    setRequests((prev) => [req, ...prev]);
    setRequestDraft("");
    setStatusMsg(t("PJ.requests.sent"));
    if (isInstructor) setTab("review");
  }

  const guide = PROGRAMME.photoGuide;

  return (
    <div className={DESIGN_PRESETS.pageContainer}>
      <PageHeading
        text={t("PJ.title")}
        subtitle={`${t("PJ.lead")} Workshop track — separate from classroom lessons and quizzes.`}
      />
      <div
        className={`${DESIGN_PRESETS.card} border-secondary/25 bg-secondary/[0.03] text-sm text-ink-muted`}
      >
        <span className="inline-flex items-center gap-2 font-semibold text-ink">
          <HardHat size={16} className="text-secondary" aria-hidden />
          Workshop practice track
        </span>
        <p className="mt-1">
          Evidence, instructor review, and welding scenarios live here. Course lessons stay under
          Lessons.
        </p>
      </div>
      {loading && (
        <p className="rounded-surface border border-border bg-surface px-4 py-3 text-sm text-ink-muted">
          Loading practice journey…
        </p>
      )}

      <nav
        aria-label={t("PJ.flow.label")}
        className="overflow-x-auto rounded-surface border border-border bg-surface shadow-sm"
      >
        <ol className="flex min-w-max divide-x divide-border">
          {flowSteps.map((step, index) => {
            const active = tab === step.id;
            return (
              <li key={step.id} className="flex-1">
                <button
                  type="button"
                  onClick={() => setTab(step.id)}
                  className={`flex w-full min-h-14 items-center gap-2.5 px-4 py-3 text-left transition-colors ${
                    active ? "bg-secondary/10" : "hover:bg-surface-container-low/60"
                  }`}
                >
                  <span
                    className={`flex size-7 shrink-0 items-center justify-center rounded-full text-xs font-bold ${
                      step.done
                        ? "bg-success text-white"
                        : active
                          ? "bg-secondary text-white"
                          : "bg-surface-container-low text-ink-muted"
                    }`}
                  >
                    {step.done ? <CheckCircle2 className="size-3.5" /> : index + 1}
                  </span>
                  <span
                    className={`whitespace-nowrap text-sm font-bold ${active ? "text-teal-700" : "text-ink"}`}
                  >
                    {step.label}
                    {step.count != null && step.count > 0 ? ` (${step.count})` : ""}
                  </span>
                </button>
              </li>
            );
          })}
        </ol>
      </nav>

      {tab === "practice" && (
        <section className="grid gap-4 desktop:grid-cols-2">
          <div className="rounded-surface border border-border bg-surface p-5 shadow-sm space-y-4">
            <div>
              <h2 className="font-heading text-lg font-bold text-ink">{t("PJ.student.setup")}</h2>
              <p className="mt-1 text-sm text-ink-muted">{t("PJ.student.setupLead")}</p>
            </div>
            <ul className="space-y-2">
              {(
                [
                  [learner.theoryDone, t("PJ.checklist.theory")],
                  [
                    learner.safetyDone && Boolean(learner.safetyConfirmedBy),
                    t("PJ.checklist.safety"),
                  ],
                  [learner.drillsDone, t("PJ.checklist.drills")],
                  [learner.consentRecording, t("PJ.checklist.consent")],
                ] as const
              ).map(([ok, label]) => (
                <li key={label} className="flex items-center gap-2 text-sm text-ink">
                  {ok ? (
                    <CheckCircle2 className="size-4 text-success" />
                  ) : (
                    <Circle className="size-4 text-ink-muted" />
                  )}
                  {label}
                </li>
              ))}
            </ul>
            {!prereqReady ? (
              <Button
                type="button"
                variant="edviduraPrimary"
                size="edvidura"
                onClick={markPrereqs}
                disabled={busy}
              >
                {t("PJ.student.prereq")}
              </Button>
            ) : (
              <p className="text-sm font-semibold text-success">{t("PJ.prereqOk")}</p>
            )}
            <div className="grid gap-3 border-t border-border pt-4">
              <label className="grid gap-1.5 text-sm font-semibold text-ink">
                {t("PJ.student.goal")}
                <input
                  className="min-h-11 rounded-control border border-border-control bg-surface px-3"
                  value={learner.goal}
                  onChange={(e) => setLearner((p) => ({ ...p, goal: e.target.value }))}
                />
              </label>
              <label className="grid gap-1.5 text-sm font-semibold text-ink">
                {t("PJ.student.pace")}
                <select
                  className="min-h-11 rounded-control border border-border-control bg-surface px-3"
                  value={learner.pace}
                  onChange={(e) =>
                    setLearner((p) => ({ ...p, pace: e.target.value as LearnerState["pace"] }))
                  }
                >
                  <option value="slow">{t("PJ.student.paceSlow")}</option>
                  <option value="normal">{t("PJ.student.paceNormal")}</option>
                  <option value="fast">{t("PJ.student.paceFast")}</option>
                </select>
              </label>
              <p className="text-sm text-ink-muted">
                {t("PJ.student.streak")}: <strong className="text-ink">{learner.streakDays}</strong>
              </p>
            </div>
            <ul className="space-y-2 border-t border-border pt-4 text-sm text-ink">
              <li className="flex items-center gap-2">
                <HardHat className="size-4 text-secondary" /> {t("PJ.student.ruleAi")}
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="size-4 text-success" /> {t("PJ.student.ruleCert")}
              </li>
            </ul>
          </div>

          <form
            className="rounded-surface border border-border bg-surface p-5 shadow-sm space-y-4"
            onSubmit={(e) => {
              e.preventDefault();
              submitEvidence(false);
            }}
          >
            <div>
              <h2 className="font-heading text-lg font-bold text-ink">
                {t("PJ.student.submitTitle")}
              </h2>
              <p className="mt-1 text-sm text-ink-muted">{t("PJ.student.submitLead")}</p>
            </div>
            <label className="grid gap-1.5 text-sm font-semibold text-ink">
              {t("PJ.student.subject")}
              <input
                className="min-h-11 rounded-control border border-border-control bg-surface px-3"
                value={subject}
                onChange={(e) => syncSubject(e.target.value)}
                required
              />
            </label>
            <label className="grid gap-1.5 text-sm font-semibold text-ink">
              {t("PJ.student.task")}
              <select
                className="min-h-11 rounded-control border border-border-control bg-surface px-3"
                value={taskId}
                onChange={(e) => setTaskId(e.target.value)}
              >
                {WELDING_TASKS.map((task) => (
                  <option key={task.id} value={task.id}>
                    {task.title}
                  </option>
                ))}
              </select>
            </label>
            {selectedTask && (
              <div className="rounded-control border border-border bg-surface-container-low/50 px-3 py-2 text-xs text-ink-muted space-y-1">
                <div>{t("PJ.student.photoMeta")}</div>
                <div>
                  {String(selectedTask.meta["process"])} · {String(selectedTask.meta["weld_type"])}{" "}
                  · {String(selectedTask.meta["position"])} ·{" "}
                  {String(selectedTask.meta["material"])} ·{" "}
                  {String(selectedTask.meta["thickness_mm"])}mm
                </div>
              </div>
            )}
            <div className="rounded-control border border-border px-3 py-2">
              <h3 className="text-sm font-bold text-ink">{t("PJ.student.guide")}</h3>
              <ul className="mt-1 space-y-1 text-xs text-ink-muted">
                {guide.map((line) => (
                  <li key={line}>· {line}</li>
                ))}
              </ul>
            </div>
            <label className="grid gap-1.5 text-sm font-semibold text-ink">
              {t("PJ.student.media")}
              <input
                className="min-h-11 rounded-control border border-border-control bg-surface px-3"
                list="pj-media"
                value={mediaRef}
                onChange={(e) => setMediaRef(e.target.value)}
                required
              />
              <datalist id="pj-media">
                {WELDING_MEDIA.map((m) => (
                  <option key={m} value={m} />
                ))}
              </datalist>
            </label>
            <MediaPreview mediaRef={mediaRef} />
            <p className="text-xs text-ink-muted">{t("PJ.student.mediaTip")}</p>
            <Button
              type="submit"
              variant="edviduraPrimary"
              size="edvidura"
              className="w-full"
              disabled={!prereqReady || busy}
            >
              {busy ? "Submitting…" : t("PJ.student.submit")}
            </Button>
            {statusMsg && <p className="text-sm text-ink-muted">{statusMsg}</p>}
          </form>
        </section>
      )}

      {tab === "review" && (
        <section className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-heading text-lg font-bold text-ink">
                {t("PJ.instructor.title")}
              </h2>
              <p className="text-sm text-ink-muted">{t("PJ.instructor.lead")}</p>
            </div>
            <label className="inline-flex items-center gap-2 text-sm font-medium text-ink">
              <input
                type="checkbox"
                checked={skipVrDefault}
                onChange={(e) => setSkipVrDefault(e.target.checked)}
              />
              {t("PJ.instructor.skipVr")}
            </label>
          </div>

          {requests.length > 0 && (
            <div className="rounded-surface border border-accent/40 bg-accent/5 p-4 space-y-2">
              <h3 className="flex items-center gap-2 font-heading font-bold text-ink">
                <MessageSquare className="size-4 text-accent-text" />
                {t("PJ.requests.title")}
              </h3>
              <ul className="space-y-2 text-sm">
                {requests.map((r) => (
                  <li
                    key={r.id}
                    className="rounded-control border border-border bg-surface px-3 py-2"
                  >
                    <strong>{r.subject}</strong> · {r.kind}
                    <div className="text-ink-muted">{r.message}</div>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {!liveQueue.length ? (
            <EmptyState title={t("PJ.instructor.empty")} help={t("PJ.instructor.emptyHint")} />
          ) : (
            <div className="space-y-4">
              {liveQueue.map((item) => (
                <ReviewCard
                  key={item.id}
                  item={item}
                  history={items.filter(
                    (i) => i.subject === item.subject && i.id !== item.id && !i.pretend,
                  )}
                  onFinding={updateFinding}
                  onNotes={(notes) =>
                    setItems((prev) =>
                      prev.map((i) => (i.id === item.id ? { ...i, inPersonNotes: notes } : i)),
                    )
                  }
                  onDecide={(decision, message) => decide(item, decision, message)}
                  busy={busy}
                />
              ))}
            </div>
          )}
          {statusMsg && <p className="text-sm text-ink-muted">{statusMsg}</p>}
        </section>
      )}

      {tab === "improve" && (
        <section className="space-y-4">
          <div>
            <h2 className="font-heading text-lg font-bold text-ink">{t("PJ.help.title")}</h2>
            <p className="text-sm text-ink-muted">{t("PJ.help.lead")}</p>
          </div>
          {!latestPlan?.plan?.length ? (
            <EmptyState title={t("PJ.help.empty")} help={t("PJ.help.emptyHint")} />
          ) : (
            <div className="rounded-surface border border-border bg-surface p-5 shadow-sm space-y-3">
              <h3 className="font-heading text-lg font-bold text-ink">
                {taskById(latestPlan.taskId)?.title}
              </h3>
              <ol className="space-y-3">
                {latestPlan.plan.map((step) => (
                  <li
                    key={step.n}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-control border border-border px-3 py-3"
                  >
                    <div>
                      <div className="font-semibold text-ink">
                        {step.n}. {step.label}
                      </div>
                      <div className="text-xs text-ink-muted">
                        {step.kind} · {step.reason}
                        {step.done ? ` · ${t("PJ.help.done")}` : ""}
                        {step.skipped ? ` · ${t("PJ.help.skipped")}` : ""}
                      </div>
                    </div>
                    <div className="flex gap-2">
                      {step.kind === "vr_exercise" && !step.done && !step.skipped && (
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() => markPlanStep(latestPlan.id, step.n, true)}
                        >
                          <SkipForward className="size-3.5" />
                          {t("PJ.help.skipVr")}
                        </Button>
                      )}
                      {!step.done && !step.skipped && (
                        <Button
                          type="button"
                          size="sm"
                          variant="edviduraSecondary"
                          onClick={() => markPlanStep(latestPlan.id, step.n, false)}
                        >
                          {t("PJ.help.markDone")}
                        </Button>
                      )}
                    </div>
                  </li>
                ))}
              </ol>
            </div>
          )}
        </section>
      )}

      {tab === "progress" && (
        <section className="space-y-4">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 className="font-heading text-lg font-bold text-ink">{t("PJ.journey.title")}</h2>
              <p className="text-sm text-ink-muted">{t("PJ.journey.lead")}</p>
            </div>
            <label className="grid gap-1 text-sm font-semibold text-ink">
              {t("PJ.student.subject")}
              <input
                className="min-h-11 min-w-[12rem] rounded-control border border-border-control bg-surface px-3"
                value={subject}
                onChange={(e) => syncSubject(e.target.value)}
              />
            </label>
          </div>

          <div className="rounded-surface border border-border bg-surface p-5 shadow-sm space-y-3">
            <h3 className="font-heading font-bold text-ink">{t("PJ.journey.map")}</h3>
            <div className="grid gap-2 tablet:grid-cols-2">
              {progression.map((cell) => (
                <div
                  key={`${cell.scenario}-${cell.key}`}
                  className="rounded-control border border-border px-3 py-2 text-sm"
                >
                  <div className="font-semibold text-ink">{cell.label}</div>
                  <div className="text-xs uppercase tracking-wide text-ink-muted">
                    {cell.scenario} · L{cell.level} · {cell.status}
                  </div>
                </div>
              ))}
            </div>
            <div className="flex flex-wrap items-center gap-2 pt-2">
              <p className="text-sm text-ink-muted">{level1Gate.reason}</p>
              <Button
                type="button"
                size="sm"
                variant="edviduraPrimary"
                disabled={!level1Gate.ok || levelUnlocked.includes(1)}
                onClick={() => {
                  if (!seedFallbackEnabled()) {
                    setStatusMsg(t("shared.notSaved"));
                    return;
                  }
                  setLevelUnlocked((prev) => [...prev, 1]);
                  setStatusMsg(t("PJ.journey.levelUnlocked", { level: 1 }));
                }}
              >
                {levelUnlocked.includes(1)
                  ? t("PJ.journey.levelDone")
                  : t("PJ.journey.confirmLevel")}
              </Button>
            </div>
          </div>

          {!journey.length ? (
            <EmptyState title={t("PJ.journey.empty")} help={t("PJ.journey.emptyHint")} />
          ) : (
            <ul className="space-y-3">
              {journey.map((item, index) => {
                const task = taskById(item.taskId);
                return (
                  <li
                    key={item.id}
                    className="relative rounded-surface border border-border bg-surface p-4 shadow-sm pl-12"
                  >
                    <span className="absolute left-4 top-4 flex size-6 items-center justify-center rounded-full bg-secondary/15 text-xs font-bold text-secondary">
                      {journey.length - index}
                    </span>
                    <div className="font-semibold text-ink">{task?.title}</div>
                    <div className="text-sm text-ink-muted">
                      {item.status}
                      {item.decision ? ` · ${item.decision.decision}` : ""}
                      {item.comparisonTrend ? ` · vs previous: ${item.comparisonTrend}` : ""}
                      {item.evaluation?.surfaceCheckOnly
                        ? ` · ${t("PJ.instructor.surfaceOnly")}`
                        : ""}
                    </div>
                    {item.decision?.message && (
                      <p className="mt-2 text-sm text-ink">{item.decision.message}</p>
                    )}
                    {item.inPersonNotes && (
                      <p className="mt-1 text-xs text-ink-muted">
                        {t("PJ.instructor.inPerson")}: {item.inPersonNotes}
                      </p>
                    )}
                  </li>
                );
              })}
            </ul>
          )}

          <div className="rounded-surface border border-border bg-surface p-5 shadow-sm space-y-3">
            <h3 className="font-heading font-bold text-ink">{t("PJ.requests.studentTitle")}</h3>
            <textarea
              className="min-h-20 w-full rounded-control border border-border-control bg-surface px-3 py-2 text-sm"
              value={requestDraft}
              onChange={(e) => setRequestDraft(e.target.value)}
              placeholder={t("PJ.requests.placeholder")}
            />
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => sendStudentRequest("reply")}
              >
                {t("PJ.requests.reply")}
              </Button>
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => sendStudentRequest("question")}
              >
                {t("PJ.requests.question")}
              </Button>
              <Button
                type="button"
                size="sm"
                variant="edviduraSecondary"
                onClick={() => sendStudentRequest("human_review")}
              >
                {t("PJ.requests.humanReview")}
              </Button>
            </div>
          </div>

          <div className="rounded-surface border border-border bg-surface p-5 shadow-sm space-y-2">
            <h3 className="font-heading font-bold text-ink">{t("PJ.readiness.title")}</h3>
            <p className="text-sm text-ink-muted">{readiness.disclaimer}</p>
            <p className="text-sm text-ink">
              {t("PJ.readiness.stats", {
                evidence: readiness.evidenceCount,
                advances: readiness.advances,
                reinforces: readiness.reinforces,
              })}
            </p>
            <p className="text-sm font-semibold text-ink">
              {t("PJ.readiness.notCert")}{" "}
              <span className="text-error">{String(readiness.isCertificate)}</span>
            </p>
          </div>
          <p className="rounded-surface border border-border bg-secondary/10 px-4 py-3 text-sm text-ink">
            {t("PJ.journey.disclaimer")}
          </p>
        </section>
      )}

      {tab === "insights" && (
        <section className="space-y-4">
          <div>
            <h2 className="font-heading text-lg font-bold text-ink">{t("PJ.pilot.title")}</h2>
            <p className="text-sm text-ink-muted">{t("PJ.pilot.lead")}</p>
          </div>
          <div className="grid gap-3 tablet:grid-cols-2">
            <div className="rounded-surface border border-border bg-surface p-5 shadow-sm space-y-2">
              <h3 className="flex items-center gap-2 font-heading font-bold text-ink">
                <AlertTriangle className="size-4 text-warning" />
                {t("PJ.pilot.alerts")}
              </h3>
              {!alerts.length ? (
                <p className="text-sm text-ink-muted">{t("PJ.pilot.alertsHint")}</p>
              ) : (
                <ul className="space-y-2 text-sm text-ink">
                  {alerts.map((a, i) => (
                    <li
                      key={`${a.kind}-${a.subject}-${i}`}
                      className="rounded-control border border-border px-3 py-2 space-y-2"
                    >
                      <div>
                        <strong>{a.subject}</strong> — {a.message}
                        <div className="text-ink-muted">{a.suggestedAction}</div>
                      </div>
                      <Button asChild size="sm" variant="edviduraSecondary">
                        <Link to="/learn/micro">Open DCT micro feed</Link>
                      </Button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
            <div className="rounded-surface border border-border bg-surface p-5 shadow-sm space-y-2">
              <h3 className="flex items-center gap-2 font-heading font-bold text-ink">
                <Sparkles className="size-4 text-secondary" />
                {t("PJ.pilot.agreement")}
              </h3>
              <p className="text-sm text-ink-muted">{t("PJ.pilot.agreementHint")}</p>
              <ul className="space-y-1 text-sm text-ink">
                <li>
                  {t("PJ.pilot.agreementDecided")}: {agreement.decided}
                </li>
                <li>
                  {t("PJ.pilot.agreementClean")}: {agreement.advancesOnCleanAi}
                </li>
                <li>
                  {t("PJ.pilot.agreementFlagged")}: {agreement.reinforcesOnFlaggedAi}
                </li>
                <li>
                  {t("PJ.pilot.agreementSafety")}: {agreement.safetyBlocks}
                </li>
                <li>
                  {t("PJ.pilot.agreementOverrides")}: {agreement.findingOverrides}
                </li>
              </ul>
            </div>
          </div>

          <div className="rounded-surface border border-border bg-surface p-5 shadow-sm space-y-3">
            <h3 className="font-heading font-bold text-ink">{t("PJ.autoRule.title")}</h3>
            <label className="inline-flex items-center gap-2 text-sm text-ink">
              <input
                type="checkbox"
                checked={autoRule.enabled}
                onChange={(e) => setAutoRule((r) => ({ ...r, enabled: e.target.checked }))}
              />
              {autoRule.label}
            </label>
            <p className="text-xs text-ink-muted">{t("PJ.autoRule.hint")}</p>
            {!autoLogs.length ? (
              <p className="text-sm text-ink-muted">{t("PJ.autoRule.empty")}</p>
            ) : (
              <ul className="space-y-2 text-sm">
                {autoLogs.map((log) => (
                  <li key={log.id} className="rounded-control border border-border px-3 py-2">
                    {log.subject} · {log.message}
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="rounded-surface border border-border bg-surface p-5 shadow-sm">
            <h3 className="mb-3 flex items-center gap-2 font-heading font-bold text-ink">
              <ClipboardList className="size-4 text-accent-text" />
              {t("PJ.pilot.map")}
            </h3>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[28rem] text-left text-sm">
                <thead>
                  <tr className="border-b border-border text-ink-muted">
                    <th className="py-2 pr-3 font-semibold">{t("PJ.pilot.colFinding")}</th>
                    <th className="py-2 pr-3 font-semibold">{t("PJ.pilot.colSkill")}</th>
                    <th className="py-2 pr-3 font-semibold">{t("PJ.pilot.colVideo")}</th>
                    <th className="py-2 font-semibold">{t("PJ.pilot.colVr")}</th>
                  </tr>
                </thead>
                <tbody>
                  {FINDING_SKILL_MAP.map((row) => (
                    <tr key={row.finding} className="border-b border-border/70">
                      <td className="py-2 pr-3 text-ink">{row.finding}</td>
                      <td className="py-2 pr-3 text-ink">{row.skill}</td>
                      <td className="py-2 pr-3 text-ink-muted">{row.video}</td>
                      <td className="py-2 text-ink-muted">{row.vr || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </section>
      )}

      {tab === "simulate" && (
        <section className="space-y-4">
          {!isInstructor ? (
            <EmptyState title="Instructor only" help="Simulate pretend cohorts is staff-only." />
          ) : (
            <>
              <div>
                <h2 className="font-heading text-lg font-bold text-ink">
                  {t("PJ.simulate.title")}
                </h2>
                <p className="text-sm text-ink-muted">{t("PJ.simulate.lead")}</p>
              </div>
              <div className="flex flex-wrap items-end gap-3 rounded-surface border border-border bg-surface p-4 shadow-sm">
                <label className="grid gap-1 text-sm font-semibold">
                  {t("PJ.simulate.seed")}
                  <input
                    type="number"
                    className="min-h-11 w-24 rounded-control border border-border-control px-3"
                    value={pretendSeed}
                    onChange={(e) => setPretendSeed(Number(e.target.value) || 7)}
                  />
                </label>
                <label className="grid gap-1 text-sm font-semibold">
                  {t("PJ.simulate.scenario")}
                  <select
                    className="min-h-11 rounded-control border border-border-control px-3"
                    value={pretendScenario}
                    onChange={(e) => setPretendScenario(e.target.value as Scenario)}
                  >
                    <option value="welding">{t("PJ.simulate.welding")}</option>
                    <option value="automotive">{t("PJ.simulate.automotive")}</option>
                  </select>
                </label>
                <Button
                  type="button"
                  variant="edviduraPrimary"
                  size="edvidura"
                  disabled={busy}
                  onClick={() => setPretendRows(runPretendCohort(pretendSeed, pretendScenario))}
                >
                  <Users className="size-4" />
                  {t("PJ.simulate.run")}
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="edvidura"
                  disabled={busy || pretendScenario !== "welding"}
                  title={
                    pretendScenario !== "welding"
                      ? "Live pretend submit is welding-first on App API"
                      : undefined
                  }
                  onClick={() => {
                    const task = WELDING_TASKS[0];
                    if (!task) return;
                    setTaskId(task.id);
                    setMediaRef("weld_uneven_bead_01.jpg");
                    submitEvidence(true);
                  }}
                >
                  {t("PJ.simulate.submitPretend")}
                </Button>
              </div>
              {!pretendRows.length ? (
                <EmptyState title={t("PJ.simulate.empty")} help={t("PJ.simulate.emptyHint")} />
              ) : (
                <ul className="grid gap-3 tablet:grid-cols-2">
                  {pretendRows.map((row) => (
                    <li
                      key={row.type}
                      className="rounded-surface border border-border bg-surface p-4 shadow-sm"
                    >
                      <div className="font-bold text-ink">{row.type}</div>
                      <div className="text-sm text-ink-muted">
                        {t("PJ.simulate.stall")}: {row.stallStage || t("PJ.simulate.none")}
                      </div>
                      <div className="text-sm text-ink-muted">
                        {t("PJ.simulate.decisions")}: {row.decisions} · {t("PJ.simulate.loops")}:{" "}
                        {row.loops}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
              {pretendQueue.length > 0 && (
                <div className="space-y-3">
                  <h3 className="font-heading font-bold text-ink">
                    {t("PJ.simulate.expertQueue")}
                  </h3>
                  {pretendQueue.map((item) => (
                    <ReviewCard
                      key={item.id}
                      item={item}
                      history={[]}
                      pretend
                      busy={busy}
                      onFinding={updateFinding}
                      onNotes={(notes) =>
                        setItems((prev) =>
                          prev.map((i) => (i.id === item.id ? { ...i, inPersonNotes: notes } : i)),
                        )
                      }
                      onDecide={(decision, message) => decide(item, decision, message)}
                    />
                  ))}
                </div>
              )}
              <p className="text-xs text-ink-muted">{t("PJ.simulate.note")}</p>
            </>
          )}
        </section>
      )}
    </div>
  );
}

function MediaPreview({ mediaRef }: { mediaRef: string }) {
  const label = mediaRef.trim() || "No media selected";
  const unusable = /blur|dark|unusable/i.test(mediaRef);
  const safety = /unsafe|ppe_missing/i.test(mediaRef);
  return (
    <div className="flex items-start gap-3 rounded-control border border-border bg-surface-container-low/40 px-3 py-3">
      <span className="flex size-12 shrink-0 items-center justify-center rounded-control bg-surface text-secondary">
        <ImageIcon className="size-5" />
      </span>
      <div className="min-w-0 space-y-1">
        <p className="truncate text-sm font-semibold text-ink">{label}</p>
        <p className="text-xs text-ink-muted">
          {unusable
            ? "Likely rejected — retake a clearer photo"
            : safety
              ? "May flag workshop safety for instructor review"
              : "Photo preview stub — instructor still decides"}
        </p>
      </div>
    </div>
  );
}

function ReviewCard({
  item,
  history,
  pretend,
  busy,
  onFinding,
  onNotes,
  onDecide,
}: {
  item: EvidenceItem;
  history: EvidenceItem[];
  pretend?: boolean;
  busy?: boolean;
  onFinding: (
    itemId: string,
    findingIndex: number,
    action: FindingAction,
    editedNote?: string,
  ) => void;
  onNotes: (notes: string) => void;
  onDecide: (decision: Decision, message: string) => void;
}) {
  const task = taskById(item.taskId);
  const hours = waitHours(item);
  const stale = hours >= PROGRAMME.queueWarnAfterHours;
  const draft =
    item.evaluation?.suggestedComment || "Good effort — next, focus on the flagged skill.";

  return (
    <article
      className={`rounded-surface border bg-surface p-5 shadow-sm space-y-3 ${pretend ? "border-warning/50" : "border-border"}`}
    >
      <header className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="font-heading text-lg font-bold text-ink">{task?.title || item.taskId}</h3>
          <p className="text-sm text-ink-muted">
            {item.subject} · {item.mediaRef}
            {item.comparisonTrend ? ` · vs previous: ${item.comparisonTrend}` : ""}
            {` · waited ${Math.floor(hours)}h`}
            {pretend ? ` · ${t("PJ.simulate.pretendTag")}` : ""}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {stale && (
            <span className="rounded-full bg-warning/15 px-3 py-1 text-xs font-bold text-warning">
              {t("PJ.instructor.stale")}
            </span>
          )}
          {item.evaluation?.surfaceCheckOnly && (
            <span className="rounded-full bg-highlight px-3 py-1 text-xs font-bold text-warning">
              {t("PJ.instructor.surfaceOnly")}
            </span>
          )}
          {item.evaluation?.aiUnsure && (
            <span className="rounded-full bg-surface-container-low px-3 py-1 text-xs font-bold text-ink-muted">
              {t("PJ.instructor.aiUnsure")}
            </span>
          )}
        </div>
      </header>
      <MediaPreview mediaRef={item.mediaRef} />
      {history.length > 0 && (
        <p className="text-xs text-ink-muted">
          {t("PJ.instructor.history", { count: history.length })}
        </p>
      )}
      {item.attemptMeta && (
        <p className="text-xs text-ink-muted">
          {Object.entries(item.attemptMeta)
            .filter(([, v]) => typeof v === "string" || typeof v === "number")
            .map(([k, v]) => `${k}=${v}`)
            .join(" · ")}
        </p>
      )}
      <ul className="space-y-2">
        {(item.evaluation?.findings || []).map((f, idx) => (
          <li
            key={`${item.id}-${idx}`}
            className="rounded-control border-l-4 border-accent bg-surface-container-low px-3 py-2 text-sm space-y-2"
          >
            <div>
              <strong>{f.skill}</strong> · {f.severity}
              {f.safetyCritical ? ` · ${t("PJ.student.safetyStep")}` : ""}
              <div className="text-ink-muted">
                {f.whatSeen} ({f.where})
              </div>
              {f.editedNote && (
                <div className="text-xs text-secondary">
                  {t("PJ.instructor.edited")}: {f.editedNote}
                </div>
              )}
            </div>
            <div className="flex flex-wrap gap-2">
              {(["accept", "edit", "reject"] as FindingAction[]).map((action) => (
                <Button
                  key={action}
                  type="button"
                  size="sm"
                  variant={f.action === action ? "edviduraSecondary" : "outline"}
                  disabled={busy}
                  onClick={() => {
                    if (action === "edit") {
                      const note = window.prompt(
                        t("PJ.instructor.editPrompt"),
                        f.editedNote || f.whatSeen,
                      );
                      if (note == null) return;
                      onFinding(item.id, idx, action, note);
                    } else {
                      onFinding(item.id, idx, action);
                    }
                  }}
                >
                  {t(`PJ.instructor.${action}`)}
                </Button>
              ))}
            </div>
          </li>
        ))}
      </ul>
      <label className="grid gap-1.5 text-sm font-semibold text-ink">
        {t("PJ.instructor.inPerson")}
        <textarea
          className="min-h-16 rounded-control border border-border-control bg-surface px-3 py-2"
          value={item.inPersonNotes || ""}
          onChange={(e) => onNotes(e.target.value)}
          placeholder={t("PJ.instructor.inPersonHint")}
          disabled={busy}
        />
      </label>
      <DecideForm defaultMessage={draft} onDecide={onDecide} busy={Boolean(busy)} />
    </article>
  );
}

function DecideForm({
  defaultMessage,
  onDecide,
  busy = false,
}: {
  defaultMessage: string;
  onDecide: (decision: Decision, message: string) => void;
  busy?: boolean;
}) {
  const [message, setMessage] = useState(defaultMessage);
  return (
    <div className="space-y-3 border-t border-border pt-3">
      <label className="grid gap-1.5 text-sm font-semibold text-ink">
        {t("PJ.instructor.message")}
        <textarea
          className="min-h-24 rounded-control border border-border-control bg-surface px-3 py-2"
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          disabled={busy}
        />
      </label>
      <div className="flex flex-wrap gap-2">
        {(
          [
            ["reinforce", t("PJ.instructor.reinforce")],
            ["advance", t("PJ.instructor.advance")],
            ["repeat", t("PJ.instructor.repeat")],
            ["coach_in_person", t("PJ.instructor.coach")],
          ] as const
        ).map(([id, label]) => (
          <Button
            key={id}
            type="button"
            size="sm"
            variant={id === "reinforce" ? "edviduraPrimary" : "outline"}
            disabled={busy}
            onClick={() => onDecide(id, message)}
          >
            {label}
          </Button>
        ))}
      </div>
    </div>
  );
}
