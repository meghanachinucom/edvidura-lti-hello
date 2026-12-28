import { useState, type FormEvent } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { t } from "@/i18n";
import { PageHeading } from "@/components/shared/PageHeading";
import { ErrorAlert } from "@/components/shared/ErrorAlert";
import { api, ApiError } from "@/lib/api";

// OP-01 Owner login. Posts to the operator API so the SPA route is not a self-redirect.
export const Route = createFileRoute("/ops/login")({
  head: () => ({
    meta: [
      { title: t("OP.loginTitle") + t("app.titleSuffix") },
      { name: "description", content: t("OP.loginLead") },
      { property: "og:title", content: t("OP.loginTitle") + t("app.titleSuffix") },
      { property: "og:description", content: t("OP.loginLead") },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
      { name: "robots", content: "noindex" },
    ],
  }),
  component: Page,
});

function Page() {
  const [adminKey, setAdminKey] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (!adminKey.trim()) {
      setError("Enter the operator key.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await api.post("/api/v1/ops/login", { admin_key: adminKey });
      window.location.assign("/ops/dashboard");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Sign-in failed. Try again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex justify-center px-6 py-16">
      <form
        onSubmit={onSubmit}
        className="w-full max-w-md space-y-5 rounded-surface border border-border bg-surface p-6"
      >
        <PageHeading text={t("OP.loginTitle")} />
        <p className="text-sm text-ink-muted">{t("OP.loginLead")}</p>
        <div>
          <label htmlFor="ops-admin-key" className="block text-sm font-semibold text-ink">
            Operator key
          </label>
          <input
            id="ops-admin-key"
            type="password"
            autoComplete="current-password"
            value={adminKey}
            onChange={(e) => setAdminKey(e.target.value)}
            className="mt-2 min-h-11 w-full rounded-control border border-border bg-surface px-3 text-ink"
          />
        </div>
        {error && <ErrorAlert message={error} />}
        <button type="submit" disabled={busy} className="btn-primary w-full">
          {busy ? "Signing in…" : "Sign in"}
        </button>
      </form>
    </div>
  );
}
