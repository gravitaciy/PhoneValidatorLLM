import type {
  DistributionResponse,
  LeadsOverTimeResponse,
  ReasonDistributionResponse,
} from "./types";

async function fetchJson<T>(url: string): Promise<T> {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json() as Promise<T>;
}

export const api = {
  leadsOverTime: () =>
    fetchJson<LeadsOverTimeResponse>("/dashboard/leads-over-time"),
  statusDistribution: () =>
    fetchJson<DistributionResponse>("/dashboard/status-distribution"),
  successStageDistribution: () =>
    fetchJson<DistributionResponse>("/dashboard/success-stage-distribution"),
  failStageDistribution: () =>
    fetchJson<DistributionResponse>("/dashboard/fail-stage-distribution"),
  failReasonDistribution: () =>
    fetchJson<ReasonDistributionResponse>(
      "/dashboard/fail-reason-distribution",
    ),
};
