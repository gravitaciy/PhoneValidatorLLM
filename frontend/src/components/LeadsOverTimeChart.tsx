import Highcharts from "highcharts";
import { HighchartsReact } from "highcharts-react-official";

import type { LeadsOverTimeResponse } from "../types";

interface Props {
  data: LeadsOverTimeResponse;
}

export default function LeadsOverTimeChart({ data }: Props) {
  if (data.daily.length === 0) {
    return (
      <div className="flex h-64 items-center justify-center text-slate-400">
        No data available yet
      </div>
    );
  }

  const options: Highcharts.Options = {
    chart: {
      type: "areaspline",
      height: 320,
      style: { fontFamily: "inherit" },
    },
    title: { text: undefined },
    xAxis: {
      categories: data.daily.map((d) => d.date),
      labels: { rotation: -45, style: { fontSize: "11px" } },
      tickmarkPlacement: "on",
    },
    yAxis: {
      title: { text: "Leads" },
      min: 0,
      allowDecimals: false,
      gridLineColor: "#f1f5f9",
    },
    tooltip: { valueSuffix: " leads" },
    plotOptions: {
      areaspline: {
        fillColor: {
          linearGradient: { x1: 0, y1: 0, x2: 0, y2: 1 },
          stops: [
            [0, "rgba(99,102,241,0.25)"],
            [1, "rgba(99,102,241,0.02)"],
          ],
        },
        marker: { radius: 3 },
        lineWidth: 2,
      },
    },
    series: [
      {
        type: "areaspline",
        name: "Leads",
        data: data.daily.map((d) => d.count),
        color: "#6366f1",
      },
    ],
    credits: { enabled: false },
    legend: { enabled: false },
  };

  return <HighchartsReact highcharts={Highcharts} options={options} />;
}
