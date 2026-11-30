import { useMemo, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardList,
  HardHat,
  SkipForward,
  Sparkles,
  Users,
} from "lucide-react";
import { t } from "@/i18n";
import { PageHeading } from "@/components/shared/PageHeading";
import { PillTabs } from "@/components/shared/PillTabs";
import { EmptyState } from "@/components/shared/EmptyState";
import { Button } from "@/components/ui/button";
import {
  PRACTICE_TASKS,
  FINDING_SKILL_MAP,
  MEDIA_PRESETS,
  applyDecision,
  createEvidence,
  runPretendCohort,
  taskById,
  type Decision,
  type EvidenceItem,
  type PretendStudentRow,
} from "@/data/practiceJourney";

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

type Tab = "student" | "instructor" | "journey" | "help" | "pretend" | "pilot";

function PracticeJourneyPage() {
  const [tab, setTab] = useState<Tab>("student");
  const [version, setVersion] = useState<1 | 2 | 3>(1);
  const [subject, setSubject] = useState("student-demo");
  const [taskId, setTaskId] = useState(PRACTICE_TASKS[0].id);
  const [mediaRef, setMediaRef] = useState("weld_uneven_bead_01.jpg");
  const [prereqDone, setPrereqDone] = useState(false);
  const [items, setItems] = useState<EvidenceItem[]>([]);
  const [statusMsg, setStatusMsg] = useState(t("PJ.setupHint"));
  const [skipVrDefault, setSkipVrDefault] = useState(false);
  const [pretendRows, setPretendRows] = useState<PretendStudentRow[]>([]);
  const [pretendSeed, setPretendSeed] = useState(7);

  const queue = useMemo(
    () => items.filter((i) => i.status === "queued" && !i.pretend),
    [items],
  );
  const journey = useMemo(
    () => items.filter((i) => i.subject === subject && !i.pretend),
    [items, subject],
  );
  const latestPlan = useMemo(() => {
    const decided = [...journey].reverse().find((i) => i.plan?.length);
    return decided || null;
  }, [journey]);

  const tabs = useMemo(() => {
    const base: { id: Tab; label: string }[] = [
      { id: "student", label: t("PJ.tabs.student") },
      { id: "instructor", label: t("PJ.tabs.instructor") },
      { id: "journey", label: t("PJ.tabs.journey") },
    ];
    if (version >= 2) {
      base.push({ id: "help", label: t("PJ.tabs.help") });
      base.push({ id: "pretend", label: t("PJ.tabs.pretend") });
    }
    if (version >= 3) {
      base.push({ id: "pilot", label: t("PJ.tabs.pilot") });
    }
    return base;
  }, [version]);

  function submitEvidence() {
    if (!prereqDone) {
      setStatusMsg(t("PJ.needPrereq"));
      return;
    }
    const task = taskById(taskId);
    if (!task) return;
    const created = createEvidence(task, subject, mediaRef);
    if (created.status === "rejected_media") {
      setItems((prev) => [created, ...prev]);
      setStatusMsg(t("PJ.rejectedMedia"));
      return;
    }
    // comparison vs previous same task
    const prev = items.find(
      (i) => i.subject === subject && i.taskId === taskId && i.evaluation && i.id !== created.id,
    );
    if (prev?.evaluation && created.evaluation) {
      const prevBad = prev.evaluation.findings.filter((f) => f.severity !== "ok").length;
      const curBad = created.evaluation.findings.filter((f) => f.severity !== "ok").length;
      created.comparisonTrend = curBad < prevBad ? "better" : curBad > prevBad ? "worse" : "same";
    }
    setItems((prev) => [created, ...prev]);
    setStatusMsg(t("PJ.queuedOk"));
    setTab("instructor");
  }

  function decide(item: EvidenceItem, decision: Decision, message: string) {
    const next = applyDecision(item, decision, message, "teacher-demo", skipVrDefault);
    if ("error" in next) {
      setStatusMsg(next.error);
      return;
    }
    setItems((prev) => prev.map((i) => (i.id === item.id ? next : i)));
    setStatusMsg(t("PJ.decided", { decision }));
    if (next.plan?.length && version >= 2) setTab("help");
  }

  function markPlanStep(evidenceId: string, stepN: number, skipped = false) {
    setItems((prev) =>
      prev.map((i) => {
        if (i.id !== evidenceId || !i.plan) return i;
        return {
          ...i,
          plan: i.plan.map((s) =>
            s.n === stepN ? { ...s, done: !skipped, skipped } : s,
          ),
        };
      }),
    );
  }

  const versionLead =
    version === 1 ? t("PJ.version.v1") : version === 2 ? t("PJ.version.v2") : t("PJ.version.v3");

  return (
    <div className="mx-auto w-full max-w-content space-y-6 px-4 pb-28 pt-8 tablet:pb-8">
      <PageHeading
        text={t("PJ.title")}
        subtitle={t("PJ.lead")}
        action={
          <div className="flex flex-wrap gap-2" role="group" aria-label={t("PJ.version.label")}>
            {([1, 2, 3] as const).map((v) => (
              <button
                key={v}
                type="button"
                onClick={() => {
                  setVersion(v);
                  if (v < 2 && (tab === "help" || tab === "pretend")) setTab("student");
                  if (v < 3 && tab === "pilot") setTab("student");
                }}
                className={`min-h-11 rounded-full border-2 px-4 text-sm font-bold transition-colors ${
                  version === v
                    ? "border-secondary bg-secondary text-white"
                    : "border-border bg-surface text-ink hover:border-secondary"
                }`}
              >
                v{v}
              </button>
            ))}
          </div>
        }
      />

      <p className="rounded-surface border border-border bg-highlight/60 px-4 py-3 text-sm text-ink">
        {versionLead}
      </p>

      <PillTabs
        label={t("PJ.tabs.label")}
        active={tab}
        items={tabs.map((item) => ({
          id: item.id,
          label: item.label,
          onSelect: () => setTab(item.id),
        }))}
      />

      {tab === "student" && (
        <section className="grid gap-4 desktop:grid-cols-2">
          <div className="rounded-surface border border-border bg-surface p-4 shadow-sm space-y-4">
            <h2 className="font-heading text-lg font-bold text-ink">{t("PJ.student.setup")}</h2>
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="edviduraPrimary"
                size="edvidura"
                onClick={() => setStatusMsg(t("PJ.seeded", { count: PRACTICE_TASKS.length }))}
              >
                {t("PJ.student.seed")}
              </Button>
              <Button
                type="button"
                variant="edviduraSecondary"
                size="edvidura"
                onClick={() => {
                  setPrereqDone(true);
                  setStatusMsg(t("PJ.prereqOk"));
                }}
              >
                {t("PJ.student.prereq")}
              </Button>
            </div>
            <p className="text-sm text-ink-muted">{statusMsg}</p>
            <ul className="space-y-2 text-sm text-ink">
              <li className="flex items-center gap-2">
                <HardHat className="size-4 text-secondary" /> {t("PJ.student.ruleAi")}
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="size-4 text-success" /> {t("PJ.student.ruleCert")}
              </li>
            </ul>
          </div>

          <form
            className="rounded-surface border border-border bg-surface p-4 shadow-sm space-y-4"
            onSubmit={(e) => {
              e.preventDefault();
              submitEvidence();
            }}
          >
            <h2 className="font-heading text-lg font-bold text-ink">{t("PJ.student.submitTitle")}</h2>
            <label className="grid gap-1.5 text-sm font-semibold text-ink">
              {t("PJ.student.subject")}
              <input
                className="min-h-11 rounded-control border border-border-control bg-surface px-3"
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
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
                {PRACTICE_TASKS.map((task) => (
                  <option key={task.id} value={task.id}>
                    {task.scenario}: {task.title}
                  </option>
                ))}
              </select>
            </label>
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
                {MEDIA_PRESETS.map((m) => (
                  <option key={m} value={m} />
                ))}
              </datalist>
            </label>
            <p className="text-xs text-ink-muted">{t("PJ.student.mediaTip")}</p>
            <Button type="submit" variant="edviduraPrimary" size="edvidura" className="w-full">
              {t("PJ.student.submit")}
            </Button>
          </form>
        </section>
      )}

      {tab === "instructor" && (
        <section className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-ink-muted">{t("PJ.instructor.lead")}</p>
            {version >= 2 && (
              <label className="inline-flex items-center gap-2 text-sm font-medium text-ink">
                <input
                  type="checkbox"
                  checked={skipVrDefault}
                  onChange={(e) => setSkipVrDefault(e.target.checked)}
                />
                {t("PJ.instructor.skipVr")}
              </label>
            )}
          </div>
          {!queue.length ? (
            <EmptyState title={t("PJ.instructor.empty")} help={t("PJ.instructor.emptyHint")} />
          ) : (
            <div className="space-y-4">
              {queue.map((item) => {
                const task = taskById(item.taskId);
                const draft =
                  item.evaluation?.suggestedComment ||
                  "Good effort — next, focus on the flagged skill.";
                return (
                  <article
                    key={item.id}
                    className="rounded-surface border border-border bg-surface p-4 shadow-sm space-y-3"
                  >
                    <header className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <h3 className="font-heading text-lg font-bold text-ink">
                          {task?.title || item.taskId}
                        </h3>
                        <p className="text-sm text-ink-muted">
                          {item.subject} · {item.mediaRef}
                          {item.comparisonTrend
                            ? ` · vs previous: ${item.comparisonTrend}`
                            : ""}
                        </p>
                      </div>
                      {item.evaluation?.surfaceCheckOnly && (
                        <span className="rounded-full bg-highlight px-3 py-1 text-xs font-bold text-warning">
                          {t("PJ.instructor.surfaceOnly")}
                        </span>
                      )}
                    </header>
                    <ul className="space-y-2">
                      {(item.evaluation?.findings || []).map((f, idx) => (
                        <li
                          key={`${item.id}-${idx}`}
                          className="rounded-control border-l-4 border-accent bg-surface-container-low px-3 py-2 text-sm"
                        >
                          <strong>{f.skill}</strong> · {f.severity}
                          <div className="text-ink-muted">{f.whatSeen}</div>
                        </li>
                      ))}
                    </ul>
                    <DecideForm
                      defaultMessage={draft}
                      onDecide={(decision, message) => decide(item, decision, message)}
                    />
                  </article>
                );
              })}
            </div>
          )}
          {statusMsg && <p className="text-sm text-ink-muted">{statusMsg}</p>}
        </section>
      )}

      {tab === "journey" && (
        <section className="space-y-4">
          <div className="flex flex-wrap gap-2">
            <input
              className="min-h-11 min-w-[12rem] flex-1 rounded-control border border-border-control bg-surface px-3"
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
            />
          </div>
          {!journey.length ? (
            <EmptyState title={t("PJ.journey.empty")} help={t("PJ.journey.emptyHint")} />
          ) : (
            <ul className="space-y-3">
              {journey.map((item) => {
                const task = taskById(item.taskId);
                return (
                  <li
                    key={item.id}
                    className="rounded-surface border border-border bg-surface p-4 shadow-sm"
                  >
                    <div className="font-semibold text-ink">{task?.title}</div>
                    <div className="text-sm text-ink-muted">
                      {item.status}
                      {item.decision ? ` · ${item.decision.decision}` : ""}
                      {item.evaluation?.surfaceCheckOnly ? ` · ${t("PJ.instructor.surfaceOnly")}` : ""}
                    </div>
                    {item.decision?.message && (
                      <p className="mt-2 text-sm text-ink">{item.decision.message}</p>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
          <p className="rounded-surface border border-border bg-secondary/10 px-4 py-3 text-sm text-ink">
            {t("PJ.journey.disclaimer")}
          </p>
        </section>
      )}

      {tab === "help" && version >= 2 && (
        <section className="space-y-4">
          <p className="text-sm text-ink-muted">{t("PJ.help.lead")}</p>
          {!latestPlan?.plan?.length ? (
            <EmptyState title={t("PJ.help.empty")} help={t("PJ.help.emptyHint")} />
          ) : (
            <div className="rounded-surface border border-border bg-surface p-4 shadow-sm space-y-3">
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
                      <div className="text-xs uppercase tracking-wide text-ink-muted">
                        {step.kind}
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

      {tab === "pretend" && version >= 2 && (
        <section className="space-y-4">
          <div className="flex flex-wrap items-end gap-3">
            <label className="grid gap-1 text-sm font-semibold">
              {t("PJ.pretend.seed")}
              <input
                type="number"
                className="min-h-11 w-24 rounded-control border border-border-control px-3"
                value={pretendSeed}
                onChange={(e) => setPretendSeed(Number(e.target.value) || 7)}
              />
            </label>
            <Button
              type="button"
              variant="edviduraPrimary"
              size="edvidura"
              onClick={() => setPretendRows(runPretendCohort(pretendSeed, "welding"))}
            >
              <Users className="size-4" />
              {t("PJ.pretend.run")}
            </Button>
          </div>
          {!pretendRows.length ? (
            <EmptyState title={t("PJ.pretend.empty")} help={t("PJ.pretend.emptyHint")} />
          ) : (
            <ul className="grid gap-3 tablet:grid-cols-2">
              {pretendRows.map((row) => (
                <li
                  key={row.type}
                  className="rounded-surface border border-border bg-surface p-4 shadow-sm"
                >
                  <div className="font-bold text-ink">{row.type}</div>
                  <div className="text-sm text-ink-muted">
                    {t("PJ.pretend.stall")}: {row.stallStage || t("PJ.pretend.none")}
                  </div>
                  <div className="text-sm text-ink-muted">
                    {t("PJ.pretend.decisions")}: {row.decisions} · {t("PJ.pretend.loops")}:{" "}
                    {row.loops}
                  </div>
                </li>
              ))}
            </ul>
          )}
          <p className="text-xs text-ink-muted">{t("PJ.pretend.note")}</p>
        </section>
      )}

      {tab === "pilot" && version >= 3 && (
        <section className="space-y-4">
          <div className="grid gap-3 tablet:grid-cols-2">
            <div className="rounded-surface border border-border bg-surface p-4 shadow-sm space-y-2">
              <h3 className="flex items-center gap-2 font-heading font-bold text-ink">
                <AlertTriangle className="size-4 text-warning" />
                {t("PJ.pilot.alerts")}
              </h3>
              <p className="text-sm text-ink-muted">{t("PJ.pilot.alertsHint")}</p>
              <ul className="text-sm text-ink space-y-1">
                <li>· {t("PJ.pilot.alertIdle")}</li>
                <li>· {t("PJ.pilot.alertRepeat")}</li>
              </ul>
            </div>
            <div className="rounded-surface border border-border bg-surface p-4 shadow-sm space-y-2">
              <h3 className="flex items-center gap-2 font-heading font-bold text-ink">
                <Sparkles className="size-4 text-secondary" />
                {t("PJ.pilot.agreement")}
              </h3>
              <p className="text-sm text-ink-muted">{t("PJ.pilot.agreementHint")}</p>
              <p className="text-sm font-semibold text-ink">
                {t("PJ.pilot.agreementSample")}
              </p>
            </div>
          </div>
          <div className="rounded-surface border border-border bg-surface p-4 shadow-sm">
            <h3 className="mb-3 flex items-center gap-2 font-heading font-bold text-ink">
              <ClipboardList className="size-4 text-accent" />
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
    </div>
  );
}

function DecideForm({
  defaultMessage,
  onDecide,
}: {
  defaultMessage: string;
  onDecide: (decision: Decision, message: string) => void;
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
            onClick={() => onDecide(id, message)}
          >
            {label}
          </Button>
        ))}
      </div>
    </div>
  );
}
