import { useEffect, useId, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { XCircle } from "lucide-react";
import { t } from "@/i18n";
import { PageHeading } from "@/components/shared/PageHeading";
import { EmptyState } from "@/components/shared/EmptyState";
import { StatusBanner } from "@/components/shared/StatusBanner";
import { ErrorAlert } from "@/components/shared/ErrorAlert";
import { LoadingSkeleton } from "@/components/shared/LoadingSkeleton";
import { coachShortcuts } from "@/data/coach";
import { mockState } from "@/data/mockState";
import { api } from "@/lib/api";
import { seedFallbackEnabled } from "@/lib/seedFallback";

// TC-13 Coach shortcuts. Max 6; no per-learner targeting or scheduling.
export const Route = createFileRoute("/_shell/teacher/coach/shortcuts")({
  head: () => ({
    meta: [
      { title: t("TC-13.title") + t("app.titleSuffix") },
      { name: "description", content: t("TC-13.lead") },
      { property: "og:title", content: t("TC-13.title") + t("app.titleSuffix") },
      { property: "og:description", content: t("TC-13.lead") },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: Page,
});

const s = (k: string, v?: Record<string, string | number>) => t(`TC-13.${k}`, v);
const MAX = 6;
const input = "mt-2 min-h-11 w-full rounded-surface bg-surface px-3 text-ink border-control";
interface Chip {
  id: string;
  label: string;
  prompt: string;
}

function Err({ id, text }: { id: string; text: string }) {
  return (
    <p id={id} className="mt-2 flex items-center gap-2 text-error">
      <XCircle aria-hidden size={18} className="shrink-0" />
      {text}
    </p>
  );
}

function Page() {
  const id = useId();
  const [chips, setChips] = useState<Chip[]>([]);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState<string | null>(null);
  const [showErrors, setShowErrors] = useState(false);
  const [msg, setMsg] = useState<null | "limit" | "saved">(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [next, setNext] = useState(1);

  useEffect(() => {
    let active = true;
    api
      .get<{ shortcuts?: Chip[] }>("/api/v1/app/coach/shortcuts")
      .then((res) => {
        if (!active) return;
        const list = Array.isArray(res?.shortcuts) ? res.shortcuts : [];
        if (list.length > 0) {
          setChips(
            list.slice(0, MAX).map((c, i) => ({
              id: String(c.id || `chip-${i}`),
              label: String(c.label || ""),
              prompt: String(c.prompt || ""),
            })),
          );
        } else if (seedFallbackEnabled() && mockState.teacher.shortcuts !== "empty") {
          setChips(coachShortcuts);
        } else {
          setChips([]);
        }
      })
      .catch((err: any) => {
        if (!active) return;
        if (seedFallbackEnabled() && mockState.teacher.shortcuts !== "empty") {
          setChips(coachShortcuts);
        } else {
          setChips([]);
          setErrorMsg(err?.message || "Failed to load coach shortcuts.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const update = (cid: string, patch: Partial<Chip>) => {
    setChips(chips.map((c) => (c.id === cid ? { ...c, ...patch } : c)));
    setMsg(null);
    setErrorMsg(null);
  };
  const add = () => {
    if (chips.length >= MAX) {
      setMsg("limit");
      return;
    }
    const cid = `new-${next}`;
    setNext(next + 1);
    setChips([...chips, { id: cid, label: "", prompt: "" }]);
    setEditing(cid);
    setMsg(null);
  };
  const save = async () => {
    const bad = chips.find((c) => !c.label.trim() || !c.prompt.trim());
    if (bad) {
      setShowErrors(true);
      setEditing(bad.id);
      setTimeout(
        () => document.getElementById(`${id}-${bad.id}-${bad.label.trim() ? "p" : "l"}`)?.focus(),
        0,
      );
      return;
    }
    setShowErrors(false);
    setEditing(null);
    setSaving(true);
    setErrorMsg(null);
    try {
      const res = await api.put<{ shortcuts?: Chip[] }>("/api/v1/app/coach/shortcuts", {
        items: chips.map((c) => ({ label: c.label.trim(), prompt: c.prompt.trim() })),
      });
      const list = Array.isArray(res?.shortcuts) ? res.shortcuts : chips;
      setChips(
        list.slice(0, MAX).map((c, i) => ({
          id: String(c.id || `chip-${i}`),
          label: String(c.label || ""),
          prompt: String(c.prompt || ""),
        })),
      );
      setMsg("saved");
    } catch (err: any) {
      if (seedFallbackEnabled()) {
        setMsg("saved");
      } else {
        setErrorMsg(err?.message || "Failed to save coach shortcuts.");
      }
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="mx-auto w-full max-w-reading px-4 py-8">
        <LoadingSkeleton count={4} />
      </div>
    );
  }

  return (
    <div className="mx-auto w-full max-w-reading space-y-6 px-4 py-8">
      <div>
        <PageHeading text={s("title")} />
        <p className="mt-2 text-ink">{s("helper")}</p>
      </div>
      <p className="text-ink-muted" aria-live="polite">
        {s("counter", { n: chips.length })}
      </p>

      {chips.length === 0 ? (
        <EmptyState title={s("empty")} help="" />
      ) : (
        <ul className="space-y-3">
          {chips.map((c) => {
            const lErr = showErrors && !c.label.trim();
            const pErr = showErrors && !c.prompt.trim();
            return (
              <li key={c.id} className="rounded-surface border border-border bg-surface p-4">
                {editing === c.id ? (
                  <div className="space-y-3">
                    <div>
                      <label htmlFor={`${id}-${c.id}-l`} className="block font-semibold text-ink">
                        {s("label")}
                      </label>
                      <input
                        id={`${id}-${c.id}-l`}
                        value={c.label}
                        onChange={(e) => update(c.id, { label: e.target.value })}
                        aria-invalid={lErr || undefined}
                        aria-describedby={lErr ? `${id}-${c.id}-le` : undefined}
                        className={`${input} ${lErr ? "border-error" : ""}`}
                      />
                      {lErr && <Err id={`${id}-${c.id}-le`} text={s("labelError")} />}
                    </div>
                    <div>
                      <label htmlFor={`${id}-${c.id}-p`} className="block font-semibold text-ink">
                        {s("prompt")}
                      </label>
                      <textarea
                        id={`${id}-${c.id}-p`}
                        rows={3}
                        value={c.prompt}
                        onChange={(e) => update(c.id, { prompt: e.target.value })}
                        aria-invalid={pErr || undefined}
                        aria-describedby={pErr ? `${id}-${c.id}-pe` : undefined}
                        className={`${input} py-2 ${pErr ? "border-error" : ""}`}
                      />
                      {pErr && <Err id={`${id}-${c.id}-pe`} text={s("promptError")} />}
                    </div>
                    <button type="button" className="btn-secondary" onClick={() => setEditing(null)}>
                      {s("done")}
                    </button>
                  </div>
                ) : (
                  <dl className="space-y-1 text-ink">
                    <div>
                      <dt className="text-sm font-semibold text-ink-muted">{s("label")}</dt>
                      <dd>{c.label || "—"}</dd>
                    </div>
                    <div>
                      <dt className="text-sm font-semibold text-ink-muted">{s("prompt")}</dt>
                      <dd>{c.prompt || "—"}</dd>
                    </div>
                  </dl>
                )}
                {editing !== c.id && (
                  <div className="mt-3 flex flex-wrap gap-2">
                    <button
                      type="button"
                      className="btn-secondary"
                      aria-label={`${s("edit")}: ${c.label}`}
                      onClick={() => setEditing(c.id)}
                    >
                      {s("edit")}
                    </button>
                    <button
                      type="button"
                      className="btn-secondary"
                      aria-label={`${s("remove")}: ${c.label}`}
                      onClick={() => {
                        setChips(chips.filter((x) => x.id !== c.id));
                        setMsg(null);
                      }}
                    >
                      {s("remove")}
                    </button>
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}

      {showErrors && <StatusBanner variant="error">{s("fixErrors")}</StatusBanner>}
      {msg === "limit" && <StatusBanner variant="warning">{s("limit")}</StatusBanner>}
      {msg === "saved" && <StatusBanner variant="success">{s("saved")}</StatusBanner>}
      {errorMsg && <ErrorAlert message={errorMsg} />}

      <div className="flex flex-col gap-2 tablet:flex-row">
        <button type="button" className="btn-secondary" onClick={add}>
          {s("add")}
        </button>
        <button type="button" className="btn-primary" onClick={save} disabled={saving}>
          {saving ? "Saving…" : s("save")}
        </button>
      </div>
    </div>
  );
}
