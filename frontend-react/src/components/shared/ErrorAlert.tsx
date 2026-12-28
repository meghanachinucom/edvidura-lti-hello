import { XCircle } from "lucide-react";
import { t } from "@/i18n";

/** Plain message only. Never error codes, stack traces or JSON. */
export function ErrorAlert({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div
      role="alert"
      className="flex flex-col gap-3 rounded-surface border border-rose-200 bg-rose-50 p-4 text-ink tablet:flex-row tablet:items-center"
    >
      <p className="flex min-w-0 flex-1 items-start gap-3.5">
        <XCircle aria-hidden size={22} strokeWidth={1.75} className="mt-px shrink-0 text-error" />
        <span>
          <span className="sr-only">{t("shared.status.error")}: </span>
          {message}
        </span>
      </p>
      {onRetry && (
        <button type="button" onClick={onRetry} className="btn-secondary shrink-0">
          {t("shared.error.tryAgain")}
        </button>
      )}
    </div>
  );
}
