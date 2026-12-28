import type { ReactNode } from "react";
import { Inbox } from "lucide-react";
import { IconTile } from "@/components/brand/IconTile";

export function EmptyState({
  title,
  help,
  action,
  headingLevel = 2,
}: {
  title: string;
  help: string;
  action?: ReactNode;
  headingLevel?: 2 | 3;
}) {
  const H = headingLevel === 2 ? "h2" : "h3";
  return (
    <div className="rounded-surface border border-border bg-surface p-8 text-center shadow-card">
      <IconTile tone="teal" size={48} className="mx-auto mb-4">
        <Inbox aria-hidden size={24} strokeWidth={1.75} />
      </IconTile>
      <H className="font-heading text-[18px] font-bold tracking-tight text-ink">{title}</H>
      {help && <p className="mx-auto mt-2 max-w-reading text-ink-muted">{help}</p>}
      {action && <div className="mt-5 flex justify-center">{action}</div>}
    </div>
  );
}
