import { useCallback, useEffect, useState, type ReactNode } from "react";
import { api, ApiError, type Rating } from "../api";
import { RATINGS } from "../chat/MessageBubble";
import { formatCost, formatDay, formatNumber } from "../format";
import { BarList, MoodRow, Trend, type MoodCount } from "./charts";
import { ConversationPanel } from "./ConversationPanel";
import { Login } from "./Login";

interface Stats {
  totals: {
    conversations: number;
    queries: number;
    input_tokens: number;
    output_tokens: number;
    cost_usd: number;
  };
  question_types: { name: string; count: number }[];
  moods: MoodCount[];
  stages: {
    stage: string;
    calls: number;
    input_tokens: number;
    output_tokens: number;
    cost_usd: number;
  }[];
  daily: { day: string; tokens: number; cost_usd: number }[];
}

interface Row {
  id: string;
  title: string;
  updated_at: string;
  queries: number;
  mood: Rating | null;
  source: "human" | "ai" | null;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
}

const RANGES = [7, 30, 90];

function Card({ title, children, wide }: { title: string; children: ReactNode; wide?: boolean }) {
  return (
    <section className={`rounded-xl bg-white p-5 shadow-sm ${wide ? "lg:col-span-2" : ""}`}>
      <h2 className="mb-4 text-lg font-semibold">{title}</h2>
      {children}
    </section>
  );
}

function Total({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <div className="rounded-xl bg-white p-4 shadow-sm">
      <p className="text-sm text-muted">{label}</p>
      <p className="mt-1 text-2xl font-semibold">{value}</p>
      {note && <p className="text-xs text-muted">{note}</p>}
    </div>
  );
}

/** Adds the days without activity, so gaps are visible in the trend. */
function everyDay(daily: Stats["daily"], days: number) {
  const known = new Map(daily.map((d) => [d.day, d]));
  return Array.from({ length: days }, (_, i) => {
    const date = new Date(Date.now() - (days - 1 - i) * 86_400_000);
    const day = date.toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
    return known.get(day) ?? { day, tokens: 0, cost_usd: 0 };
  });
}

function Mood({ row }: { row: Row }) {
  const mood = RATINGS.find((r) => r.value === row.mood);
  if (!mood) return <span className="text-muted">Not evaluated</span>;
  return (
    <span className="whitespace-nowrap">
      {mood.icon} {mood.label}
    </span>
  );
}

