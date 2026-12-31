export function money(ticker: string, value: number) {
  const digits = Math.abs(value) >= 1 ? { minimumFractionDigits: 2, maximumFractionDigits: 2 } : { maximumSignificantDigits: 4 };
  if (ticker.startsWith("^")) return value.toLocaleString("en-IN", digits); // index points
  if (/\.(NS|BO)$/.test(ticker)) return "₹" + value.toLocaleString("en-IN", digits);
  if (/-USD$/.test(ticker) || /^[A-Z]{1,5}$/.test(ticker)) return "$" + value.toLocaleString("en-US", digits);
  return value.toLocaleString("en-US", digits); // other exchanges: currency unknown
}

export const percent = (now: number, then: number) => {
  const change = (now / then - 1) * 100;
  return `${change > 0 ? "+" : change < 0 ? "−" : ""}${Math.abs(change).toFixed(1)}%`;
};

export const day = (iso: string) =>
  new Date(iso + "T00:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
