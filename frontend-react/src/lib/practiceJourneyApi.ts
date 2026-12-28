import type {
  Decision,
  EvidenceItem,
  Evaluation,
  Finding,
  HelpStep,
  LearnerState,
} from "@/data/practiceJourney";

/** Drop undefined/empty-string values so optional fields are omitted (exactOptionalPropertyTypes). */
function optionalProps(values: Record<string, unknown>): Partial<EvidenceItem> {
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(values)) {
    if (v !== undefined && v !== null) out[k] = v;
  }
  return out as Partial<EvidenceItem>;
}

/** Map App API practice_evidence JSON into SPA EvidenceItem view model. */
export function mapApiEvidence(row: any): EvidenceItem {
  const evaluationRaw = row?.evaluation;
  let evaluation: Evaluation | undefined;
  if (evaluationRaw && typeof evaluationRaw === "object") {
    evaluation = {
      adapter: String(evaluationRaw.adapter || "weldiq_stub"),
      confidence: (evaluationRaw.confidence || "medium") as Evaluation["confidence"],
      label: String(evaluationRaw.label || "suggestion"),
      surfaceCheckOnly: Boolean(
        evaluationRaw.surface_check_only ?? evaluationRaw.surfaceCheckOnly ?? true,
      ),
      aiUnsure: Boolean(evaluationRaw.ai_unsure ?? evaluationRaw.aiUnsure),
      suggestedComment: String(
        evaluationRaw.suggested_comment || evaluationRaw.suggestedComment || "",
      ),
      findings: (Array.isArray(evaluationRaw.findings) ? evaluationRaw.findings : []).map(
        (f: any): Finding => ({
          skill: String(f.skill || "general"),
          severity: (f.severity || "info") as Finding["severity"],
          whatSeen: String(f.what_seen || f.whatSeen || ""),
          where: String(f.where || ""),
          safetyCritical: Boolean(f.safety_critical ?? f.safetyCritical),
          matchedVideo: f.matched_video || f.matchedVideo,
          matchedVr: f.matched_vr || f.matchedVr,
          action: f.action,
          editedNote: f.edited_note || f.editedNote,
        }),
      ),
    };
  }

  const decisionRaw = row?.decision;
  const decision =
    decisionRaw && typeof decisionRaw === "object"
      ? {
          decision: String(decisionRaw.decision || "reinforce") as Decision,
          message: String(decisionRaw.message || ""),
          instructor: String(decisionRaw.instructor || ""),
          skipVr: Boolean(decisionRaw.skip_vr ?? decisionRaw.skipVr),
          at: String(decisionRaw.at || new Date().toISOString()),
        }
      : undefined;

  const plan: HelpStep[] = (Array.isArray(row?.plan) ? row.plan : []).map((s: any, idx: number) => ({
    n: Number(s.n ?? idx + 1),
    kind: (s.kind || "micro_video") as HelpStep["kind"],
    skill: String(s.skill || s.skill_code || "general"),
    label: String(s.label || s.skill || `Step ${idx + 1}`),
    reason: String(s.reason || ""),
    done: Boolean(s.done),
    skipped: Boolean(s.skipped),
  }));

  return {
    id: String(row.id),
    taskId: String(row.task_id || row.taskId || ""),
    subject: String(row.subject || ""),
    mediaRef: String(row.media_ref || row.mediaRef || ""),
    status: (row.status || "queued") as EvidenceItem["status"],
    pretend: Boolean(row.pretend),
    createdAt: String(row.created_at || row.createdAt || new Date().toISOString()),
    ...optionalProps({
      qualityNote: row.quality_note || row.qualityNote,
      attemptMeta: row.attempt_meta || row.attemptMeta,
      evaluation,
      decision,
      plan: plan.length ? plan : undefined,
      comparisonTrend: row.comparison_trend || row.comparisonTrend,
      inPersonNotes: row.in_person_notes || decisionRaw?.in_person_notes,
    }),
  };
}

export function mapApiLearner(row: any, fallbackSubject: string): LearnerState {
  return {
    subject: String(row?.subject || fallbackSubject),
    theoryDone: Boolean(row?.theory_done ?? row?.theoryDone),
    safetyDone: Boolean(row?.safety_done ?? row?.safetyDone),
    drillsDone: Boolean(row?.drills_done ?? row?.drillsDone),
    safetyConfirmedBy: String(row?.safety_confirmed_by || row?.safetyConfirmedBy || ""),
    consentRecording: Boolean(row?.consent_recording ?? row?.consentRecording),
    goal: String(row?.goal || ""),
    pace: (row?.pace || "normal") as LearnerState["pace"],
    streakDays: Number(row?.streak_days ?? row?.streakDays ?? 0),
  };
}
