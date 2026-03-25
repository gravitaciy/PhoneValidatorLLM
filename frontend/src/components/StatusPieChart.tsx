import Highcharts from "highcharts";
import { HighchartsReact } from "highcharts-react-official";

import type { DistributionResponse } from "../types";

const STATUS_COLORS: Record<string, string> = {
  success: "#22c55e",
  failed: "#ef4444",
  error: "#f97316",
};

interface Props {
  data: DistributionResponse;
}

export default function StatusPieChart({ data }: Props) {
  if (data.items.length === 0) {
    return (
      <div className="flex h-64 items-center justify-center text-slate-400">
        No data available yet
      </div>
    );
  }

  const options: Highcharts.Options = {
    chart: {
      type: "pie",
      height: 280,
      style: { fontFamily: "inherit" },
    },
    title: { text: undefined },
    tooltip: {
      pointFormat: "<b>{point.y}</b> ({point.percentage:.1f}%)",
    },
    plotOptions: {
      pie: {
        innerSize: "55%",
        dataLabels: {
          enabled: true,
          format: "{point.name}: {point.percentage:.1f}%",
          style: { fontSize: "12px", fontWeight: "400" },
        },
      },
    },
    series: [
      {
        type: "pie",
        name: "Status",
        data: data.items.map((item) => ({
          name: item.label.charAt(0).toUpperCase() + item.label.slice(1),
          y: item.total,
          color: STATUS_COLORS[item.label] ?? "#94a3b8",
        })),
      },
    ],
    credits: { enabled: false },
  };

  return <HighchartsReact highcharts={Highcharts} options={options} />;
}
