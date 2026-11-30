/**
 * Practice Journey — welding & automotive scenario (prototype data).
 * AI suggests; instructor decides. Readiness only — not a certificate.
 */

export type Scenario = "welding" | "automotive";
export type Decision = "reinforce" | "advance" | "repeat" | "coach_in_person";
export type Severity = "ok" | "needs_work" | "blocker" | "info";

export interface PracticeTask {
  id: string;
  scenario: Scenario;
  title: string;
  mediaKind: "photo" | "video";
  meta: Record<string, string | number | boolean>;
}

export interface Finding {
  skill: string;
  severity: Severity;
  whatSeen: string;
  where: string;
  safetyCritical?: boolean;
  matchedVideo?: string;
  matchedVr?: string;
}

export interface Evaluation {
  adapter: string;
  confidence: "high" | "medium" | "low" | "unsure";
  label: string;
  surfaceCheckOnly: boolean;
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
  evaluation?: Evaluation;
  decision?: {
    decision: Decision;
    message: string;
    instructor: string;
    skipVr?: boolean;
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

export interface PretendStudentRow {
  type: string;
  stallStage: string | null;
  decisions: number;
  loops: number;
}

export const PRACTICE_TASKS: PracticeTask[] = [
  {
    id: "weld_fillet_flat",
    scenario: "welding",
    title: "Fillet weld — flat",
    mediaKind: "photo",
    meta: { weld_type: "fillet", position: "flat", level: 1 },
  },
  {
    id: "weld_fillet_horizontal",
    scenario: "welding",
    title: "Fillet weld — horizontal",
    mediaKind: "photo",
    meta: { weld_type: "fillet", position: "horizontal", level: 1 },
  },
  {
    id: "auto_hv_isolation",
    scenario: "automotive",
    title: "High-voltage service — isolation check",
    mediaKind: "video",
    meta: { procedure: "hv_isolation", level: 1 },
  },
  {
    id: "auto_brake_pad",
    scenario: "automotive",
    title: "Brake pad replacement",
    mediaKind: "video",
    meta: { procedure: "brake_pad_replace", level: 1 },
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
  "clip_miss_isolation.mp4",
  "clip_hv_ok.mp4",
] as const;

function uid(prefix: string) {
  return `${prefix}-${Math.random().toString(36).slice(2, 9)}`;
}

export function evaluateMedia(task: PracticeTask, mediaRef: string): Evaluation | { rejected: string } {
  const ref = mediaRef.toLowerCase();
  if (!mediaRef.trim()) return { rejected: "Missing media reference" };
  if (ref.includes("blur") || ref.includes("dark") || ref.includes("unusable")) {
    return { rejected: "Media looks unusable (blur/dark). Retake before it reaches the teacher." };
  }
  if (task.scenario === "automotive" && ref.includes("handheld")) {
    return { rejected: "Video must be hands-free (A-01)." };
  }

  if (task.scenario === "welding") {
    if (ref.includes("uneven") || ref.includes("wide")) {
      return {
        adapter: "weldiq_stub",
        confidence: "medium",
        label: "suggestion — surface check only",
        surfaceCheckOnly: true,
        findings: [
          {
            skill: "travel_speed",
            severity: "needs_work",
            whatSeen: "Uneven bead width along the weld face",
            where: "center_third",
            matchedVideo: "Travel speed — even bead",
            matchedVr: "VR: hold travel speed",
          },
        ],
        suggestedComment: "Good stance — next, keep bead width even with steady travel speed.",
      };
    }
    return {
      adapter: "weldiq_stub",
      confidence: "high",
      label: "suggestion — surface check only (not proof of soundness)",
      surfaceCheckOnly: true,
      findings: [
        {
          skill: "surface_appearance",
          severity: "ok",
          whatSeen: "No obvious surface defects in this photo",
          where: "full_bead",
        },
      ],
      suggestedComment: "Clean surface appearance — confirm soundness with your own test before advancing.",
    };
  }

  if (ref.includes("miss") || ref.includes("skip")) {
    return {
      adapter: "walkthrough_stub",
      confidence: "medium",
      label: "suggestion",
      surfaceCheckOnly: false,
      findings: [
        {
          skill: "hv_isolation_check",
          severity: "blocker",
          whatSeen: "Safety-critical isolation check not visible",
          where: "t=00:42",
          safetyCritical: true,
          matchedVideo: "Verify HV isolation",
          matchedVr: "VR: HV isolation procedure",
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
    findings: [
      {
        skill: "procedure_order",
        severity: "ok",
        whatSeen: "Visible steps appear in expected order",
        where: "full_clip",
      },
    ],
    suggestedComment: "Good procedure flow — ready for the next task when you are.",
  };
}

export function buildHelpPlan(
  evaluation: Evaluation,
  message: string,
  skipVr: boolean,
): HelpStep[] {
  const steps: HelpStep[] = [];
  for (const f of evaluation.findings) {
    if (f.severity === "ok") continue;
    steps.push({
      n: steps.length + 1,
      kind: "micro_video",
      skill: f.skill,
      label: f.matchedVideo || `Watch: ${f.skill.replaceAll("_", " ")}`,
      reason: f.whatSeen,
    });
    if (!skipVr && f.matchedVr) {
      steps.push({
        n: steps.length + 1,
        kind: "vr_exercise",
        skill: f.skill,
        label: f.matchedVr,
        reason: f.whatSeen,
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
  for (const f of evaluation.findings) {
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
): EvidenceItem | { error: string } {
  const result = evaluateMedia(task, mediaRef);
  if ("rejected" in result) {
    return {
      id: uid("ev"),
      taskId: task.id,
      subject,
      mediaRef,
      status: "rejected_media",
      pretend: false,
      createdAt: new Date().toISOString(),
    };
  }
  return {
    id: uid("ev"),
    taskId: task.id,
    subject,
    mediaRef,
    status: "queued",
    pretend: false,
    createdAt: new Date().toISOString(),
    evaluation: result,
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
    decision: { decision, message, instructor, skipVr },
    plan,
  };
}

export function runPretendCohort(seed: number, scenario: Scenario): PretendStudentRow[] {
  const types = ["steady", "anxious", "rushed", "stuck", "confident"] as const;
  return types.map((type, i) => {
    const n = (seed * 17 + i * 31) % 100;
    return {
      type,
      stallStage: n > 70 ? (["submit", "micro_learning", "return_practice"] as const)[n % 3] : null,
      decisions: 1 + (n % 4),
      loops: n % 3,
    };
  });
}

export function taskById(id: string): PracticeTask | undefined {
  return PRACTICE_TASKS.find((t) => t.id === id);
}

/** v1 = welding only; v2+ = both scenarios. */
export function tasksForVersion(version: number): PracticeTask[] {
  if (version < 2) return PRACTICE_TASKS.filter((t) => t.scenario === "welding");
  return PRACTICE_TASKS;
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
  *,
  sameFindingTimes = 3,
): StallAlert[] {
  const live = items.filter((i) => !i.pretend);
  const bySubject = new Map<string, EvidenceItem[]>();
  for (const item of live) {
    const list = bySubject.get(item.subject) || [];
    list.push(item);
    bySubject.set(item.subject, list);
  }
  const alerts: StallAlert[] = [];
  for (const [subject, rows] of bySubject) {
    const skillCounts = new Map<string, number>();
    for (const row of rows) {
      for (const f of row.evaluation?.findings || []) {
        if (f.severity === "ok") continue;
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
  isCertificate: false;
  disclaimer: string;
}

export function buildReadinessReport(subject: string, items: EvidenceItem[]): ReadinessReport {
  const mine = items.filter((i) => i.subject === subject && !i.pretend);
  return {
    subject,
    evidenceCount: mine.length,
    advances: mine.filter((i) => i.decision?.decision === "advance").length,
    reinforces: mine.filter((i) => i.decision?.decision === "reinforce").length,
    cellsTouched: [...new Set(mine.map((i) => i.taskId))],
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
}

export function agreementSnapshot(items: EvidenceItem[]): AgreementSnapshot {
  const decided = items.filter((i) => i.status === "decided" && !i.pretend);
  let advancesOnCleanAi = 0;
  let reinforcesOnFlaggedAi = 0;
  let safetyBlocks = 0;
  for (const item of decided) {
    const flagged = (item.evaluation?.findings || []).some((f) => f.severity !== "ok");
    const safety = (item.evaluation?.findings || []).some(
      (f) => f.safetyCritical && f.severity !== "ok",
    );
    if (item.decision?.decision === "advance" && !flagged) advancesOnCleanAi += 1;
    if (item.decision?.decision === "reinforce" && flagged) reinforcesOnFlaggedAi += 1;
    if (safety && item.decision?.decision !== "advance") safetyBlocks += 1;
  }
  return {
    decided: decided.length,
    advancesOnCleanAi,
    reinforcesOnFlaggedAi,
    safetyBlocks,
  };
}
