/**
 * Practice Journey — welding & automotive scenario loop (prototype).
 * Covers scenario-doc Musts as client-side stubs: AI suggests, instructor decides.
 * Readiness only — not a certificate.
 */

export type Scenario = "welding" | "automotive";
export type Decision = "reinforce" | "advance" | "repeat" | "coach_in_person";
export type Severity = "ok" | "needs_work" | "blocker" | "info";
export type FindingAction = "accept" | "edit" | "reject";
export type CellStatus = "locked" | "available" | "in_practice" | "passed";

export interface ProcedureStep {
  n: number;
  label: string;
  tool: string;
  expected: string;
  safetyCritical: boolean;
  valueSpec?: { min: number; max: number; unit: string };
}

export interface PracticeTask {
  id: string;
  scenario: Scenario;
  title: string;
  mediaKind: "photo" | "video";
  meta: Record<string, string | number | boolean | ProcedureStep[] | string[]>;
}

export interface Finding {
  skill: string;
  severity: Severity;
  whatSeen: string;
  where: string;
  safetyCritical?: boolean;
  matchedVideo?: string;
  matchedVr?: string;
  action?: FindingAction;
  editedNote?: string;
}

export interface Evaluation {
  adapter: string;
  confidence: "high" | "medium" | "low" | "unsure";
  label: string;
  surfaceCheckOnly: boolean;
  aiUnsure: boolean;
  findings: Finding[];
  suggestedComment: string;
}

export interface EvidenceItem {
  id: string;
  taskId: string;
  subject: string;
  mediaRef: string;
  status: "queued" | "decided" | "rejected_media";
  pretend: boolean;
  createdAt: string;
  qualityNote?: string;
  attemptMeta?: Record<string, unknown>;
  evaluation?: Evaluation;
  inPersonNotes?: string;
  decision?: {
    decision: Decision;
    message: string;
    instructor: string;
    skipVr?: boolean;
    at: string;
  };
  plan?: HelpStep[];
  comparisonTrend?: "better" | "same" | "worse";
}

export interface HelpStep {
  n: number;
  kind: "micro_video" | "vr_exercise" | "bench_retry";
  skill: string;
  label: string;
  reason: string;
  done?: boolean;
  skipped?: boolean;
}

export interface LearnerState {
  subject: string;
  theoryDone: boolean;
  safetyDone: boolean;
  drillsDone: boolean;
  safetyConfirmedBy: string;
  consentRecording: boolean;
  goal: string;
  pace: "slow" | "normal" | "fast";
  streakDays: number;
}

export interface StudentRequest {
  id: string;
  subject: string;
  kind: "reply" | "question" | "human_review";
  message: string;
  evidenceId?: string;
  createdAt: string;
}

export interface AutoRule {
  id: string;
  enabled: boolean;
  kind: "low_risk_encourage";
  label: string;
}

export interface AutoMessageLog {
  id: string;
  subject: string;
  taskId: string;
  message: string;
  ruleId: string;
  createdAt: string;
}

export interface PretendStudentRow {
  type: string;
  stallStage: string | null;
  decisions: number;
  loops: number;
}

export interface ProgressionCell {
  key: string;
  label: string;
  scenario: Scenario;
  level: number;
  order: number;
  status: CellStatus;
}

export const PROGRAMME = {
  passesRequiredPerTask: 2,
  maxCorrectivePoints: 2,
  queueWarnAfterHours: 24,
  stallIdleDays: 7,
  stallSameFindingTimes: 3,
  photoGuide: [
    "Weld cooled and cleaned",
    "Set distance and angle",
    "Good light",
    "Scale reference in frame",
  ],
  videoGuide: [
    "Hands-free recording (mounted, worn, or second person)",
    "Clear start and end for the procedure",
    "Never hold a phone while working",
  ],
} as const;

const POSITIVE_CUES = ["good", "well", "nice", "solid", "clean", "strong", "great"];

