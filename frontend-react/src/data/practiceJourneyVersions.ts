/**
 * Practice Journey product versions (build plan).
 * UI unlocks features by version so v1 stays shippable while v2/v3 grow.
 */

export type PracticeVersion = 1 | 2 | 3 | 4;

export interface VersionSpec {
  id: PracticeVersion;
  label: string;
  goal: string;
  doneWhen: string[];
  includes: string[];
  /** Tabs unlocked at this version (cumulative). */
  tabs: Array<"student" | "instructor" | "journey" | "help" | "pretend" | "pilot" | "roadmap">;
}

export const PRACTICE_VERSIONS: VersionSpec[] = [
  {
    id: 1,
    label: "v1",
    goal: "First working loop",
    doneWhen: [
      "Teacher sees history with evidence + AI findings",
      "Bad uploads stopped before the queue",
      "No student message without instructor action",
      "Happy path works end to end",
    ],
    includes: [
      "Prerequisites gate",
      "Submit photo/video reference",
      "AI suggestion stub (WeldIQ / walkthrough)",
      "Instructor decide (reinforce / advance / repeat / coach)",
      "Journey record + surface-check / safety rules",
    ],
    tabs: ["student", "instructor", "journey"],
  },
  {
    id: 2,
    label: "v2",
    goal: "Help loop",
    doneWhen: [
      "Both welding and automotive tasks available",
      "Reinforce builds video → VR → bench plan",
      "Skip VR path works",
      "Pretend students stay off the live queue",
    ],
    includes: [
      "Second scenario tasks",
      "Help plan with skippable VR",
      "Mark micro-learning / VR complete",
      "Pretend cohort runner",
    ],
    tabs: ["student", "instructor", "journey", "help", "pretend"],
  },
  {
    id: 3,
    label: "v3",
    goal: "Pilot polish",
    doneWhen: [
      "Stall alerts suggest an action",
      "AI–instructor agreement is visible",
      "Readiness report cannot be mistaken for a certificate",
      "Finding → skill → help map is complete for stub types",
    ],
    includes: [
      "Stall alerts (idle / repeat finding)",
      "Agreement snapshot",
      "Readiness report panel",
      "Finding → skill content map",
    ],
    tabs: ["student", "instructor", "journey", "help", "pretend", "pilot"],
  },
  {
    id: 4,
    label: "v4+",
    goal: "Live vendors & EdVidura hub (later)",
    doneWhen: [
      "Real WeldIQ / walkthrough sample payloads connected",
      "Real Skill + VR report back into the journey",
      "Optional merge into EdVidura tenant hub",
    ],
    includes: [
      "Vendor adapters (not stub)",
      "GPU-backed evaluation workers",
      "Hub integration (out of scope for this prototype screen)",
    ],
    tabs: ["student", "instructor", "journey", "help", "pretend", "pilot", "roadmap"],
  },
];

export function versionSpec(id: PracticeVersion): VersionSpec {
  return PRACTICE_VERSIONS.find((v) => v.id === id) ?? PRACTICE_VERSIONS[0]!;
}

export function tabsForVersion(id: PracticeVersion): VersionSpec["tabs"] {
  return versionSpec(id).tabs;
}
