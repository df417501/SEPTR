interface StatusBadgeProps {
  status?: string | null;
}

const readable: Record<string, string> = {
  not_started: "Not started",
  in_progress: "In progress",
  verified: "Verified",
  needs_enrichment: "Needs enrichment",
  needs_review: "Needs review",
  failed: "Failed",
  queued: "Queued",
  sent: "Sent",
  replied: "Replied",
  bounced: "Bounced",
  do_not_contact: "Do not contact",
};

function normalize(status?: string | null) {
  return status ? status.replace(/[^a-z0-9]+/gi, "_").toLowerCase() : "unknown";
}

export function formatStatus(status?: string | null) {
  if (!status) {
    return "Unknown";
  }
  return readable[status] ?? status.replace(/_/g, " ").replace(/\b\w/g, (char) => char.toUpperCase());
}

export function StatusBadge({ status }: StatusBadgeProps) {
  return <span className={`status-badge status-${normalize(status)}`}>{formatStatus(status)}</span>;
}