export const PRACTICE_TASKS: PracticeTask[] = [
  {
    id: "weld_fillet_flat",
    scenario: "welding",
    title: "Fillet weld — flat",
    mediaKind: "photo",
    meta: {
      weld_type: "fillet",
      position: "flat",
      cell: "fillet_flat",
      level: 1,
      order: 1,
      material: "mild_steel",
      thickness_mm: 3,
      process: "GMAW",
    },
  },
  {
    id: "weld_fillet_horizontal",
    scenario: "welding",
    title: "Fillet weld — horizontal",
    mediaKind: "photo",
    meta: {
      weld_type: "fillet",
      position: "horizontal",
      cell: "fillet_horizontal",
      level: 1,
      order: 2,
      material: "mild_steel",
      thickness_mm: 3,
      process: "GMAW",
    },
  },
  {
    id: "weld_fillet_vertical",
    scenario: "welding",
    title: "Fillet weld — vertical",
    mediaKind: "photo",
    meta: {
      weld_type: "fillet",
      position: "vertical",
      cell: "fillet_vertical",
      level: 2,
      order: 3,
      material: "mild_steel",
      thickness_mm: 3,
      process: "GMAW",
    },
  },
  {
    id: "auto_hv_isolation",
    scenario: "automotive",
    title: "High-voltage service — isolation check",
    mediaKind: "video",
    meta: {
      procedure: "hv_isolation",
      level: 1,
      order: 1,
      qualification_tasks: ["HV-ISO-01"],
      steps: [
        {
          n: 1,
          label: "PPE on",
          tool: "PPE kit",
          expected: "PPE visible",
          safetyCritical: true,
        },
        {
          n: 2,
          label: "Secure vehicle",
          tool: "lift/chocks",
          expected: "vehicle secured",
          safetyCritical: true,
        },
        {
          n: 3,
          label: "Verify HV isolation",
          tool: "HV tester",
          expected: "zero energy confirmed",
          safetyCritical: true,
        },
        {
          n: 4,
          label: "Begin service steps",
          tool: "service tools",
          expected: "work starts after isolation",
          safetyCritical: false,
        },
      ],
    },
  },
  {
    id: "auto_brake_pad",
    scenario: "automotive",
    title: "Brake pad replacement",
    mediaKind: "video",
    meta: {
      procedure: "brake_pad_replace",
      level: 1,
      order: 2,
      qualification_tasks: ["BRK-01"],
      steps: [
        {
          n: 1,
          label: "Secure vehicle on lift",
          tool: "lift",
          expected: "secured",
          safetyCritical: true,
        },
        {
          n: 2,
          label: "Remove wheel",
          tool: "impact gun",
          expected: "wheel off",
          safetyCritical: false,
        },
        {
          n: 3,
          label: "Torque caliper bolts",
          tool: "torque wrench",
          expected: "in range",
          safetyCritical: false,
          valueSpec: { min: 25, max: 35, unit: "Nm" },
        },
      ],
    },
  },
];

export const FINDING_SKILL_MAP: {
  finding: string;
  skill: string;
  video: string;
  vr: string | null;
}[] = [
  {
    finding: "uneven bead width",
    skill: "travel_speed",
    video: "Travel speed — even bead",
    vr: "VR: hold travel speed",
  },
  {
    finding: "undercut",
    skill: "torch_angle_settings",
    video: "Torch angle and settings",
    vr: "VR: torch angle",
  },
  {
    finding: "porosity",
    skill: "gas_coverage_cleanliness",
    video: "Gas coverage and cleanliness",
    vr: "VR: gas coverage",
  },
  {
    finding: "HV isolation missed",
    skill: "hv_isolation_check",
    video: "Verify HV isolation",
    vr: "VR: HV isolation procedure",
  },
];

export const MEDIA_PRESETS = [
  "weld_uneven_bead_01.jpg",
  "weld_clean_ok.jpg",
  "weld_blur_dark.jpg",
  "weld_unsure_glare.jpg",
  "clip_miss_isolation.mp4",
  "clip_hv_ok.mp4",
  "clip_handheld.mp4",
] as const;

