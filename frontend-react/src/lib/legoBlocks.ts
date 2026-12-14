export type BlockState = "live" | "thin" | "partner" | "park";

export interface LegoBlock {
  id: string;
  name: string;
  state: BlockState;
  shippable: boolean;
  depends_on: string[];
  enabled: boolean;
  active: boolean;
  track?: string;
  notes?: string;
}

/** Response of GET/PATCH /api/v1/app/blocks (envelope already unwrapped by `api`). */
export interface BlocksView {
  blocks: LegoBlock[];
  summary: {
    total: number;
    selected: number;
    active: number;
    by_state: Partial<Record<BlockState, number>>;
    active_by_state: Partial<Record<BlockState, number>>;
    selection: "explicit" | "capabilities";
  };
  presets?: { id: string; count: number; enabled_count: number }[];
  segment?: string;
  /** True for school admins — they may add / remove blocks for their institution. */
  can_manage?: boolean;
  /** Present on PATCH responses only. */
  changed?: { added: string[]; removed: string[]; warnings: string[] };
}

export type BlockFilter = "active" | "available" | "roadmap" | "all";

/** Which blocks a filter tab shows. */
export function filterBlocks(blocks: LegoBlock[], filter: BlockFilter): LegoBlock[] {
  switch (filter) {
    case "active":
      return blocks.filter((b) => b.active);
    case "available":
      return blocks.filter((b) => b.shippable && !b.active);
    case "roadmap":
      return blocks.filter((b) => !b.shippable);
    default:
      return blocks;
  }
}

/** Prerequisite blocks (transitive) that adding `id` would pull in. */
export function missingDependencies(blocks: LegoBlock[], id: string): LegoBlock[] {
  const byId = new Map(blocks.map((b) => [b.id, b] as const));
  const seen = new Set<string>();
  const walk = (bid: string) => {
    for (const dep of byId.get(bid)?.depends_on ?? []) {
      if (!seen.has(dep)) {
        seen.add(dep);
        walk(dep);
      }
    }
  };
  walk(id);
  return [...seen]
    .map((d) => byId.get(d))
    .filter((b): b is LegoBlock => !!b && !b.active);
}

/** Active blocks that depend directly on `id` — they block its removal. */
export function activeDependents(blocks: LegoBlock[], id: string): LegoBlock[] {
  return blocks.filter((b) => b.active && b.depends_on.includes(id));
}
