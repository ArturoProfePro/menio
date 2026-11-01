function pad(value: number): string {
  return String(value).padStart(2, "0");
}

export type DateRange = {
  dateFrom: string;
  dateTo: string;
};

/**
 * Текущий календарный месяц. Кабинет показывает данные за период,
 * а не за жёстко зашитый октябрь.
 */
export function currentMonthRange(now = new Date()): DateRange {
  const year = now.getFullYear();
  const month = now.getMonth();
  const lastDay = new Date(year, month + 1, 0).getDate();
  return {
    dateFrom: `${year}-${pad(month + 1)}-01`,
    dateTo: `${year}-${pad(month + 1)}-${pad(lastDay)}`,
  };
}

export function todayRange(now = new Date()): DateRange {
  const day = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
  return { dateFrom: day, dateTo: day };
}
