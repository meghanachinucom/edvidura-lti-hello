import type { ReactNode } from "react";
import { EmptyState } from "@/components/shared/EmptyState";
import { ErrorAlert } from "@/components/shared/ErrorAlert";
import { LoadingSkeleton } from "@/components/shared/LoadingSkeleton";

/**
 * Standard loading → error → empty → content triad for list screens.
 */
export function ListPageBody({
  loading,
  error,
  empty,
  emptyTitle = "Nothing here yet",
  emptyHelp = "When data is available it will show up here.",
  emptyAction,
  onRetry,
  skeletonCount = 5,
  children,
}: {
  loading: boolean;
  error?: string | null;
  empty: boolean;
  emptyTitle?: string;
  emptyHelp?: string;
  emptyAction?: ReactNode;
  onRetry?: () => void;
  skeletonCount?: number;
  children: ReactNode;
}) {
  if (loading) {
    return <LoadingSkeleton count={skeletonCount} />;
  }
  if (error) {
    return onRetry ? (
      <ErrorAlert message={error} onRetry={onRetry} />
    ) : (
      <ErrorAlert message={error} />
    );
  }
  if (empty) {
    return (
      <EmptyState title={emptyTitle} help={emptyHelp} action={emptyAction} />
    );
  }
  return <>{children}</>;
}
