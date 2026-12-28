import { useEffect, useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import {
  Server,
  Activity,
  Database,
  ShieldAlert,
  RefreshCw,
  Layers,
  CheckCircle2,
  PlusCircle,
  Blocks,
} from "lucide-react";
import { t } from "@/i18n";
import { PageHeading } from "@/components/shared/PageHeading";
import { CountUp } from "@/components/shared/CountUp";
import { StatusBanner } from "@/components/shared/StatusBanner";
import { PillTabs, type PillTab } from "@/components/shared/PillTabs";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { api } from "@/lib/api";

// OP-02 Operator Platform Console: Multi-tenant management, system health, and telemetry.
export const Route = createFileRoute("/ops/dashboard")({
  head: () => ({
    meta: [
      { title: t("OP.title") + t("app.titleSuffix") },
      { name: "description", content: t("OP.lead") },
      { property: "og:title", content: t("OP.title") + t("app.titleSuffix") },
      { property: "og:description", content: t("OP.lead") },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
      { name: "robots", content: "noindex" },
    ],
  }),
  component: Page,
});

interface OpsOverview {
  tenants: TenantSummary[];
  institutions: Array<{
    id: string;
    name: string;
    code: string;
  }>;
  platforms: Array<{
    id: string;
    issuer: string;
    client_id: string;
    tenant_id: string;
  }>;
  integration_status: {
    lrs_pending?: number;
    lrs_failed?: number;
    db_healthy?: boolean;
    redis_healthy?: boolean;
  };
}

interface TenantSummary {
  id: string;
  slug: string;
  name: string;
  status: string;
  segment?: string;
  enabled_blocks?: string[];
}

interface LegoBlock {
  id: string;
  name: string;
  description?: string;
  notes?: string;
  state?: "live" | "thin" | "partner" | "park";
  track?: string;
  queue?: number;
}

interface BlockPreset {
  id: string;
  blocks: string[];
  count: number;
}

interface BlocksCatalog {
  blocks: LegoBlock[];
  presets: BlockPreset[];
  build_queue: LegoBlock[];
}

function Page() {
  const [activeTab, setActiveTab] = useState<"overview" | "blocks" | "platforms">("overview");
  const [data, setData] = useState<OpsOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [overviewError, setOverviewError] = useState<string | null>(null);
  const [retryingLrs, setRetryingLrs] = useState(false);
  const [lrsMessage, setLrsMessage] = useState<string | null>(null);

  // Blocks Catalog state
  const [blocksData, setBlocksData] = useState<BlocksCatalog | null>(null);
  const [blocksLoading, setBlocksLoading] = useState(false);
  const [blocksError, setBlocksError] = useState<string | null>(null);

  // Tenant Provisioning state
  const [createTenantOpen, setCreateTenantOpen] = useState(false);
  const [tenantName, setTenantName] = useState("");
  const [tenantSlug, setTenantSlug] = useState("");
  const [tenantSegment, setTenantSegment] = useState("school");
  const [creatingTenant, setCreatingTenant] = useState(false);
  const [createSuccess, setCreateSuccess] = useState<string | null>(null);
  const [createError, setCreateError] = useState<string | null>(null);

  // Legacy sales workflow: select client, rename, choose pack, apply.
  const [configTenant, setConfigTenant] = useState<TenantSummary | null>(null);
  const [configName, setConfigName] = useState("");
  const [configSegment, setConfigSegment] = useState("school");
  const [selectedBlocks, setSelectedBlocks] = useState<string[]>([]);
  const [activePreset, setActivePreset] = useState<string | null>(null);
  const [savingPack, setSavingPack] = useState(false);
  const [packMessage, setPackMessage] = useState<string | null>(null);
  const [packError, setPackError] = useState<string | null>(null);

  const loadOverview = () => {
    setLoading(true);
    setOverviewError(null);
    api
      .get<OpsOverview>("/api/v1/ops/overview")
      .then((res) => {
        if (res) setData(res);
      })
      .catch((err) => {
        setData(null);
        setOverviewError(err instanceof Error ? err.message : "Could not load operator data.");
      })
      .finally(() => setLoading(false));
  };

  const loadBlocks = () => {
    setBlocksLoading(true);
    setBlocksError(null);
    api
      .get<BlocksCatalog>("/admin/blocks")
      .then((res) => {
        if (res) setBlocksData(res);
      })
      .catch((err) => {
        setBlocksData(null);
        setBlocksError(err instanceof Error ? err.message : "Could not load the Lego catalog.");
      })
      .finally(() => setBlocksLoading(false));
  };

  useEffect(() => {
    loadOverview();
  }, []);

  useEffect(() => {
    if (activeTab === "blocks") {
      loadBlocks();
    }
  }, [activeTab]);

  const handleRetryLrs = async () => {
    setRetryingLrs(true);
    setLrsMessage(null);
    try {
      await api.post("/api/v1/ops/retry-lrs");
      setLrsMessage("Queued LRS telemetry retry for pending and failed statements.");
      loadOverview();
    } catch (err: any) {
      setLrsMessage(`LRS retry failed: ${err?.message || "request rejected"}`);
    } finally {
      setRetryingLrs(false);
    }
  };

  const handleCreateTenant = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!tenantName.trim() || !tenantSlug.trim()) return;
    setCreatingTenant(true);
    setCreateSuccess(null);
    setCreateError(null);
    try {
      await api.post("/admin/tenants", {
        name: tenantName.trim(),
        slug: tenantSlug.trim(),
        segment: tenantSegment,
      });
      setCreateSuccess(`Tenant "${tenantName.trim()}" successfully provisioned.`);
      setTenantName("");
      setTenantSlug("");
      setCreateTenantOpen(false);
      loadOverview();
    } catch (err: any) {
      setCreateError(err?.message || "Tenant provisioning failed.");
    } finally {
      setCreatingTenant(false);
    }
  };

  const openPackEditor = (tenant: TenantSummary) => {
    setConfigTenant(tenant);
    setConfigName(tenant.name);
    setConfigSegment(
      ["school", "corporate", "government"].includes(tenant.segment || "")
        ? tenant.segment!
        : "school",
    );
    setSelectedBlocks(tenant.enabled_blocks || []);
    setActivePreset(null);
    setPackMessage(null);
    setPackError(null);
    if (!blocksData) loadBlocks();
  };

  const selectPreset = (preset: BlockPreset) => {
    setActivePreset(preset.id);
    setSelectedBlocks([...preset.blocks]);
  };

  const toggleBlock = (blockId: string) => {
    setActivePreset(null);
    setSelectedBlocks((current) =>
      current.includes(blockId) ? current.filter((id) => id !== blockId) : [...current, blockId],
    );
  };

  const saveTenantPack = async () => {
    if (!configTenant || !configName.trim()) return;
    setSavingPack(true);
    setPackMessage(null);
    setPackError(null);
    try {
      if (configName.trim() !== configTenant.name) {
        await api.patch(`/admin/tenants/${configTenant.id}/name`, {
          name: configName.trim(),
        });
      }
      const result = await api.patch<{
        warnings?: string[];
        unavailable?: Array<{ id?: string; name?: string }>;
      }>(`/admin/tenants/${configTenant.id}/blocks`, {
        blocks: selectedBlocks,
        segment: configSegment,
        replace: true,
      });
      const warnings = result?.warnings || [];
      setPackMessage(
        warnings.length
          ? `Pack applied with warning: ${warnings.join(" ")}`
          : `Pack applied to ${configName.trim()}.`,
      );
      loadOverview();
    } catch (err: any) {
      setPackError(err?.message || "Could not apply this Lego pack.");
    } finally {
      setSavingPack(false);
    }
  };

  const tenants = data?.tenants || [];
  const institutions = data?.institutions || [];
  const platforms = data?.platforms || [];

  const tabItems: PillTab[] = [
    { id: "overview", label: "Tenants & Telemetry", onSelect: () => setActiveTab("overview") },
    { id: "blocks", label: "Sellable Blocks Catalog", onSelect: () => setActiveTab("blocks") },
    {
      id: "platforms",
      label: `LTI 1.3 Deployments (${platforms.length})`,
      onSelect: () => setActiveTab("platforms"),
    },
  ];

  return (
    <div className="mx-auto w-full max-w-content space-y-6 px-4 py-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <PageHeading text={t("OP.title")} />
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setCreateTenantOpen(true)}
            className="btn-primary inline-flex items-center gap-1.5 text-xs"
          >
            <PlusCircle size={14} /> Provision Tenant
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("blocks")}
            className="btn-secondary inline-flex items-center gap-1.5 text-xs"
          >
            <Blocks size={14} /> Lego Catalog
          </button>
          <button
            type="button"
            onClick={loadOverview}
            disabled={loading}
            className="btn-secondary inline-flex items-center gap-1.5 text-xs"
          >
            <RefreshCw size={14} className={loading ? "animate-spin" : ""} /> Refresh
          </button>
        </div>
      </div>

      <p className="max-w-reading text-sm text-ink-muted">
        Multi-tenant platform orchestration, health telemetry, and LTI 1.3 platform deployment
        management across institutional deployments.
      </p>

      {lrsMessage && <StatusBanner variant="success">{lrsMessage}</StatusBanner>}
      {overviewError && <StatusBanner variant="error">{overviewError}</StatusBanner>}
      {createSuccess && <StatusBanner variant="success">{createSuccess}</StatusBanner>}
      {createError && <StatusBanner variant="error">{createError}</StatusBanner>}

      {/* KPI Cards */}
      <section aria-label="Platform figures" className="grid grid-cols-2 gap-3 desktop:grid-cols-4">
        <article className="rounded-surface border border-border border-t-4 border-t-secondary bg-surface p-4 shadow-sm">
          <p className="text-sm text-ink-muted">Active Tenants</p>
          <p className="mt-2 font-heading text-2xl font-bold text-ink">
            <CountUp value={tenants.length} />
          </p>
        </article>
        <article className="rounded-surface border border-border border-t-4 border-t-accent bg-surface p-4 shadow-sm">
          <p className="text-sm text-ink-muted">Registered Institutions</p>
          <p className="mt-2 font-heading text-2xl font-bold text-ink">
            <CountUp value={institutions.length} />
          </p>
        </article>
        <article className="rounded-surface border border-border border-t-4 border-t-success bg-surface p-4 shadow-sm">
          <p className="text-sm text-ink-muted">LTI 1.3 Deployments</p>
          <p className="mt-2 font-heading text-2xl font-bold text-ink">
            <CountUp value={platforms.length} />
          </p>
        </article>
        <article className="rounded-surface border border-border border-t-4 border-t-metric bg-surface p-4 shadow-sm">
          <p className="text-sm text-ink-muted">Database State</p>
          {data ? (
            <p className="mt-2 font-heading text-lg font-bold text-success flex items-center gap-1.5">
              <CheckCircle2 size={20} /> Healthy
            </p>
          ) : (
            <p className="mt-2 font-heading text-lg font-bold text-ink-muted">Unknown</p>
          )}
        </article>
      </section>

      <PillTabs items={tabItems} active={activeTab} label="Operator Console Navigation" />

      {activeTab === "overview" && (
        <>
          {/* Actions and Telemetry */}
          <div className="grid gap-6 tablet:grid-cols-2">
            <div className="rounded-surface border border-border bg-surface p-6 shadow-sm space-y-4">
              <h2 className="font-heading text-lg font-bold text-ink">
                LRS Telemetry & Statement Pipeline
              </h2>
              <p className="text-sm text-ink-muted">
                Monitors xAPI statement queuing, failed delivery buffers, and tenant isolation
                state.
              </p>
              <div className="flex items-center justify-between p-3 rounded-surface bg-highlight text-sm text-ink">
                <span>Pending Queued Statements:</span>
                <span className="font-mono font-semibold">
                  {data?.integration_status?.lrs_pending ?? "—"}
                </span>
              </div>
              <button
                type="button"
                disabled={retryingLrs}
                onClick={handleRetryLrs}
                className="btn-primary w-full text-center"
              >
                {retryingLrs ? "Retrying Pipeline..." : "Retry Queued LRS Statements"}
              </button>
            </div>

            <div className="rounded-surface border border-border bg-surface p-6 shadow-sm space-y-4">
              <h2 className="font-heading text-lg font-bold text-ink">
                Tenant Provisioning & Governance
              </h2>
              <p className="text-sm text-ink-muted">
                Onboard new educational institutions, manage tenant feature flags, and bind LMS
                keys.
              </p>
              <div className="flex flex-col gap-2">
                <button
                  type="button"
                  onClick={() => setCreateTenantOpen(true)}
                  className="btn-secondary flex items-center justify-between text-sm text-left"
                >
                  <span>Provision New Tenant Realm</span>
                  <PlusCircle size={16} />
                </button>
                <button
                  type="button"
                  onClick={() => setActiveTab("blocks")}
                  className="btn-secondary flex items-center justify-between text-sm"
                >
                  <span>Manage Tenant Features & Blocks</span>
                  <Blocks size={16} />
                </button>
              </div>
            </div>
          </div>

          {/* Multi-Tenant Directory Table */}
          <section
            aria-labelledby="tenants-dir"
            className="rounded-surface border border-border bg-surface p-6 shadow-sm"
          >
            <h2 id="tenants-dir" className="font-heading text-xl font-bold text-ink mb-4">
              Multi-Tenant Realm Directory
            </h2>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm text-ink">
                <thead className="border-b border-border bg-highlight/50 text-xs uppercase tracking-wider text-ink-muted">
                  <tr>
                    <th className="p-3">Realm Identifier</th>
                    <th className="p-3">Institution Name</th>
                    <th className="p-3">Status</th>
                    <th className="p-3">Segment</th>
                    <th className="p-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {tenants.map((t) => (
                    <tr key={t.id} className="hover:bg-highlight/30 transition-colors">
                      <td className="p-3 font-mono text-xs">{t.slug}</td>
                      <td className="p-3 font-semibold">{t.name}</td>
                      <td className="p-3">
                        <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold bg-success/10 text-success uppercase">
                          {t.status}
                        </span>
                      </td>
                      <td className="p-3 text-ink-muted capitalize">{t.segment || "—"}</td>
                      <td className="p-3 text-right">
                        <button
                          type="button"
                          onClick={() => openPackEditor(t)}
                          className="text-secondary underline text-xs font-semibold"
                        >
                          Configure pack
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}

      {activeTab === "blocks" && (
        <section
          aria-labelledby="blocks-cat"
          className="rounded-surface border border-border bg-surface p-6 shadow-sm space-y-4"
        >
          <div className="flex items-center justify-between">
            <div>
              <h2 id="blocks-cat" className="font-heading text-xl font-bold text-ink">
                Sellable Modular Blocks Catalog
              </h2>
              <p className="text-sm text-ink-muted mt-1">
                Lego building blocks configurable per educational institution realm.
              </p>
            </div>
            <button
              type="button"
              onClick={loadBlocks}
              disabled={blocksLoading}
              className="btn-secondary text-xs inline-flex items-center gap-1"
            >
              <RefreshCw size={12} className={blocksLoading ? "animate-spin" : ""} /> Refresh
            </button>
          </div>
          {blocksError && <StatusBanner variant="error">{blocksError}</StatusBanner>}
          {blocksData?.presets?.length ? (
            <div className="rounded-surface border border-border bg-highlight/20 p-4">
              <h3 className="text-sm font-bold text-ink">Pack presets</h3>
              <div className="mt-3 flex flex-wrap gap-2">
                {blocksData.presets.map((preset) => (
                  <span
                    key={preset.id}
                    className="rounded-full border border-border bg-surface px-3 py-1 text-xs font-semibold text-ink"
                  >
                    {preset.id.replace(/_/g, " ")} · {preset.count} blocks
                  </span>
                ))}
              </div>
            </div>
          ) : null}
          <div className="grid gap-3 tablet:grid-cols-2">
            {(blocksData?.blocks || []).map((b, i) => (
              <div
                key={b.id || i}
                className="p-4 rounded-surface border border-border bg-highlight/20 flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-ink text-sm">{b.name || b.id}</span>
                    <span className="text-xs uppercase px-2 py-0.5 rounded bg-secondary/10 text-secondary font-mono">
                      {b.state || "module"}
                    </span>
                  </div>
                  <p className="text-xs text-ink-muted mt-2">
                    {b.notes || b.description || `Configurable institutional block: ${b.id}`}
                  </p>
                </div>
                <div className="mt-3 flex items-center justify-between text-xs font-semibold">
                  <span className="text-success flex items-center gap-1">
                    <CheckCircle2 size={14} /> {b.track || "Available"}
                  </span>
                  {b.queue != null && <span className="text-ink-muted">Queue #{b.queue}</span>}
                </div>
              </div>
            ))}
          </div>
          {!blocksLoading && blocksData && blocksData.blocks.length === 0 && (
            <p className="text-sm text-ink-muted">No Lego blocks are configured.</p>
          )}
        </section>
      )}

      {activeTab === "platforms" && (
        <section
          aria-labelledby="platforms-dir"
          className="rounded-surface border border-border bg-surface p-6 shadow-sm"
        >
          <h2 id="platforms-dir" className="font-heading text-xl font-bold text-ink mb-4">
            Registered LTI 1.3 LMS Platforms
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-ink">
              <thead className="border-b border-border bg-highlight/50 text-xs uppercase tracking-wider text-ink-muted">
                <tr>
                  <th className="p-3">Platform Issuer</th>
                  <th className="p-3">Client ID</th>
                  <th className="p-3">Target Tenant</th>
                  <th className="p-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {platforms.map((p) => (
                  <tr key={p.id} className="hover:bg-highlight/30 transition-colors">
                    <td className="p-3 font-mono text-xs">{p.issuer}</td>
                    <td className="p-3 font-mono text-xs">{p.client_id}</td>
                    <td className="p-3 font-semibold">{p.tenant_id}</td>
                    <td className="p-3">
                      <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold bg-success/10 text-success uppercase">
                        Registered
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* Provision Tenant Modal */}
      <Dialog open={createTenantOpen} onOpenChange={setCreateTenantOpen}>
        <DialogContent className="max-w-md bg-surface p-6 rounded-surface border border-border">
          <DialogHeader>
            <DialogTitle className="font-heading text-lg font-bold text-ink">
              Provision New Tenant Realm
            </DialogTitle>
            <DialogDescription className="text-xs text-ink-muted">
              Create an isolated tenant namespace with custom feature block composition and LMS
              binding.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={handleCreateTenant} className="mt-4 space-y-3">
            <div>
              <label className="block text-xs font-semibold text-ink">Tenant Full Name</label>
              <input
                type="text"
                required
                placeholder="e.g. Apex Polytechnic Institute"
                value={tenantName}
                onChange={(e) => setTenantName(e.target.value)}
                className="mt-1 w-full rounded border-control p-2 text-xs text-ink bg-surface"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-ink">
                Unique Slug (URL Namespace)
              </label>
              <input
                type="text"
                required
                placeholder="e.g. apex-poly"
                value={tenantSlug}
                onChange={(e) => setTenantSlug(e.target.value)}
                className="mt-1 w-full rounded border-control p-2 text-xs text-ink bg-surface font-mono"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-ink">Market Segment</label>
              <select
                value={tenantSegment}
                onChange={(e) => setTenantSegment(e.target.value)}
                className="mt-1 w-full rounded border-control p-2 text-xs text-ink bg-surface"
              >
                <option value="school">School / ITI / Polytechnic</option>
                <option value="corporate">Corporate Workforce Academy</option>
                <option value="government">Government Training Institution</option>
              </select>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setCreateTenantOpen(false)}
                className="btn-secondary text-xs"
              >
                Cancel
              </button>
              <button type="submit" disabled={creatingTenant} className="btn-primary text-xs">
                {creatingTenant ? "Provisioning..." : "Create Tenant Realm"}
              </button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* Complete legacy sales workflow, implemented in the React console. */}
      <Dialog
        open={Boolean(configTenant)}
        onOpenChange={(open) => {
          if (!open) setConfigTenant(null);
        }}
      >
        <DialogContent className="max-w-3xl bg-surface p-6 rounded-surface border border-border max-h-[88vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle className="font-heading text-lg font-bold text-ink">
              Configure and sell Lego pack
            </DialogTitle>
            <DialogDescription className="text-xs text-ink-muted">
              Rename the client, select a preset or individual blocks, then apply the pack.
            </DialogDescription>
          </DialogHeader>

          {packMessage && <StatusBanner variant="success">{packMessage}</StatusBanner>}
          {packError && <StatusBanner variant="error">{packError}</StatusBanner>}
          {blocksError && <StatusBanner variant="error">{blocksError}</StatusBanner>}

          <div className="grid gap-4 tablet:grid-cols-2">
            <div>
              <label className="block text-xs font-semibold text-ink">Client display name</label>
              <input
                value={configName}
                onChange={(event) => setConfigName(event.target.value)}
                className="mt-1 w-full rounded border-control bg-surface p-2 text-sm text-ink"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-ink">Market segment</label>
              <select
                value={configSegment}
                onChange={(event) => setConfigSegment(event.target.value)}
                className="mt-1 w-full rounded border-control bg-surface p-2 text-sm text-ink"
              >
                <option value="school">School / ITI / Polytechnic</option>
                <option value="corporate">Corporate Workforce Academy</option>
                <option value="government">Government Training Institution</option>
              </select>
            </div>
          </div>

          <section aria-labelledby="pack-presets" className="space-y-2">
            <h3 id="pack-presets" className="text-sm font-bold text-ink">
              Pack presets
            </h3>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => setActivePreset(null)}
                className={`rounded-full border px-3 py-1 text-xs font-semibold ${
                  activePreset === null
                    ? "border-secondary bg-secondary-container text-secondary"
                    : "border-border bg-surface text-ink"
                }`}
              >
                Custom
              </button>
              {(blocksData?.presets || []).map((preset) => (
                <button
                  type="button"
                  key={preset.id}
                  onClick={() => selectPreset(preset)}
                  className={`rounded-full border px-3 py-1 text-xs font-semibold ${
                    activePreset === preset.id
                      ? "border-secondary bg-secondary-container text-secondary"
                      : "border-border bg-surface text-ink"
                  }`}
                >
                  {preset.id.replace(/_/g, " ")} ({preset.count})
                </button>
              ))}
            </div>
          </section>

          <section aria-labelledby="pack-blocks" className="space-y-2">
            <div className="flex items-center justify-between">
              <h3 id="pack-blocks" className="text-sm font-bold text-ink">
                Blocks ({selectedBlocks.length} selected)
              </h3>
              {blocksLoading && <span className="text-xs text-ink-muted">Loading catalog…</span>}
            </div>
            <div className="grid gap-2 tablet:grid-cols-2">
              {(blocksData?.blocks || []).map((block) => {
                const checked = selectedBlocks.includes(block.id);
                const available = block.state === "live" || block.state === "thin";
                return (
                  <label
                    key={block.id}
                    className={`flex cursor-pointer gap-3 rounded-surface border p-3 ${
                      checked ? "border-secondary bg-secondary-container/30" : "border-border"
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() => toggleBlock(block.id)}
                      className="mt-1"
                    />
                    <span className="min-w-0">
                      <span className="flex items-center gap-2 text-sm font-semibold text-ink">
                        {block.name}
                        <span className="rounded-full bg-highlight px-2 py-0.5 text-[10px] uppercase text-ink-muted">
                          {block.state || "module"}
                        </span>
                      </span>
                      <span className="mt-1 block text-xs text-ink-muted">
                        {block.notes || block.description || block.id}
                      </span>
                      {!available && (
                        <span className="mt-1 block text-xs font-semibold text-warning">
                          Recorded on the deal; does not unlock product UI yet.
                        </span>
                      )}
                    </span>
                  </label>
                );
              })}
            </div>
          </section>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border pt-4">
            <p className="text-xs text-ink-muted">
              {selectedBlocks.length} block{selectedBlocks.length === 1 ? "" : "s"} will be applied
              to {configTenant?.slug}.
            </p>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setConfigTenant(null)}
                className="btn-secondary text-xs"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={saveTenantPack}
                disabled={savingPack || !configName.trim() || blocksLoading}
                className="btn-primary text-xs"
              >
                {savingPack ? "Applying pack…" : "Apply this pack"}
              </button>
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