function uid(prefix: string) {
  return `${prefix}-${Math.random().toString(36).slice(2, 9)}`;
}

export function defaultLearner(subject: string): LearnerState {
  return {
    subject,
    theoryDone: false,
    safetyDone: false,
    drillsDone: false,
    safetyConfirmedBy: "",
    consentRecording: false,
    goal: "Pass level 1 readiness",
    pace: "normal",
    streakDays: 0,
  };
}

export function taskById(id: string): PracticeTask | undefined {
  return PRACTICE_TASKS.find((t) => t.id === id);
}

export function tasksForVersion(_version?: number): PracticeTask[] {
  return PRACTICE_TASKS;
}

export function validateFeedbackMessage(message: string): string | null {
  const msg = message.trim();
  if (msg.length < 12) return "Include one specific positive and a clear next step.";
  if (msg.length > 280) return "Message must be 280 characters or fewer.";
  const low = msg.toLowerCase();
  if (!POSITIVE_CUES.some((c) => low.includes(c))) {
    return "Name something positive the learner did well.";
  }
  if (!/(next|focus|try|watch|practi[sc]e|ready)/i.test(msg)) {
    return "Include one clear next step.";
  }
  if (low.includes("watch for:")) {
    const after = low.split("watch for:", 1)[1] || "";
    const points = after.split(/[;,]/).map((p) => p.trim()).filter(Boolean);
    if (points.length > PROGRAMME.maxCorrectivePoints) {
      return `No more than ${PROGRAMME.maxCorrectivePoints} corrective points.`;
    }
  }
  return null;
}

export function evaluateMedia(task: PracticeTask, mediaRef: string): Evaluation | { rejected: string } {
  const ref = mediaRef.toLowerCase();
  if (!mediaRef.trim()) return { rejected: "Missing media reference" };
  if (ref.includes("blur") || ref.includes("dark") || ref.includes("unusable")) {
    return {
      rejected:
        "Media looks unusable (blur/dark). Retake with the photo/video guide before it reaches the teacher.",
    };
  }
  if (ref.includes("handheld")) {
    return { rejected: "Video must be hands-free (mounted, worn, or second person) — A-01." };
  }
  if (task.scenario === "welding" && ref.endsWith(".mp4")) {
    return { rejected: "Welding evidence must be a photo." };
  }
  if (task.scenario === "automotive" && /\.(jpg|jpeg|png)$/.test(ref)) {
    return { rejected: "Automotive evidence must be a video." };
  }

  if (task.scenario === "welding") {
    if (ref.includes("unsure") || ref.includes("glare")) {
      return {
        adapter: "weldiq_stub",
        confidence: "unsure",
        label: "AI unsure — surface check only",
        surfaceCheckOnly: true,
        aiUnsure: true,
        findings: [
          {
            skill: "surface_appearance",
            severity: "info",
            whatSeen: "Glare / uncertain lighting — no confident judgement",
            where: "full_bead",
            action: "accept",
          },
        ],
        suggestedComment:
          "Good attempt at framing — next, retake with even light so we can review together.",
      };
    }
    if (ref.includes("uneven") || ref.includes("wide")) {
      return {
        adapter: "weldiq_stub",
        confidence: "medium",
        label: "suggestion — surface check only",
        surfaceCheckOnly: true,
        aiUnsure: false,
        findings: [
          {
            skill: "travel_speed",
            severity: "needs_work",
            whatSeen: "Uneven bead width along the weld face",
            where: "center_third",
            matchedVideo: "Travel speed — even bead",
            matchedVr: "VR: hold travel speed",
            action: "accept",
          },
        ],
        suggestedComment:
          "Good stance — next, keep bead width even with steady travel speed.",
      };
    }
    return {
      adapter: "weldiq_stub",
      confidence: "high",
      label: "suggestion — surface check only (not proof of soundness)",
      surfaceCheckOnly: true,
      aiUnsure: false,
      findings: [
        {
          skill: "surface_appearance",
          severity: "ok",
          whatSeen: "No obvious surface defects in this photo",
          where: "full_bead",
          action: "accept",
        },
      ],
      suggestedComment:
        "Clean surface appearance — next, confirm soundness with your own test before advancing.",
    };
  }

  if (ref.includes("miss") || ref.includes("skip")) {
    return {
      adapter: "walkthrough_stub",
      confidence: "medium",
      label: "suggestion",
      surfaceCheckOnly: false,
      aiUnsure: false,
      findings: [
        {
          skill: "hv_isolation_check",
          severity: "blocker",
          whatSeen: "Safety-critical isolation check not visible",
          where: "t=00:42",
          safetyCritical: true,
          matchedVideo: "Verify HV isolation",
          matchedVr: "VR: HV isolation procedure",
          action: "accept",
        },
      ],
      suggestedComment: "Good PPE — next, make the isolation check clearly visible.",
    };
  }
  return {
    adapter: "walkthrough_stub",
    confidence: "medium",
    label: "suggestion",
    surfaceCheckOnly: false,
    aiUnsure: false,
    findings: [
      {
        skill: "procedure_order",
        severity: "ok",
        whatSeen: "Visible steps appear in expected order",
        where: "full_clip",
        action: "accept",
      },
    ],
    suggestedComment: "Good procedure flow — next, you are ready for the next task when you are.",
  };
}

