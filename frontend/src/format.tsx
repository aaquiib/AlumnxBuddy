import { Fragment, type ReactNode } from "react";
import type { Usage } from "./api";

export const formatCost = (usd: number) => `$${usd.toFixed(usd >= 1 ? 2 : 4)}`;
export const formatNumber = (value: number) => value.toLocaleString("en-IN");

export const formatTime = (iso: string) =>
  new Date(iso).toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" });

export function formatDay(iso: string): string {
  const day = new Date(iso);
  const today = new Date();
  const yesterday = new Date(today);
  yesterday.setDate(today.getDate() - 1);
  if (day.toDateString() === today.toDateString()) return "Today";
  if (day.toDateString() === yesterday.toDateString()) return "Yesterday";
  return day.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

export function totals(usage: Usage[]) {
  return usage.reduce(
    (sum, u) => ({
      input: sum.input + u.input_tokens,
      output: sum.output + u.output_tokens,
      cost: sum.cost + u.cost_usd,
    }),
    { input: 0, output: 0, cost: 0 },
  );
}

const LINK = /((?:https?:\/\/)?(?:[\w-]+\.)*alumnx\.com(?:\/[\w./-]*\w)?)/;

function inline(text: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*|\*[^*\s][^*]*\*)/).map((part, i) => {
    if (/^\*.+\*$/.test(part)) return <strong key={i}>{part.replace(/^\*+|\*+$/g, "")}</strong>;
    return (
      <Fragment key={i}>
        {part.split(LINK).map((piece, j) =>
          j % 2 && !text.includes(`@${piece}`) ? (
            <a
              key={j}
              className="text-[#027eb5] underline"
              href={piece.startsWith("http") ? piece : `https://${piece}`}
              target="_blank"
              rel="noreferrer"
            >
              {piece}
            </a>
          ) : (
            piece
          ),
        )}
      </Fragment>
    );
  });
}

/** Shows WhatsApp-style text: *bold*, lists and links. Never inserts raw HTML. */
export function RichText({ text }: { text: string }) {
  return (
    <div className="space-y-1.5 break-words">
      {text
        .split("\n")
        .filter((line) => line.trim())
        .map((line, i) => {
          const item = line.match(/^\s*([-•]|\d+[.)])\s+(.*)$/);
          if (!item) return <p key={i}>{inline(line.replace(/^#+\s*/, ""))}</p>;
          return (
            <div key={i} className="flex gap-2 pl-1">
              <span className="shrink-0">{/\d/.test(item[1]) ? item[1] : "•"}</span>
              <span className="min-w-0">{inline(item[2])}</span>
            </div>
          );
        })}
    </div>
  );
}
