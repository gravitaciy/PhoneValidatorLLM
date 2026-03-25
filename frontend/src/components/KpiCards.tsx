import type { DashboardData } from "../types";

interface Props {
  data: DashboardData;
}

interface CardProps {
  title: string;
  value: string | number;
  accent: string;
  subtitle?: string;
}

function Card({ title, value, accent, subtitle }: CardProps) {
  return (
    <div className={`rounded-xl bg-white p-5 shadow-sm border-l-4 ${accent}`}>
      <p className="text-sm font-medium text-slate-500">{title}</p>
      <p className="mt-1 text-3xl font-bold tracking-tight">{value}</p>
      {subtitle && <p className="mt-1 text-xs text-slate-400">{subtitle}</p>}
    </div>
  );
}

export default function KpiCards({ data }: Props) {
  const total = data.leadsOverTime?.total ?? 0;
  const statusItems = data.statusDistribution?.items ?? [];
  const successCount =
    statusItems.find((i) => i.label === "success")?.total ?? 0;
  const failedCount =
    statusItems.find((i) => i.label === "failed")?.total ?? 0;
  const errorCount =
    statusItems.find((i) => i.label === "error")?.total ?? 0;
  const processedTotal = statusItems.reduce((sum, i) => sum + i.total, 0);
  const successRate =
    processedTotal > 0
      ? ((successCount / processedTotal) * 100).toFixed(1)
      : "—";

  return (
    <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
      <Card
        title="Total Leads"
        value={total.toLocaleString()}
        accent="border-indigo-500"
      />
      <Card
        title="Success Rate"
        value={successRate === "—" ? "—" : `${successRate}%`}
        accent="border-emerald-500"
        subtitle={`${successCount.toLocaleString()} validated`}
      />
      <Card
        title="Failed"
        value={failedCount.toLocaleString()}
        accent="border-red-500"
      />
      <Card
        title="Errors"
        value={errorCount.toLocaleString()}
        accent="border-amber-500"
      />
    </div>
  );
}