export function buildHelpPlan(
  evaluation: Evaluation,
  message: string,
  skipVr: boolean,
): HelpStep[] {
  const steps: HelpStep[] = [];
  const findings = evaluation.findings.filter(
    (f) => f.action !== "reject" && f.severity !== "ok",
  );
  for (const f of findings) {
    steps.push({
      n: steps.length + 1,
      kind: "micro_video",
      skill: f.skill,
      label: f.matchedVideo || `Watch: ${f.skill.replaceAll("_", " ")}`,
      reason: f.editedNote || f.whatSeen,
    });
    if (!skipVr && f.matchedVr) {
      steps.push({
        n: steps.length + 1,
        kind: "vr_exercise",
        skill: f.skill,
        label: f.matchedVr,
        reason: f.editedNote || f.whatSeen,
      });
    }
    steps.push({
      n: steps.length + 1,
      kind: "bench_retry",
      skill: f.skill,
      label: `Practise again focusing on ${f.skill.replaceAll("_", " ")}`,
      reason: message,
    });
  }
  if (!steps.length) {
    steps.push({
      n: 1,
      kind: "bench_retry",
      skill: "general",
      label: "Review instructor notes and retry the task",
      reason: message,
    });
  }
  return steps;
}

export function canAdvance(evaluation: Evaluation | undefined): { ok: boolean; reason?: string } {
  if (!evaluation) return { ok: true };
  if (evaluation.aiUnsure || evaluation.confidence === "unsure" || evaluation.confidence === "low") {
    return { ok: false, reason: "Cannot advance on an AI-unsure result — confirm in person first." };
  }
  for (const f of evaluation.findings) {
    if (f.action === "reject") continue;
    if (f.safetyCritical && f.severity !== "ok") {
      return {
        ok: false,
        reason: "Cannot advance: safety-critical step missed or not visible (A-04).",
      };
    }
  }
  return { ok: true };
}

