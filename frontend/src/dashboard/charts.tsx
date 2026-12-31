import { useState } from "react";
import type { Rating } from "../api";
import { RATINGS } from "../chat/MessageBubble";

// One hue for amounts. Moods use status colours and always appear with an icon and a label.
const AMOUNT = "#128c7e";
const MOOD_COLORS: Record<Rating, string> = {
  happy: "#0aac23",
  neutral: "#8a9399",
  not_happy: "#dc3c3d",
};

export function BarList({ rows }: { rows: { name: string; count: number }[] }) {
  const total = rows.reduce((sum, r) => sum + r.count, 0);
  const max = Math.max(...rows.map((r) => r.count), 1);
  return (
    <ul className="space-y-3">
      {rows.map((r) => (
        <li key={r.name} title={`${r.name}: ${r.count} of ${total}`}>
          <div className="flex justify-between text-sm">
            <span>{r.name}</span>
            <span className="tabular-nums text-muted">
              {r.count} ({Math.round((r.count / total) * 100)}%)
            </span>
          </div>
          <div className="mt-1 h-2.5">
            <div
              className="h-full rounded-r"
              style={{ width: `${(r.count / max) * 100}%`, background: AMOUNT }}
            />
          </div>
        </li>
      ))}
    </ul>
  );
}

export interface MoodCount {
  source: "human" | "ai";
  mood: Rating;
  count: number;
}

export function MoodRow({ label, help, moods }: { label: string; help: string; moods: MoodCount[] }) {
  const total = moods.reduce((sum, m) => sum + m.count, 0);
  const count = (rating: Rating) => moods.find((m) => m.mood === rating)?.count ?? 0;
  return (
    <div>
      <div className="flex items-baseline justify-between">
        <h3 className="font-semibold">{label}</h3>
        <span className="text-sm tabular-nums text-muted">
          {total} {total === 1 ? "reply" : "replies"}
        </span>
      </div>
      <p className="text-xs text-muted">{help}</p>
      <div className="mt-2 flex h-4 gap-0.5 overflow-hidden rounded bg-[#eef1f2]">
        {RATINGS.filter((r) => count(r.value) > 0).map((r) => (
          <div
            key={r.value}
            title={`${r.label}: ${count(r.value)} of ${total}`}
            style={{ flexGrow: count(r.value), background: MOOD_COLORS[r.value] }}
          />
        ))}
      </div>
      <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm">
        {RATINGS.map((r) => (
          <li key={r.value} className="flex items-center gap-1.5">
            <span
              className="size-2.5 rounded-sm"
              style={{ background: MOOD_COLORS[r.value] }}
              aria-hidden
            />
            {r.icon} {r.label} <span className="tabular-nums text-muted">{count(r.value)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

interface TrendProps {
  title: string;
  points: { day: string; value: number }[];
  format: (value: number) => string;
}

const shortDay = (day: string) =>
  new Date(`${day}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short" });

/** Daily columns with one scale. Hover or focus a day to read its value. */
export function Trend({ title, points, format }: TrendProps) {
  const [selected, setSelected] = useState<number | null>(null);
  const max = Math.max(...points.map((p) => p.value), 0);
  const shown = selected === null ? null : points[selected];
  return (
    <figure>
      <figcaption className="flex items-baseline justify-between gap-2">
        <span className="text-sm font-semibold">{title}</span>
        <span className="text-xs tabular-nums text-muted">
          {shown ? `${shortDay(shown.day)}: ${format(shown.value)}` : `Highest day: ${format(max)}`}
        </span>
      </figcaption>
      <div
        className="mt-3 flex h-28 items-end gap-0.5 border-b border-[#c9d0d3]"
        onMouseLeave={() => setSelected(null)}
      >
        {points.map((p, i) => (
          <button
            key={p.day}
            type="button"
            aria-label={`${shortDay(p.day)}: ${format(p.value)}`}
            className="flex h-full min-w-0 flex-1 cursor-default items-end"
            onMouseEnter={() => setSelected(i)}
            onFocus={() => setSelected(i)}
            onBlur={() => setSelected(null)}
          >
            <span
              className="mx-auto w-full max-w-6 rounded-t"
              style={{
                height: p.value ? `max(3px, ${(p.value / max) * 100}%)` : 0,
                background: AMOUNT,
                opacity: selected === null || selected === i ? 1 : 0.45,
              }}
            />
          </button>
        ))}
      </div>
      <div className="mt-1 flex justify-between text-xs text-muted">
        <span>{shortDay(points[0].day)}</span>
        <span>{shortDay(points[points.length - 1].day)}</span>
      </div>
    </figure>
  );
}
