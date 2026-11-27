// Форматирование чисел по-русски: 1 234 567,89
const nf0 = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 0 });
const nf1 = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 1 });
const nf2 = new Intl.NumberFormat("ru-RU", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const nf4 = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 4 });

export const fmtInt = (v: any) => (v === null || v === undefined || v === "" ? "" : Math.abs(v) >= 1000 || Number.isInteger(v) ? nf0.format(v) : nf1.format(v));
export const fmtDec = (v: any) => (v === null || v === undefined || v === "" ? "" : nf2.format(v));
export const fmtPct = (v: any) => (v === null || v === undefined || v === "" ? "" : nf4.format(v * 100) + "%");
export const fmtMoney = (v: any) => (v === null || v === undefined ? "—" : nf0.format(v) + " ₽");
export const fmtNum = (v: any) => (v === null || v === undefined || v === "" ? "" : nf4.format(v));
export const fmtDate = (v: string | null | undefined) => (v ? v.split("-").reverse().join(".") : "—");

// Разбор ввода пользователя: «1 234,5» → 1234.5; пусто → null
export function parseNum(v: any): number | null {
  if (v === null || v === undefined) return null;
  if (typeof v === "number") return v;
  const s = String(v).replace(/\s/g, "").replace(",", ".").replace("%", "");
  if (s === "") return null;
  const n = Number(s);
  return Number.isFinite(n) ? n : null;
}