export function createEvidence(
  task: PracticeTask,
  subject: string,
  mediaRef: string,
  opts?: { pretend?: boolean; learner?: LearnerState },
): EvidenceItem {
  const learner = opts?.learner;
  if (learner) {
    if (!learner.theoryDone || !learner.safetyDone || !learner.drillsDone || !learner.safetyConfirmedBy) {
      return {
        id: uid("ev"),
        taskId: task.id,
        subject,
        mediaRef,
        status: "rejected_media",
        pretend: Boolean(opts?.pretend),
        createdAt: new Date().toISOString(),
        qualityNote: "Complete theory, safety (with instructor confirm), and drills before live practice.",
      };
    }
    if (task.scenario === "automotive" && !learner.consentRecording) {
      return {
        id: uid("ev"),
        taskId: task.id,
        subject,
        mediaRef,
        status: "rejected_media",
        pretend: Boolean(opts?.pretend),
        createdAt: new Date().toISOString(),
        qualityNote: "Recording consent required before upload (A-07).",
      };
    }
  }

  const result = evaluateMedia(task, mediaRef);
  const attemptMeta = {
    weld_type: task.meta["weld_type"],
    position: task.meta["position"],
    material: task.meta["material"],
    thickness_mm: task.meta["thickness_mm"],
    process: task.meta["process"],
    procedure: task.meta["procedure"],
    steps: task.meta["steps"],
  };

  if ("rejected" in result) {
    return {
      id: uid("ev"),
      taskId: task.id,
      subject,
      mediaRef,
      status: "rejected_media",
      pretend: Boolean(opts?.pretend),
      createdAt: new Date().toISOString(),
      qualityNote: result.rejected,
      attemptMeta,
    };
  }
  return {
    id: uid("ev"),
    taskId: task.id,
    subject,
    mediaRef,
    status: "queued",
    pretend: Boolean(opts?.pretend),
    createdAt: new Date().toISOString(),
    evaluation: result,
    attemptMeta,
    inPersonNotes: "",
  };
}

export function applyDecision(
  item: EvidenceItem,
  decision: Decision,
  message: string,
  instructor: string,
  skipVr: boolean,
): EvidenceItem | { error: string } {
  if (item.status !== "queued" || !item.evaluation) {
    return { error: "Item is not awaiting a decision" };
  }
  const msgErr = validateFeedbackMessage(message);
  if (msgErr) return { error: msgErr };
  if (decision === "advance") {
    const gate = canAdvance(item.evaluation);
    if (!gate.ok) return { error: gate.reason || "Cannot advance" };
  }
  const plan =
    decision === "reinforce" || decision === "repeat" || decision === "coach_in_person"
      ? buildHelpPlan(item.evaluation, message, skipVr)
      : undefined;
  return {
    ...item,
    status: "decided",
    decision: {
      decision,
      message,
      instructor,
      skipVr,
      at: new Date().toISOString(),
    },
    ...(plan ? { plan } : {}),
  };
}

export function waitHours(item: EvidenceItem, now = Date.now()): number {
  return (now - new Date(item.createdAt).getTime()) / (1000 * 60 * 60);
}

export function queueSorted(items: EvidenceItem[], pretend = false): EvidenceItem[] {
  return items
    .filter((i) => i.status === "queued" && i.pretend === pretend)
    .sort((a, b) => a.createdAt.localeCompare(b.createdAt));
}

export function disagreementCount(items: EvidenceItem[]): number {
  let n = 0;
  for (const item of items) {
    if (item.status !== "decided" || item.pretend || !item.evaluation) continue;
    for (const f of item.evaluation.findings) {
      if (f.action === "edit" || f.action === "reject") n += 1;
    }
  }
  return n;
}

