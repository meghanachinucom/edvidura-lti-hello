import { useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import { ArrowRight, RefreshCw } from "lucide-react";
import { PageHeading } from "@/components/shared/PageHeading";
import { StatusGem } from "@/components/shared/StatusGem";
import { StatusBanner } from "@/components/shared/StatusBanner";
import { DESIGN_PRESETS } from "@/lib/designSystem";
import { demoOnly } from "@/components/shared/DemoOnlyNotice";

export const Route = createFileRoute("/_shell/lti-integration")({ component: demoOnly(Page) });

const platforms = [
  {
    name: "Moodle · Main campus",
    client: "edvidura-riv-01",
    deployment: "DEP-RIV-001",
    endpoint: "https://moodle.riverside.edu/lti/launch",
    latency: "84 ms",
    services: ["NRPS roster", "AGS grade passback", "Deep Linking"],
  },
  {
    name: "Moodle · Skills institute",
    client: "edvidura-siti-01",
    deployment: "DEP-SITI-001",
    endpoint: "https://lms.skillsinstitute.edu/lti/launch",
    latency: "112 ms",
    services: ["NRPS roster", "AGS grade passback"],
  },
];

const rosterSections = [
  {
    name: "Circuit Crafters",
    members: 8,
    focus: "Domestic wiring",
    lastSync: "Roster membership synced via NRPS",
  },
  {
    name: "Voltage Voyagers",
    members: 6,
    focus: "Electrical safety",
    lastSync: "Roster membership synced via NRPS",
  },
  {
    name: "Current Collective",
    members: 7,
    focus: "Ohm’s law",
    lastSync: "Roster membership synced via NRPS",
  },
];

function Page() {
  const [tested, setTested] = useState<string[]>([]);
  const [syncNote, setSyncNote] = useState<string | null>(null);

  return (
    <div className={DESIGN_PRESETS.pageContainer}>
      <PageHeading
        text="LMS connections"
        context="LTI 1.3 Advantage platform bindings for roster sync (NRPS), grade services, and content launches."
      />

      {syncNote && <StatusBanner variant="info">{syncNote}</StatusBanner>}

      <div className="grid gap-4 tablet:grid-cols-2">
        {platforms.map((g) => (
          <article key={g.client} className={`${DESIGN_PRESETS.card} space-y-4 p-5`}>
            <header className="flex items-center justify-between gap-2 border-b border-border pb-2.5">
              <h2 className="font-heading text-lg font-bold text-ink">{g.name}</h2>
              <StatusGem tone="synced">Connected</StatusGem>
            </header>
            <span className="inline-flex rounded-control border border-border bg-page-bg px-2.5 py-1 text-xs text-ink">
              LTI 1.3 Advantage
            </span>
            <dl className="grid gap-3 text-sm">
              <div>
                <dt className="text-ink-muted">Client ID</dt>
                <dd className="break-all font-medium text-ink">{g.client}</dd>
              </div>
              <div>
                <dt className="text-ink-muted">Deployment ID</dt>
                <dd className="text-ink">{g.deployment}</dd>
              </div>
              <div>
                <dt className="text-ink-muted">Launch endpoint</dt>
                <dd className="break-all text-ink">{g.endpoint}</dd>
              </div>
              <div>
                <dt className="text-ink-muted">Advantage services</dt>
                <dd className="text-ink">{g.services.join(" · ")}</dd>
              </div>
              <div>
                <dt className="text-ink-muted">Last ping</dt>
                <dd className="text-ink">{g.latency}</dd>
              </div>
            </dl>
            <div className="flex flex-wrap gap-2 border-t border-border pt-3">
              <button
                type="button"
                className={DESIGN_PRESETS.btnSecondary}
                onClick={() => {
                  setTested([...tested, g.client]);
                  setSyncNote(`Connection check completed for ${g.name}.`);
                }}
              >
                {tested.includes(g.client) ? "Connection verified" : "Test connection"}
              </button>
              <button
                type="button"
                className={DESIGN_PRESETS.btnSecondary}
                onClick={() =>
                  setSyncNote(
                    `NRPS roster sync requested for ${g.name}. Check school activity for results.`,
                  )
                }
              >
                <span className="inline-flex items-center gap-1.5">
                  <RefreshCw size={14} aria-hidden />
                  Sync roster
                </span>
              </button>
              <Link
                to="/school-admin/activity"
                className={`${DESIGN_PRESETS.btnPrimary} inline-flex items-center gap-1.5 text-xs`}
              >
                <span>View sync activity</span>
                <ArrowRight size={13} aria-hidden />
              </Link>
            </div>
          </article>
        ))}
      </div>

      <section className={`${DESIGN_PRESETS.sectionCard} space-y-4`} aria-labelledby="nrps-groups">
        <header className="border-b border-border pb-2.5">
          <h2 id="nrps-groups" className="font-heading text-xl font-bold text-ink">
            Roster sections
          </h2>
          <p className="mt-1 text-sm text-ink-muted">
            Class groups mirrored from the LMS Names and Role Provisioning Service (NRPS).
          </p>
        </header>
        <div className="grid gap-3 tablet:grid-cols-3">
          {rosterSections.map((c) => (
            <article key={c.name} className={`${DESIGN_PRESETS.card} space-y-2 p-4`}>
              <h3 className="font-heading text-ink">{c.name}</h3>
              <p className="text-sm text-ink">{c.members} members</p>
              <p className="text-sm text-ink-muted">Focus: {c.focus}</p>
              <p className="text-xs text-ink-muted">{c.lastSync}</p>
            </article>
          ))}
        </div>
      </section>
    </div>
  );
}
