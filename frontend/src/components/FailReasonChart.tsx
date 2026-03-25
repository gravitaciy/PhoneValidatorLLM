import Highcharts from "highcharts";
import { HighchartsReact } from "highcharts-react-official";

import type { ReasonDistributionResponse } from "../types";

interface Props {
  data: ReasonDistributionResponse;
}

export default function FailReasonChart({ data }: Props) {
  if (data.items.length === 0) {
    return (
      <div className="flex h-64 items-center justify-center text-slate-400">
        No failure reasons recorded yet
      </div>
    );
  }

  const sorted = [...data.items].sort((a, b) => b.total - a.total);

  const options: Highcharts.Options = {
    chart: {
      type: "bar",
      height: Math.max(220, sorted.length * 55 + 60),
      style: { fontFamily: "inherit" },
    },
    title: { text: undefined },
    xAxis: {
      categories: sorted.map((i) => i.description),
      labels: { style: { fontSize: "12px" } },
    },
    yAxis: {
      title: { text: "Count" },
      min: 0,
      allowDecimals: false,
      gridLineColor: "#f1f5f9",
    },
    tooltip: {
      pointFormat: "<b>{point.y}</b> ({point.custom.pct}%)",
    },
    plotOptions: {
      bar: {
        borderRadius: 4,
        color: "#ef4444",
        dataLabels: {
          enabled: true,
          format: "{y} ({point.custom.pct}%)",
          style: { fontSize: "11px", fontWeight: "400" },
        },
      },
    },
    series: [
      {
        type: "bar",
        name: "Failures",
        data: sorted.map((item) => ({
          y: item.total,
          custom: { pct: item.percentage },
        })),
        showInLegend: false,
      },
    ],
    credits: { enabled: false },
  };

  return <HighchartsReact highcharts={Highcharts} options={options} />;
}
