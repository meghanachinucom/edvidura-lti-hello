import type { ReactNode } from "react";
import { AlertTriangle, CheckCircle2, Info, XCircle } from "lucide-react";
import { t } from "@/i18n";

type Variant = "info" | "success" | "warning" | "error";

/** Approved alert treatments: teal "guidance" wash, orange caution, green success, red error. */
const styles: Record<Variant, string> = {
  info: "border-teal-100 bg-gradient-to-br from-teal-50 to-surface",
  success: "border-emerald-200 bg-emerald-50",
  warning: "border-orange-100 bg-orange-50",
  error: "border-rose-200 bg-rose-50",
};
const iconColor: Record<Variant, string> = {
  info: "text-teal-600",
  success: "text-success",
  warning: "text-orange-600",
  error: "text-error",
};
const icons = { info: Info, success: CheckCircle2, warning: AlertTriangle, error: XCircle };

/** Never colour alone: always an icon plus words. */
export function StatusBanner({ variant, children }: { variant: Variant; children: ReactNode }) {
  const Icon = icons[variant];
  return (
    <div
      role={variant === "error" ? "alert" : "status"}
      className={`flex items-start gap-3.5 rounded-surface border p-4 text-ink ${styles[variant]}`}
    >
      <Icon
        aria-hidden
        size={22}
        strokeWidth={1.75}
        className={`mt-px shrink-0 ${iconColor[variant]}`}
      />
      <p className="min-w-0">
        <span className="sr-only">{t(`shared.status.${variant}`)}: </span>
        {children}
      </p>
    </div>
  );
}
