import { CheckCheck, FileText } from "lucide-react";
import { useState } from "react";
import type { Message, Rating } from "../api";
import { formatCost, formatNumber, formatTime, RichText, totals } from "../format";
import { JobCards } from "./JobCards";

export const RATINGS: { value: Rating; label: string; icon: string }[] = [
  { value: "happy", label: "Happy", icon: "😊" },
  { value: "neutral", label: "Neutral", icon: "😐" },
  { value: "not_happy", label: "Not happy", icon: "🙁" },
];

function UsageTable({ message }: { message: Message }) {
  const usage = message.usage ?? [];
  return (
    <table className="mt-1.5 w-full text-left text-xs text-muted">
      <thead>
        <tr className="border-b border-line">
          <th className="py-1 font-semibold">Stage</th>
          <th className="py-1 text-right font-semibold">In</th>
          <th className="py-1 text-right font-semibold">Out</th>
          <th className="py-1 text-right font-semibold">Cost</th>
        </tr>
      </thead>
      <tbody className="tabular-nums">
        {usage.map((u) => (
          <tr key={u.stage + u.model}>
            <td className="py-1 pr-2" title={u.model}>
              {u.stage}
            </td>
            <td className="text-right">{formatNumber(u.input_tokens)}</td>
            <td className="text-right">{formatNumber(u.output_tokens)}</td>
            <td className="text-right">{formatCost(u.cost_usd)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

interface Props {
  message: Message;
  onRate?: (rating: Rating) => void;
}

export function MessageBubble({ message, onRate }: Props) {
  const [showUsage, setShowUsage] = useState(false);
  const mine = message.role === "user";
  const sum = totals(message.usage ?? []);

  return (
    <div className={`flex ${mine ? "justify-end" : "justify-start"}`}>
      <div
        className={`max-w-[88%] rounded-lg px-3 py-2 text-[15px] leading-relaxed shadow-sm sm:max-w-[75%] ${
          mine ? "rounded-tr-none bg-bubble" : "rounded-tl-none bg-white"
        }`}
      >
        {message.attachment && (
          <div className="mb-1.5 flex items-center gap-2 rounded-md bg-black/5 px-3 py-2">
            <FileText size={22} className="shrink-0 text-[#c0392b]" aria-hidden />
            <span className="min-w-0 truncate font-medium">{message.attachment}</span>
          </div>
        )}
        <RichText text={message.content} />
        {message.jobs.length > 0 && <JobCards jobs={message.jobs} />}
        {message.sources.length > 0 && (
          <p className="mt-2 border-t border-line pt-1.5 text-xs text-muted">
            Source: {message.sources.map((s) => s.split(" > ").at(-1)).join("; ")}
          </p>
        )}
        <div className="mt-1 flex flex-wrap items-center justify-end gap-x-2 text-[11px] text-muted">
          {!mine && sum.input > 0 && (
            <button
              className="mr-auto py-1 underline decoration-dotted underline-offset-2"
              aria-expanded={showUsage}
              onClick={() => setShowUsage(!showUsage)}
            >
              {formatNumber(sum.input + sum.output)} tokens · {formatCost(sum.cost)}
            </button>
          )}
          {!mine && onRate && (
            <div role="group" aria-label="Rate this reply" className="flex">
              {RATINGS.map((r) => (
                <button
                  key={r.value}
                  title={r.label}
                  aria-label={r.label}
                  aria-pressed={message.rating === r.value}
                  onClick={() => onRate(r.value)}
                  className={`grid size-8 place-items-center rounded-full text-base transition hover:bg-black/5 ${
                    message.rating === r.value
                      ? "bg-bubble ring-1 ring-brand-light"
                      : message.rating
                        ? "opacity-40"
                        : ""
                  }`}
                >
                  {r.icon}
                </button>
              ))}
            </div>
          )}
          <time dateTime={message.created_at}>{formatTime(message.created_at)}</time>
          {mine && <CheckCheck size={16} className="text-[#53bdeb]" aria-label="Sent" />}
        </div>
        {showUsage && <UsageTable message={message} />}
      </div>
    </div>
  );
}
