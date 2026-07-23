import type { ReactNode } from "react";

interface DataStateProps {
  loading?: boolean;
  error?: string | null;
  empty?: boolean;
  emptyMessage?: string;
  children: ReactNode;
}

export function DataState({
  loading = false,
  error,
  empty = false,
  emptyMessage = "No records found.",
  children,
}: DataStateProps) {
  if (loading) {
    return <div className="state-panel">Loading latest SEPTR data...</div>;
  }

  if (error) {
    return <div className="state-panel error">Unable to load data: {error}</div>;
  }

  if (empty) {
    return <div className="state-panel">{emptyMessage}</div>;
  }

  return <>{children}</>;
}
