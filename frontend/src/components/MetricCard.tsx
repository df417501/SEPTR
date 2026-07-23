interface MetricCardProps {
  label: string;
  value: string | number;
  detail?: string;
  tone?: "teal" | "slate" | "amber" | "rose";
}

export function MetricCard({ label, value, detail, tone = "teal" }: MetricCardProps) {
  return (
    <article className={`metric-card tone-${tone}`}>
      <span>{label}</span>
      <strong>{value}</strong>
      {detail ? <small>{detail}</small> : null}
    </article>
  );
}
