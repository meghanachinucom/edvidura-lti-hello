import { useEffect, useMemo, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { CheckCircle2, Circle, Layers } from "lucide-react";
import { PageHeading } from "@/components/shared/PageHeading";
import { PillTabs } from "@/components/shared/PillTabs";
import { StatusBanner } from "@/components/shared/StatusBanner";
import { ListPageBody } from "@/components/shared/ListPageBody";
import { useRole } from "@/components/shell/RoleContext";
import { api } from "@/lib/api";
import { DESIGN_PRESETS } from "@/lib/designSystem";
import { ConfirmDialog } from "@/components/shared/ConfirmDialog";
import { ErrorAlert } from "@/components/shared/ErrorAlert";
import {
  activeDependents,
  filterBlocks,
  missingDependencies,
  type BlockFilter,
  type BlocksView,
  type BlockState,
  type LegoBlock,
} from "@/lib/legoBlocks";

export const Route = createFileRoute("/_shell/blocks")({ component: Page });

const STATE_LABEL: Record<BlockState, string> = {
  live: "Live",
  thin: "Thin",
  partner: "Partner",
  park: "Parked",
};

const STATE_HELP: Record<BlockState, string> = {
  live: "Shipped in EdVidura.",
  thin: "Shipped, with a lighter feature set.",
  partner: "Delivered by a partner LMS / tool, not inside EdVidura.",
  park: "On the roadmap — not available yet.",
};

const STATE_BADGE: Record<BlockState, string> = {
  live: "bg-success/10 text-success",
  thin: "bg-accent/10 text-ink",
  partner: "bg-primary/10 text-primary",
  park: "bg-surface-sunken text-ink-muted border border-border",
};

function Page() {
  const { role } = useRole();
  const [view, setView] = useState<BlocksView | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<BlockFilter>("active");
  const [pending, setPending] = useState<{ block: LegoBlock; action: "enable" | "disable" } | null>(
    null,
  );
  const [saving, setSaving] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = () => {
    setLoading(true);
    setError(null);
    api
      .get<BlocksView>("/api/v1/app/blocks")
      .then((res) => setView(res && Array.isArray(res.blocks) ? res : null))
      .catch((err: any) => setError(err?.message || "Could not load Lego blocks."))
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const names = useMemo(
    () => new Map((view?.blocks ?? []).map((b) => [b.id, b.name] as const)),
    [view],
  );
  const rows = useMemo(() => filterBlocks(view?.blocks ?? [], filter), [view, filter]);
  const counts = useMemo(
    () => ({
      active: filterBlocks(view?.blocks ?? [], "active").length,
      available: filterBlocks(view?.blocks ?? [], "available").length,
      roadmap: filterBlocks(view?.blocks ?? [], "roadmap").length,
      all: view?.blocks.length ?? 0,
    }),
    [view],
  );
  const isAdmin = role === "trainingOfficer";
  const canManage = isAdmin && view?.can_manage === true;

  const applyChange = () => {
    if (!pending) return;
    const { block, action } = pending;
    setSaving(true);
    setActionError(null);
    setNotice(null);
    api
      .patch<BlocksView>("/api/v1/app/blocks", {
        enable: action === "enable" ? [block.id] : [],
        disable: action === "disable" ? [block.id] : [],
      })
      .then((res) => {
        if (res && Array.isArray(res.blocks)) setView(res);
        const added = res?.changed?.added ?? [];
        const removed = res?.changed?.removed ?? [];
        const label = (ids: string[]) =>
          ids.map((i) => res?.blocks.find((b) => b.id === i)?.name ?? i).join(", ");
        setNotice(
          action === "enable"
            ? `Added ${label(added) || block.name}.`
            : `Removed ${label(removed) || block.name}.`,
        );
      })
      .catch((err: any) => setActionError(err?.message || "Could not update blocks."))
      .finally(() => {
        setSaving(false);
        setPending(null);
      });
  };

  const pendingBody = (() => {
    if (!pending) return "";
    if (pending.action === "disable") {
      return `${pending.block.name} and the features it unlocks will be switched off for your whole institution.`;
    }
    const extra = missingDependencies(view?.blocks ?? [], pending.block.id).map((b) => b.name);
    return extra.length
      ? `${pending.block.name} will be switched on for your whole institution, together with the blocks it builds on: ${extra.join(", ")}.`
      : `${pending.block.name} will be switched on for your whole institution.`;
  })();

  return (
    <div className={DESIGN_PRESETS.pageContainer}>
      <PageHeading
        text="Lego blocks"
        context="The capability blocks your institution has switched on, and what else is available."
      />

      {view && (
        <p className="text-sm text-ink-muted">
          <span className="font-semibold text-ink">{view.summary.active}</span> of{" "}
          {view.summary.total} blocks active
          {view.summary.selection === "capabilities"
            ? " (derived from your plan's capabilities)."
            : "."}{" "}
          {canManage
            ? "Add or remove blocks below — changes apply to your whole institution."
            : "Your school admin manages which blocks are enabled."}
        </p>
      )}

      {notice && <StatusBanner variant="success">{notice}</StatusBanner>}
      {actionError && <ErrorAlert message={actionError} />}

      <PillTabs
        label="Filter blocks"
        active={filter}
        items={[
          { id: "active", label: `Active (${counts.active})`, onSelect: () => setFilter("active") },
          {
            id: "available",
            label: `Available (${counts.available})`,
            onSelect: () => setFilter("available"),
          },
          {
            id: "roadmap",
            label: `Partner & roadmap (${counts.roadmap})`,
            onSelect: () => setFilter("roadmap"),
          },
          { id: "all", label: `All (${counts.all})`, onSelect: () => setFilter("all") },
        ]}
      />

      <ListPageBody
        loading={loading}
        error={error}
        empty={rows.length === 0}
        emptyTitle={filter === "active" ? "No active blocks yet" : "No blocks in this view"}
        emptyHelp={
          filter === "active"
            ? canManage
              ? "Open the Available tab to add blocks."
              : "Ask your school admin to enable blocks."
            : "Try another filter."
        }
        onRetry={load}
        skeletonCount={6}
      >
        <div className="grid gap-4 tablet:grid-cols-2 desktop:grid-cols-3">
          {rows.map((b) => (
            <article key={b.id} className={`${DESIGN_PRESETS.card} space-y-3`} data-block-id={b.id}>
              <header className="flex items-start justify-between gap-3">
                <div className="flex min-w-0 items-center gap-2">
                  <Layers size={18} className="shrink-0 text-secondary" aria-hidden />
                  <h2 className="font-heading text-base font-bold text-ink">{b.name}</h2>
                </div>
                <span
                  className={`shrink-0 rounded-full px-2.5 py-1 text-xs font-semibold ${STATE_BADGE[b.state]}`}
                  title={STATE_HELP[b.state]}
                >
                  {STATE_LABEL[b.state]}
                </span>
              </header>

              <p
                className={`flex items-center gap-1.5 text-sm font-medium ${
                  b.active ? "text-success" : "text-ink-muted"
                }`}
              >
                {b.active ? (
                  <CheckCircle2 size={16} aria-hidden />
                ) : (
                  <Circle size={16} aria-hidden />
                )}
                {b.active
                  ? "Active for your institution"
                  : b.enabled
                    ? "On your plan — not deliverable in EdVidura"
                    : b.shippable
                      ? "Not enabled"
                      : STATE_HELP[b.state]}
              </p>

              {b.depends_on.length > 0 && (
                <p className="text-xs text-ink-muted">
                  Builds on: {b.depends_on.map((d) => names.get(d) ?? d).join(", ")}
                </p>
              )}
              {isAdmin && b.notes ? <p className="text-xs text-ink-muted">{b.notes}</p> : null}

              {canManage && b.shippable && !b.active && (
                <button
                  type="button"
                  className={DESIGN_PRESETS.btnPrimary + " text-sm"}
                  disabled={saving}
                  onClick={() => setPending({ block: b, action: "enable" })}
                >
                  Add block
                </button>
              )}
              {canManage &&
                b.active &&
                (() => {
                  const needed = activeDependents(view?.blocks ?? [], b.id);
                  return needed.length ? (
                    <p className="text-xs text-ink-muted">
                      Needed by {needed.map((n) => n.name).join(", ")}
                    </p>
                  ) : (
                    <button
                      type="button"
                      className={DESIGN_PRESETS.btnSecondary + " text-sm"}
                      disabled={saving}
                      onClick={() => setPending({ block: b, action: "disable" })}
                    >
                      Remove
                    </button>
                  );
                })()}
            </article>
          ))}
        </div>
      </ListPageBody>

      {isAdmin && view?.presets && view.presets.length > 0 && (
        <section className={`${DESIGN_PRESETS.card} space-y-3`} aria-labelledby="blocks-presets">
          <h2 id="blocks-presets" className="font-heading text-lg font-bold text-ink">
            Packs
          </h2>
          <p className="text-sm text-ink-muted">
            How much of each standard pack your institution already has selected.
          </p>
          <ul className="grid gap-2 tablet:grid-cols-2">
            {view.presets.map((p) => (
              <li
                key={p.id}
                className="flex items-center justify-between rounded-control border border-border bg-surface px-3 py-2 text-sm"
              >
                <span className="font-medium text-ink">{p.id.replace(/_/g, " ")}</span>
                <span className="text-ink-muted">
                  {p.enabled_count} / {p.count}
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <ConfirmDialog
        open={pending !== null}
        title={pending?.action === "disable" ? `Remove ${pending.block.name}?` : `Add ${pending?.block.name ?? "block"}?`}
        body={pendingBody}
        confirmLabel={saving ? "Saving…" : pending?.action === "disable" ? "Remove" : "Add block"}
        cancelLabel="Cancel"
        onConfirm={applyChange}
        onCancel={() => (saving ? undefined : setPending(null))}
      />

      {view && view.blocks.length === 0 && !loading && !error && (
        <StatusBanner variant="info">No block catalog is available for this tenant.</StatusBanner>
      )}
    </div>
  );
}
