export type TopItem = {
  name: string;
  quantity: number;
  revenue: string;
};

export type AnalyticsSummary = {
  orders: number;
  revenue: string;
  averageCheck: string;
  topItems: TopItem[];
};

export type AnalyticsFilter = {
  dateFrom: string;
  dateTo: string;
};

export interface AnalyticsApi {
  summary(filter: AnalyticsFilter): Promise<AnalyticsSummary>;
}

export function validateAnalyticsFilter(filter: AnalyticsFilter): string[] {
  const date = /^\d{4}-\d{2}-\d{2}$/;
  if (!date.test(filter.dateFrom) || !date.test(filter.dateTo)) {
    return ["Даты — в формате YYYY-MM-DD."];
  }
  if (filter.dateFrom > filter.dateTo) {
    return ["Дата начала позже даты конца."];
  }
  return [];
}

export function formatMoney(value: string, currency = "KZT"): string {
  return `${value} ${currency}`;
}
