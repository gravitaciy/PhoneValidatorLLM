export interface DailyCount {
  date: string;
  count: number;
}

export interface LeadsOverTimeResponse {
  total: number;
  daily: DailyCount[];
}

export interface DistributionItem {
  label: string;
  total: number;
  percentage: number;
}

export interface DistributionResponse {
  items: DistributionItem[];
}

export interface ReasonDistributionItem {
  reason_id: number;
  description: string;
  total: number;
  percentage: number;
}

export interface ReasonDistributionResponse {
  items: ReasonDistributionItem[];
}

export interface DashboardData {
  leadsOverTime: LeadsOverTimeResponse | null;
  statusDistribution: DistributionResponse | null;
  successStageDistribution: DistributionResponse | null;
  failStageDistribution: DistributionResponse | null;
  failReasonDistribution: ReasonDistributionResponse | null;
}
