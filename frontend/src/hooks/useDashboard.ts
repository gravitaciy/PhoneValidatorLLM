import { useCallback, useEffect, useState } from "react";

import { api } from "../api";
import type { DashboardData } from "../types";

const EMPTY: DashboardData = {
  leadsOverTime: null,
  statusDistribution: null,
  successStageDistribution: null,
  failStageDistribution: null,
  failReasonDistribution: null,
};

export function useDashboard() {
  const [data, setData] = useState<DashboardData>(EMPTY);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [
        leadsOverTime,
        statusDistribution,
        successStageDistribution,
        failStageDistribution,
        failReasonDistribution,
      ] = await Promise.all([
        api.leadsOverTime(),
        api.statusDistribution(),
        api.successStageDistribution(),
        api.failStageDistribution(),
        api.failReasonDistribution(),
      ]);
      setData({
        leadsOverTime,
        statusDistribution,
        successStageDistribution,
        failStageDistribution,
        failReasonDistribution,
      });
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Failed to load dashboard data",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  return { data, loading, error, refresh: load };
}