export default function DashboardPage() {
  const [days, setDays] = useState(30);
  const [stats, setStats] = useState<Stats | null>(null);
  const [rows, setRows] = useState<Row[]>([]);
  const [needsLogin, setNeedsLogin] = useState(false);
  const [error, setError] = useState("");
  const [openId, setOpenId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError("");
    try {
      const [newStats, newRows] = await Promise.all([
        api<Stats>(`/dashboard/stats?days=${days}`),
        api<Row[]>(`/dashboard/conversations?days=${days}`),
      ]);
      setStats(newStats);
      setRows(newRows);
      setNeedsLogin(false);
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) setNeedsLogin(true);
      else setError((e as Error).message);
    }
  }, [days]);

  useEffect(() => void load(), [load]);

  if (needsLogin) return <Login onDone={() => void load()} />;

  const daily = everyDay(stats?.daily ?? [], days);
  const bySource = (source: "human" | "ai") => stats?.moods.filter((m) => m.source === source) ?? [];

  return (
    <div className="min-h-dvh bg-[#f0f2f5]">
      <header className="bg-brand text-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-4">
          <div>
            <h1 className="text-xl font-semibold">AlumnxBuddy dashboard</h1>
            <p className="text-sm text-white/85">Questions, sentiment, tokens and cost</p>
          </div>
          <div role="group" aria-label="Time range" className="flex rounded-lg bg-white/15 p-1">
            {RANGES.map((r) => (
              <button
                key={r}
                aria-pressed={days === r}
                onClick={() => setDays(r)}
                className={`rounded-md px-3 py-1.5 text-sm ${days === r ? "bg-white font-semibold text-brand" : ""}`}
              >
                {r} days
              </button>
            ))}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-4 px-4 py-5">
        {error && <p role="alert">{error}</p>}
        {!stats && !error && <p className="text-muted">Loading…</p>}
        {stats && stats.totals.queries === 0 && (
          <p className="rounded-xl bg-white p-8 text-center text-muted shadow-sm">
            No conversations in the last {days} days.
          </p>
        )}
        {stats && stats.totals.queries > 0 && (
          <>
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
              <Total label="Conversations" value={formatNumber(stats.totals.conversations)} />
              <Total label="Questions" value={formatNumber(stats.totals.queries)} />
              <Total
                label="Tokens"
                value={formatNumber(stats.totals.input_tokens + stats.totals.output_tokens)}
                note={`${formatNumber(stats.totals.input_tokens)} in, ${formatNumber(stats.totals.output_tokens)} out`}
              />
              <Total
                label="Estimated cost"
                value={formatCost(stats.totals.cost_usd)}
                note={`${formatCost(stats.totals.cost_usd / stats.totals.queries)} per question`}
              />
            </div>

            <div className="grid gap-4 lg:grid-cols-2">
              <Card title="What users ask about">
                {stats.question_types.length ? (
                  <BarList rows={stats.question_types} />
                ) : (
                  <p className="text-muted">No questions labelled yet.</p>
                )}
              </Card>
              <Card title="User sentiment by source">
                <div className="space-y-6">
                  <MoodRow
                    label="Human provided"
                    help="The user rated the reply."
                    moods={bySource("human")}
                  />
                  <MoodRow
                    label="AI evaluated"
                    help="No rating given, so the AI judged the mood from the conversation."
                    moods={bySource("ai")}
                  />
                </div>
              </Card>
              <Card title="Daily usage">
                <div className="space-y-6">
                  <Trend
                    title="Tokens"
                    points={daily.map((d) => ({ day: d.day, value: d.tokens }))}
                    format={formatNumber}
                  />
                  <Trend
                    title="Estimated cost (USD)"
                    points={daily.map((d) => ({ day: d.day, value: d.cost_usd }))}
                    format={formatCost}
                  />
                </div>
              </Card>
              <Card title="Cost by stage">
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead className="text-left text-muted">
                      <tr className="border-b border-line">
                        <th className="py-2 font-medium">Stage</th>
                        <th className="py-2 text-right font-medium">Calls</th>
                        <th className="py-2 text-right font-medium">In</th>
                        <th className="py-2 text-right font-medium">Out</th>
                        <th className="py-2 text-right font-medium">Cost</th>
                      </tr>
                    </thead>
                    <tbody className="tabular-nums">
                      {stats.stages.map((s) => (
                        <tr key={s.stage} className="border-b border-line last:border-0">
                          <td className="py-2.5 capitalize">{s.stage}</td>
                          <td className="text-right">{formatNumber(s.calls)}</td>
                          <td className="text-right">{formatNumber(s.input_tokens)}</td>
                          <td className="text-right">{formatNumber(s.output_tokens)}</td>
                          <td className="text-right">{formatCost(s.cost_usd)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>
              <Card title="Conversations" wide>
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[42rem] text-sm">
                    <thead className="text-left text-muted">
                      <tr className="border-b border-line">
                        <th className="py-2 font-medium">Chat</th>
                        <th className="py-2 font-medium">Last active</th>
                        <th className="py-2 text-right font-medium">Questions</th>
                        <th className="py-2 pl-6 font-medium">Sentiment</th>
                        <th className="py-2 font-medium">Source</th>
                        <th className="py-2 text-right font-medium">Tokens in / out</th>
                        <th className="py-2 text-right font-medium">Cost</th>
                      </tr>
                    </thead>
                    <tbody className="tabular-nums">
                      {rows.map((row) => (
                        <tr key={row.id} className="border-b border-line last:border-0">
                          <td className="max-w-64 py-1">
                            <button
                              className="block max-w-full truncate py-2 text-left font-medium text-[#027eb5] hover:underline"
                              onClick={() => setOpenId(row.id)}
                            >
                              {row.title}
                            </button>
                          </td>
                          <td className="whitespace-nowrap">{formatDay(row.updated_at)}</td>
                          <td className="text-right">{row.queries}</td>
                          <td className="pl-6">
                            <Mood row={row} />
                          </td>
                          <td className="whitespace-nowrap">
                            {row.source === "human" && "Human provided"}
                            {row.source === "ai" && "AI evaluated"}
                          </td>
                          <td className="text-right">
                            {formatNumber(row.input_tokens)} / {formatNumber(row.output_tokens)}
                          </td>
                          <td className="text-right">{formatCost(row.cost_usd)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>
            </div>
          </>
        )}
      </main>
      {openId && <ConversationPanel id={openId} onClose={() => setOpenId(null)} />}
    </div>
  );
}
