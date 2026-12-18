import { QueryClient } from "@tanstack/react-query";
import { createRouter } from "@tanstack/react-router";
import { describe, expect, it } from "vitest";

import { allowedFor, roleMoreNav } from "@/data/nav";
import {
  activeDependents,
  filterBlocks,
  missingDependencies,
  type LegoBlock,
} from "@/lib/legoBlocks";
import { routeTree } from "@/routeTree.gen";

const block = (over: Partial<LegoBlock>): LegoBlock => ({
  id: "x",
  name: "X",
  state: "live",
  shippable: true,
  depends_on: [],
  enabled: false,
  active: false,
  ...over,
});

describe("Lego blocks page wiring", () => {
  it("filters blocks into active / available / roadmap", () => {
    const blocks = [
      block({ id: "a", active: true, enabled: true }),
      block({ id: "b" }),
      block({ id: "c", state: "partner", shippable: false, enabled: true }),
      block({ id: "d", state: "park", shippable: false }),
    ];
    const ids = (f: Parameters<typeof filterBlocks>[1]) => filterBlocks(blocks, f).map((b) => b.id);
    expect(ids("active")).toEqual(["a"]);
    expect(ids("available")).toEqual(["b"]);
    expect(ids("roadmap")).toEqual(["c", "d"]);
    expect(ids("all")).toEqual(["a", "b", "c", "d"]);
  });

  it("finds the prerequisites an add would pull in and the dependents that block a removal", () => {
    const blocks = [
      block({ id: "core", name: "Core", active: true }),
      block({ id: "data", name: "Data", depends_on: ["core"] }),
      block({ id: "dash", name: "Dash", depends_on: ["data"] }),
      block({ id: "quiz", name: "Quiz", depends_on: ["core"], active: true }),
    ];
    expect(missingDependencies(blocks, "dash").map((b) => b.id)).toEqual(["data"]);
    expect(missingDependencies(blocks, "quiz")).toEqual([]);
    expect(activeDependents(blocks, "core").map((b) => b.id)).toEqual(["quiz"]);
    expect(activeDependents(blocks, "quiz")).toEqual([]);
  });

  it("is reachable for staff roles only", () => {
    expect(allowedFor("instructor", "/blocks")).toBe(true);
    expect(allowedFor("trainingOfficer", "/blocks")).toBe(true);
    expect(allowedFor("learner", "/blocks")).toBe(false);
  });

  it("is listed in the staff More menus", () => {
    expect(roleMoreNav.instructor.some((i) => i.to === "/blocks")).toBe(true);
    expect(roleMoreNav.trainingOfficer.some((i) => i.to === "/blocks")).toBe(true);
    expect(roleMoreNav.learner.some((i) => i.to === "/blocks")).toBe(false);
  });

  it("matches a route for /blocks", () => {
    const router = createRouter({ routeTree, context: { queryClient: new QueryClient() } });
    expect(router.matchRoutes("/blocks").at(-1)?.routeId).toBe("/_shell/blocks");
  });
});
