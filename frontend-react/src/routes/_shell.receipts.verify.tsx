import { useId, useState, useEffect } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { AlertTriangle, CheckCircle2, XCircle } from "lucide-react";
import { t } from "@/i18n";
import { PageHeading } from "@/components/shared/PageHeading";
import { formatIST } from "@/lib/time";
import { verifyReceipt, type VerifyOutcome } from "@/lib/receiptVerify";

// SH-04 Receipt verify.
export const Route = createFileRoute("/_shell/receipts/verify")({
  head: () => ({
    meta: [
      { title: t("SH-04.title") + t("app.titleSuffix") },
      { name: "description", content: t("SH-04.lead") },
      { property: "og:title", content: t("SH-04.title") + t("app.titleSuffix") },
      { property: "og:description", content: t("SH-04.lead") },
    ],
  }),
  component: ReceiptVerify,
});

const s = (k: string) => t(`SH-04.${k}`);

type Outcome = { kind: "idle" } | { kind: "checking" } | VerifyOutcome;

function ReceiptVerify() {
  const id = useId();
  const [text, setText] = useState("");
  const [emptyError, setEmptyError] = useState(false);
  const [outcome, setOutcome] = useState<Outcome>({ kind: "idle" });

  const verifyCode = async (codeToVerify: string) => {
    const trimmed = codeToVerify.trim();
    if (!trimmed) {
      setEmptyError(true);
      setOutcome({ kind: "idle" });
      return;
    }
    setEmptyError(false);
    setOutcome({ kind: "checking" });
    setOutcome(await verifyReceipt(trimmed));
  };

  useEffect(() => {
    if (typeof window !== "undefined") {
      const sp = new URLSearchParams(window.location.search);
      const paramId = sp.get("id") || sp.get("cid");
      if (paramId) {
        setText(paramId);
        verifyCode(paramId);
      }
    }
  }, []);

  const verify = () => {
    verifyCode(text);
  };

  const checking = outcome.kind === "checking";

  return (
    <div className="mx-auto w-full max-w-2xl px-4 py-8">
      <div className="rounded-surface border border-border bg-surface p-5 tablet:p-6">
        <PageHeading text={s("title")} />
        <p className="mt-2 text-ink-muted">{s("lead")}</p>

        <form
          className="mt-6"
          onSubmit={(e) => {
            e.preventDefault();
            verify();
          }}
          noValidate
        >
          <label htmlFor={`${id}-r`} className="block font-semibold text-ink">
            {s("label")}
          </label>
          <textarea
            id={`${id}-r`}
            rows={7}
            value={text}
            spellCheck={false}
            onChange={(e) => {
              setText(e.target.value);
              if (emptyError) setEmptyError(false);
            }}
            aria-invalid={emptyError || undefined}
            aria-describedby={emptyError ? `${id}-e` : undefined}
            className={`mt-2 w-full rounded-surface bg-surface p-3 font-mono text-ink border-control ${emptyError ? "border-error" : ""}`}
          />
          {emptyError && (
            <p id={`${id}-e`} role="alert" className="mt-2 flex items-center gap-2 text-error">
              <XCircle aria-hidden size={18} className="shrink-0" />
              {s("empty")}
            </p>
          )}
          <button
            type="submit"
            disabled={checking}
            className="btn-primary mt-4 disabled:opacity-60"
          >
            {checking ? s("checking") : s("verify")}
          </button>
        </form>

        <section aria-label={s("resultLabel")} aria-live="polite" className="mt-6">
          {checking && (
            <p role="status" className="text-ink-muted">
              {s("checking")}
            </p>
          )}
          {outcome.kind === "invalid" && (
            <p
              role="status"
              className="flex items-center gap-2 text-[18px] font-semibold text-error"
            >
              <XCircle aria-hidden className="shrink-0" />
              {s("invalid")}
            </p>
          )}
          {outcome.kind === "unavailable" && (
            <p role="status" className="flex items-center gap-2 text-[18px] font-semibold text-ink">
              <AlertTriangle aria-hidden className="shrink-0" />
              {s("unavailable")}
            </p>
          )}
          {outcome.kind === "valid" && (
            <div role="status">
              <p className="flex items-center gap-2 text-[18px] font-semibold text-success">
                <CheckCircle2 aria-hidden className="shrink-0" />
                {s("valid")}
              </p>
              <dl className="mt-4 grid gap-x-6 gap-y-2 tablet:grid-cols-[auto_minmax(0,1fr)]">
                <dt className="font-semibold text-ink-muted">{s("learner")}</dt>
                <dd className="text-ink">{outcome.receipt.learnerName || s("notProvided")}</dd>
                <dt className="font-semibold text-ink-muted">{s("quiz")}</dt>
                <dd className="text-ink">{outcome.receipt.title || s("notProvided")}</dd>
                <dt className="font-semibold text-ink-muted">{s("issued")}</dt>
                <dd className="text-ink">
                  {outcome.receipt.issuedAt
                    ? formatIST(outcome.receipt.issuedAt)
                    : s("notProvided")}
                </dd>
                {outcome.receipt.issuer && (
                  <>
                    <dt className="font-semibold text-ink-muted">{s("issuer")}</dt>
                    <dd className="text-ink">{outcome.receipt.issuer}</dd>
                  </>
                )}
                {outcome.receipt.score !== undefined && (
                  <>
                    <dt className="font-semibold text-ink-muted">{s("score")}</dt>
                    <dd className="text-ink">
                      {t("shared.scoreOf", { n: outcome.receipt.score, outOf: 5 })}
                    </dd>
                  </>
                )}
              </dl>
              {outcome.receipt.moodleStatus && (
                <p className="mt-3 text-ink">
                  {t(`shared.moodleStatus.${outcome.receipt.moodleStatus}`)}
                </p>
              )}
              {outcome.receipt.demo && <p className="mt-3 text-ink-muted">{s("demoSample")}</p>}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
