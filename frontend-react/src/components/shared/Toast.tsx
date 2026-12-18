import { useEffect, useRef, useState } from "react";
import { X } from "lucide-react";
import { t } from "@/i18n";

/** Auto-dismisses after 3 s; pauses while hovered or focused. */
export function Toast({
  message,
  onDismiss,
  duration = 3000,
}: {
  message: string;
  onDismiss: () => void;
  duration?: number;
}) {
  const [paused, setPaused] = useState(false);
  const remaining = useRef(duration);
  const started = useRef(0);
  useEffect(() => {
    if (paused) return;
    started.current = Date.now();
    const id = setTimeout(onDismiss, remaining.current);
    return () => {
      clearTimeout(id);
      remaining.current -= Date.now() - started.current;
    };
  }, [paused, onDismiss]);
  return (
    <div
      role="status"
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      onFocus={() => setPaused(true)}
      onBlur={() => setPaused(false)}
      className="toast-enter fixed bottom-20 right-4 z-50 flex max-w-md items-center gap-3 rounded-surface bg-teal-950 p-3 text-white shadow-raised tablet:bottom-6"
    >
      <p className="min-w-0 flex-1">{message}</p>
      <button
        type="button"
        onClick={onDismiss}
        aria-label={t("shared.toast.dismiss")}
        className="icon-btn shrink-0 border-white/20 bg-transparent text-white"
      >
        <X aria-hidden size={18} />
      </button>
    </div>
  );
}