export function buildProgressionMap(subject: string, items: EvidenceItem[]): ProgressionCell[] {
  const mine = items.filter((i) => i.subject === subject && !i.pretend);
  const advancesByTask = new Map<string, number>();
  const practiceTasks = new Set<string>();
  for (const item of mine) {
    practiceTasks.add(item.taskId);
    if (item.decision?.decision === "advance") {
      advancesByTask.set(item.taskId, (advancesByTask.get(item.taskId) || 0) + 1);
    }
  }
  const passedTasks = new Set(
    [...advancesByTask.entries()]
      .filter(([, n]) => n >= PROGRAMME.passesRequiredPerTask)
      .map(([id]) => id),
  );

  const cells: ProgressionCell[] = [];
  const welding = PRACTICE_TASKS.filter((t) => t.scenario === "welding").sort(
    (a, b) => Number(a.meta["order"] || 0) - Number(b.meta["order"] || 0),
  );
  for (const task of welding) {
    const key = String(task.meta["cell"] || task.id);
    let status: CellStatus = "locked";
    if (passedTasks.has(task.id)) status = "passed";
    else if (practiceTasks.has(task.id)) status = "in_practice";
    else {
      const prev = welding.find((t) => Number(t.meta["order"]) === Number(task.meta["order"]) - 1);
      if (!prev || passedTasks.has(prev.id) || Number(task.meta["order"]) === 1) status = "available";
    }
    cells.push({
      key,
      label: task.title,
      scenario: "welding",
      level: Number(task.meta["level"] || 1),
      order: Number(task.meta["order"] || 0),
      status,
    });
  }

  const auto = PRACTICE_TASKS.filter((t) => t.scenario === "automotive").sort(
    (a, b) => Number(a.meta["order"] || 0) - Number(b.meta["order"] || 0),
  );
  for (const task of auto) {
    const key = String(task.meta["procedure"] || task.id);
    let status: CellStatus = "locked";
    if (passedTasks.has(task.id)) status = "passed";
    else if (practiceTasks.has(task.id)) status = "in_practice";
    else {
      const prev = auto.find((t) => Number(t.meta["order"]) === Number(task.meta["order"]) - 1);
      if (!prev || passedTasks.has(prev.id) || Number(task.meta["order"]) === 1) status = "available";
    }
    cells.push({
      key,
      label: task.title,
      scenario: "automotive",
      level: Number(task.meta["level"] || 1),
      order: Number(task.meta["order"] || 0),
      status,
    });
  }
  return cells;
}

export function canUnlockNextLevel(
  subject: string,
  items: EvidenceItem[],
  level: number,
): { ok: boolean; reason: string } {
  const levelTasks = PRACTICE_TASKS.filter((t) => Number(t.meta["level"]) === level);
  const map = buildProgressionMap(subject, items);
  const allPassed = levelTasks.every((t) => {
    const cell = map.find((c) => c.label === t.title);
    return cell?.status === "passed";
  });
  if (!allPassed) {
    return {
      ok: false,
      reason: `Need ${PROGRAMME.passesRequiredPerTask} instructor advances on each level ${level} task.`,
    };
  }
  return { ok: true, reason: `Level ${level} ready — instructor confirmation required (J-17).` };
}

export function runPretendCohort(seed: number, scenario: Scenario): PretendStudentRow[] {
  const types = ["steady", "anxious", "rushed", "stuck", "confident"] as const;
  return types.map((type, i) => {
    const n = (seed * 17 + i * 31) % 100;
    return {
      type,
      stallStage: n > 70 ? (["submit", "micro_learning", "return_practice"] as const)[n % 3] ?? null : null,
      decisions: 1 + (n % 4),
      loops: n % 3,
    };
  });
}

export interface StallAlert {
  kind: "idle" | "repeat_finding";
  subject: string;
  message: string;
  suggestedAction: string;
  skill?: string;
}

export function detectStallAlerts(
  items: EvidenceItem[],
  sameFindingTimes = PROGRAMME.stallSameFindingTimes,
  idleDays = PROGRAMME.stallIdleDays,
): StallAlert[] {
  const live = items.filter((i) => !i.pretend);
  const bySubject = new Map<string, EvidenceItem[]>();
  for (const item of live) {
    const list = bySubject.get(item.subject) || [];
    list.push(item);
    bySubject.set(item.subject, list);
  }
  const alerts: StallAlert[] = [];
  const now = Date.now();
  for (const [subject, rows] of bySubject) {
    const skillCounts = new Map<string, number>();
    for (const row of rows) {
      for (const f of row.evaluation?.findings || []) {
        if (f.severity === "ok" || f.action === "reject") continue;
        skillCounts.set(f.skill, (skillCounts.get(f.skill) || 0) + 1);
      }
    }
    for (const [skill, n] of skillCounts) {
      if (n >= sameFindingTimes) {
        alerts.push({
          kind: "repeat_finding",
          subject,
          skill,
          message: `Same finding "${skill}" seen ${n} times`,
          suggestedAction: "Coach in person on this technique",
        });
      }
    }
    const latest = [...rows].sort((a, b) => b.createdAt.localeCompare(a.createdAt))[0];
    if (latest) {
      const days = (now - new Date(latest.createdAt).getTime()) / (1000 * 60 * 60 * 24);
      if (days >= idleDays) {
        alerts.push({
          kind: "idle",
          subject,
          message: `No new submission for ${Math.floor(days)} days`,
          suggestedAction: "Suggest in-person coaching",
        });
      }
    }
    if (rows.length && !rows.some((r) => r.status === "queued")) {
      const advanced = rows.filter((r) => r.decision?.decision === "advance").length;
      if (advanced === 0 && rows.filter((r) => r.decision?.decision === "reinforce").length >= 2) {
        alerts.push({
          kind: "idle",
          subject,
          message: "Learner is looping on reinforce without an advance",
          suggestedAction: "Offer in-person coaching",
        });
      }
    }
  }
  return alerts;
}

