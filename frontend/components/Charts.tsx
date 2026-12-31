import { day, money } from "@/lib/format";
import type { Forecast } from "@/lib/types";

export function PriceChart({ data }: { data: Forecast }) {
  const closes = data.history.map((h) => h.close);
  const max = Math.max(...closes), min = Math.min(...closes), span = max - min || 1;
  const x = (i: number) => (i / Math.max(closes.length - 1, 1)) * 540 + 10;
  const y = (v: number) => 20 + ((max - v) / span) * 170;
  const moves = closes.slice(1).map((c, i) => (c / closes[i] - 1) * 100);
  const biggest = Math.max(...moves.map(Math.abs), 0.1);
  const last = closes.length - 1;

  return (
    <svg viewBox="0 0 640 300" className="w-full" role="img"
      aria-label={`Closing prices from ${day(data.history[0].date)} to ${day(data.asOf)}, between ${money(data.ticker, min)} and ${money(data.ticker, max)}`}>
      {[max, (max + min) / 2, min].map((v, i) => (
        <g key={i}>
          <line x1="10" x2="550" y1={y(v)} y2={y(v)} stroke="var(--rule)" />
          <text x="640" y={y(v) + 4} textAnchor="end" fontSize="11" fill="var(--muted)">{money(data.ticker, Number(v.toPrecision(3)))}</text>
        </g>
      ))}
      <polyline points={closes.map((v, i) => `${x(i)},${y(v)}`).join(" ")} fill="none" stroke="var(--ink)" strokeWidth="1.5" strokeLinejoin="round" />
      <circle cx={x(last)} cy={y(closes[last])} r="3.5" fill="var(--red)" />
      <text x="10" y="215" fontSize="12" fill="var(--muted)">Daily change</text>
      <line x1="10" x2="550" y1="250" y2="250" stroke="var(--rule)" />
      {moves.map((m, i) => {
        const h = (Math.abs(m) / biggest) * 28;
        return <rect key={i} x={x(i + 1) - 5} width="10" y={m >= 0 ? 250 - h : 250} height={h} fill={m >= 0 ? "var(--green)" : "var(--red)"} />;
      })}
      <text x="10" y="296" fontSize="12" fill="var(--muted)">{day(data.history[0].date)}</text>
      <text x="550" y="296" fontSize="12" textAnchor="end" fill="var(--muted)">{day(data.asOf)}</text>
    </svg>
  );
}

export function Ranges({ data }: { data: Forecast }) {
  const lo = Math.min(...data.horizons.map((h) => h.low), data.currentPrice);
  const hi = Math.max(...data.horizons.map((h) => h.high), data.currentPrice);
  const pos = (v: number) => ((v - lo) / (hi - lo || 1)) * 100;
  const label: Record<string, string> = { "1D": "1 day", "7D": "7 days", "30D": "30 days" };

  return (
    <div className="space-y-4">
      {data.horizons.map((h) => (
        <div key={h.horizon}>
          <div className="flex justify-between text-[13px]">
            <span>{label[h.horizon] ?? h.horizon}</span>
            <span>{money(data.ticker, h.low)} to {money(data.ticker, h.high)}</span>
          </div>
          <div className="relative mt-2 h-1.5 bg-(--rule)/50">
            <div className="absolute h-full bg-(--ink)" style={{ left: `${pos(h.low)}%`, width: `${pos(h.high) - pos(h.low)}%` }} />
            {h.usesModel && (
              <div className="absolute -top-0.5 h-2.5 w-2.5 -translate-x-1/2 rounded-full border border-(--paper) bg-(--ink)" style={{ left: `${pos(h.expected)}%` }} title={`Midpoint: ${money(data.ticker, h.expected)}`} />
            )}
            <div className="absolute -top-1 h-3.5 w-0.5 bg-(--red)" style={{ left: `${pos(data.currentPrice)}%` }} />
          </div>
          <p className="mt-1 text-xs text-(--muted)">Up {h.probUp}%, flat {h.probFlat}%, down {h.probDown}%</p>
        </div>
      ))}
      <p className="text-xs text-(--muted)">80% estimate. The red line is the latest price.</p>
    </div>
  );
}

export function Sparkline({ values }: { values: number[] }) {
  const max = Math.max(...values), min = Math.min(...values);
  const points = values.map((v, i) => `${(i / Math.max(values.length - 1, 1)) * 100},${2 + ((max - v) / (max - min || 1)) * 20}`);
  return (
    <svg viewBox="0 0 100 24" className="h-6 w-28" aria-hidden="true">
      <polyline points={points.join(" ")} fill="none" stroke="var(--ink)" strokeWidth="1.2" />
    </svg>
  );
}
