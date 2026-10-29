const MONEY = /^(\d+)(?:\.(\d{1,2}))?$/;

/** Деньги на клиенте — только целые минорные единицы (тийы). */
export function parseMoneyToMinor(value: string): number {
  const match = MONEY.exec(value);
  if (!match) throw new Error(`неверная денежная строка: ${value}`);

  const whole = Number(match[1]);
  const fraction = Number((match[2] ?? "").padEnd(2, "0"));
  return whole * 100 + fraction;
}

export function formatMinor(minor: number, currency: string): string {
  if (!Number.isInteger(minor) || minor < 0) {
    throw new Error("сумма должна быть неотрицательным целым числом минорных единиц");
  }
  const whole = Math.trunc(minor / 100);
  const fraction = String(minor % 100).padStart(2, "0");
  return `${whole}.${fraction} ${currency}`;
}