export interface ReadinessReport {
  subject: string;
  evidenceCount: number;
  advances: number;
  reinforces: number;
  cellsTouched: string[];
  levelsReady: number[];
  isCertificate: false;
  disclaimer: string;
}

export function buildReadinessReport(subject: string, items: EvidenceItem[]): ReadinessReport {
  const mine = items.filter((i) => i.subject === subject && !i.pretend);
  const levelsReady: number[] = [];
  for (const level of [1, 2, 3]) {
    if (canUnlockNextLevel(subject, items, level).ok) levelsReady.push(level);
  }
  return {
    subject,
    evidenceCount: mine.length,
    advances: mine.filter((i) => i.decision?.decision === "advance").length,
    reinforces: mine.filter((i) => i.decision?.decision === "reinforce").length,
    cellsTouched: [...new Set(mine.map((i) => i.taskId))],
    levelsReady,
    isCertificate: false,
    disclaimer:
      "This is a certification readiness report only. Certification is awarded only by the certifying body's own test.",
  };
}

export interface AgreementSnapshot {
  decided: number;
  advancesOnCleanAi: number;
  reinforcesOnFlaggedAi: number;
  safetyBlocks: number;
  findingOverrides: number;
}

export function agreementSnapshot(items: EvidenceItem[]): AgreementSnapshot {
  const decided = items.filter((i) => i.status === "decided" && !i.pretend);
  let advancesOnCleanAi = 0;
  let reinforcesOnFlaggedAi = 0;
  let safetyBlocks = 0;
  for (const item of decided) {
    const findings = (item.evaluation?.findings || []).filter((f) => f.action !== "reject");
    const flagged = findings.some((f) => f.severity !== "ok");
    const safety = findings.some((f) => f.safetyCritical && f.severity !== "ok");
    if (item.decision?.decision === "advance" && !flagged) advancesOnCleanAi += 1;
    if (item.decision?.decision === "reinforce" && flagged) reinforcesOnFlaggedAi += 1;
    if (safety && item.decision?.decision !== "advance") safetyBlocks += 1;
  }
  return {
    decided: decided.length,
    advancesOnCleanAi,
    reinforcesOnFlaggedAi,
    safetyBlocks,
    findingOverrides: disagreementCount(items),
  };
}

export function maybeAutoEncourage(
  item: EvidenceItem,
  rule: AutoRule,
  priorAdvanceOnTask: boolean,
): AutoMessageLog | null {
  if (!rule.enabled || rule.kind !== "low_risk_encourage") return null;
  if (!priorAdvanceOnTask || !item.evaluation) return null;
  if (item.evaluation.aiUnsure || item.evaluation.confidence === "low") return null;
  if (item.evaluation.findings.some((f) => f.severity === "needs_work" || f.severity === "blocker")) {
    return null;
  }
  if (item.evaluation.findings.some((f) => f.safetyCritical && f.severity !== "ok")) return null;
  return {
    id: uid("auto"),
    subject: item.subject,
    taskId: item.taskId,
    message: "Good clean attempt — keep the same habits on the next practice.",
    ruleId: rule.id,
    createdAt: new Date().toISOString(),
  };
}
