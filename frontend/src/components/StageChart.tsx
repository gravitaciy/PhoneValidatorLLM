import Highcharts from "highcharts";
import { HighchartsReact } from "highcharts-react-official";

import type { DistributionResponse } from "../types";

const STAGE_LABELS: Record<string, string> = {
  pre_deterministic: "Pre-Deterministic",
  deterministic: "Deterministic",
  llm: "LLM",
  post_llm: "Post-LLM",
};

const PALETTE = ["#8b5cf6", "#3b82f6", "#06b6d4", "#14b8a6"];

interface Props {
  data: DistributionResponse;
  color?: string;
}

export default function StageChart({ data, color }: Props) {
  if (data.items.length === 0) {
    return (
      <div className="flex h-64 items-center justify-center text-slate-400">
        No data available yet
      </div>
    );
  }

  const options: Highcharts.Options = {
    chart: {
      type: "column",
      height: 280,
      style: { fontFamily: "inherit" },
    },
    title: { text: undefined },
    xAxis: {
      categories: data.items.map(
        (i) => STAGE_LABELS[i.label] ?? i.label,
      ),
      labels: { style: { fontSize: "11px" } },
    },
    yAxis: {
      title: { text: "Count" },
      min: 0,
      allowDecimals: false,
      gridLineColor: "#f1f5f9",
    },
    tooltip: { valueSuffix: " leads" },
    plotOptions: {
      column: {
        borderRadius: 4,
        dataLabels: { enabled: true, format: "{y}" },
      },
    },
    series: [
      {
        type: "column",
        name: "Leads",
        data: data.items.map((item, idx) => ({
          y: item.total,
          color: color ?? PALETTE[idx % PALETTE.length],
        })),
        showInLegend: false,
      },
    ],
    credits: { enabled: false },
  };

  return <HighchartsReact highcharts={Highcharts} options={options} />;
}
