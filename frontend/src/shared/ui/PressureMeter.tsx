import type { PressureBand } from "@/entities";
import { bandColor } from "@/shared/lib/pressure";

const CX = 50;
const CY = 46;
const R = 38;
const STROKE = 9;
const SCALE = 100;

function polar(value: number): [number, number] {
  const angle = Math.PI * (1 - Math.min(Math.max(value, 0), SCALE) / SCALE);
  return [CX + R * Math.cos(angle), CY - R * Math.sin(angle)];
}

function arc(from: number, to: number): string {
  const [x1, y1] = polar(from);
  const [x2, y2] = polar(to);
  return `M ${x1.toFixed(2)} ${y1.toFixed(2)} A ${R} ${R} 0 0 1 ${x2.toFixed(2)} ${y2.toFixed(2)}`;
}

/** Compact 0-100 Pressure Index meter: band-coloured arc, marker, value and band (B8). */
export function PressureMeter({
  value,
  band,
  bands,
  reason,
}: {
  value: number;
  band: string;
  bands: PressureBand[];
  reason?: string | null;
}) {
  const color = bandColor(bands, band);
  const [mx, my] = polar(value);
  return (
    <div
      className="flex shrink-0 flex-col items-center"
      title={reason ?? undefined}
      data-testid="pressure-meter"
      role="meter"
      aria-label={`Pressure Index ${value} of 100, ${band}`}
      aria-valuemin={0}
      aria-valuemax={SCALE}
      aria-valuenow={value}
    >
      <svg viewBox="0 0 100 52" className="h-9 w-[70px]" aria-hidden="true">
        {bands.map((b, i) => (
          <path
            key={b.name}
            d={arc(b.min, i === bands.length - 1 ? b.max : b.max + 1)}
            fill="none"
            stroke={bandColor(bands, b.name)}
            strokeOpacity={b.name === band ? 1 : 0.25}
            strokeWidth={STROKE}
          />
        ))}
        <circle cx={mx} cy={my} r={STROKE / 2 + 1.5} fill="var(--surface)" stroke={color} strokeWidth={2.5} className="transition-all duration-[280ms]" />
        <text x={CX} y={CY - 1} textAnchor="middle" fontSize="20" fontWeight="900" fill="var(--text)" className="tabular" data-testid="pressure-value">
          {value}
        </text>
      </svg>
      <span className="-mt-0.5 text-[9px] leading-none font-bold tracking-wide uppercase" style={{ color }} data-testid="pressure-band">
        Pressure · {band}
      </span>
    </div>
  );
}
