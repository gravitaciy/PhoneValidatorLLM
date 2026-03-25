import type { ReactNode } from "react";

import FailReasonChart from "./components/FailReasonChart";
import KpiCards from "./components/KpiCards";
import LeadsOverTimeChart from "./components/LeadsOverTimeChart";
import Spinner from "./components/Spinner";
import StageChart from "./components/StageChart";
import StatusPieChart from "./components/StatusPieChart";
import { useDashboard } from "./hooks/useDashboard";

export default function App() {
  const { data, loading, error, refresh } = useDashboard();

  return (
    <div className="min-h-screen">
      <header className="bg-gradient-to-r from-indigo-600 to-indigo-500 px-6 py-5 text-white shadow-md">
        <div className="mx-auto flex max-w-7xl items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">
              Phone Validator
            </h1>
            <p className="text-sm text-indigo-200">Service Dashboard</p>
          </div>
          <button
            onClick={refresh}
            disabled={loading}
            className="rounded-lg bg-white/15 px-4 py-2 text-sm font-medium backdrop-blur transition hover:bg-white/25 disabled:opacity-50"
          >
            {loading ? "Loading\u2026" : "Refresh"}
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-7xl space-y-6 px-6 py-8">
        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            Failed to load data: {error}
          </div>
        )}

        {loading ? (
          <Spinner />
        ) : (
          <>
            <KpiCards data={data} />

            <Section title="Leads Over Time">
              {data.leadsOverTime && (
                <LeadsOverTimeChart data={data.leadsOverTime} />
              )}
            </Section>

            <div className="grid gap-6 lg:grid-cols-3">
              <Section title="Status Distribution">
                {data.statusDistribution && (
                  <StatusPieChart data={data.statusDistribution} />
                )}
              </Section>
              <Section title="Validated — by Stage">
                {data.successStageDistribution && (
                  <StageChart data={data.successStageDistribution} />
                )}
              </Section>
              <Section title="Failed — by Stage">
                {data.failStageDistribution && (
                  <StageChart
                    data={data.failStageDistribution}
                    color="#ef4444"
                  />
                )}
              </Section>
            </div>

            <Section title="Failure Reasons">
              {data.failReasonDistribution && (
                <FailReasonChart data={data.failReasonDistribution} />
              )}
            </Section>
          </>
        )}
      </main>
    </div>
  );
}

function Section({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <div className="rounded-xl bg-white p-5 shadow-sm">
      <h2 className="mb-4 text-base font-semibold text-slate-700">{title}</h2>
      {children}
    </div>
  );
}
