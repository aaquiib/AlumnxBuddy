import { ArrowLeft } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, sendJson, type Conversation, type Message, type Rating } from "../api";
import { formatCost, formatDay, formatNumber, totals } from "../format";
import { Composer } from "./Composer";
import { MessageBubble } from "./MessageBubble";
import { Sidebar } from "./Sidebar";

const SUGGESTIONS = [
  "What programs do you offer?",
  "When does the next cohort start?",
  "Find AI Engineer jobs",
  "How do I move into an FDE role?",
];

interface Pending {
  chat: string;
  text: string;
  file: string | null;
}

export function ChatPage() {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [pending, setPending] = useState<Pending | null>(null);
  const [showList, setShowList] = useState(false);
  const [error, setError] = useState("");
  const active = useRef<string | null>(null);
  const end = useRef<HTMLDivElement>(null);

  const refreshList = useCallback(
    async () => setConversations(await api<Conversation[]>("/conversations")),
    [],
  );

  const open = useCallback(async (id: string | null) => {
    active.current = id;
    setActiveId(id);
    setShowList(false);
    setError("");
    setMessages([]);
    if (!id) return;
    const chat = await api<{ messages: Message[] }>(`/conversations/${id}`);
    if (active.current === id) setMessages(chat.messages);
  }, []);

  useEffect(() => {
    refreshList().catch((e: Error) => setError(e.message));
  }, [refreshList]);

  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" });
  }, [messages.length, pending]);

  const guard = (work: Promise<unknown>) => work.catch((e: Error) => setError(e.message));

  async function send(text: string, file: File | null) {
    setError("");
    // A chat is only created once there is something to save in it.
    let id = active.current;
    if (!id) {
      id = (await sendJson<Conversation>("/conversations", "POST", {})).id;
      active.current = id;
      setActiveId(id);
    }
    setPending({ chat: id, text: text || "Here is my resume.", file: file?.name ?? null });
    const form = new FormData();
    form.set("text", text);
    if (file) form.set("file", file);
    try {
      const reply = await api<{ messages: Message[] }>(`/conversations/${id}/messages`, {
        method: "POST",
        body: form,
      });
      if (active.current === id) setMessages((old) => [...old, ...reply.messages]);
    } finally {
      setPending(null);
      await refreshList();
    }
  }

  async function rate(message: Message, rating: Rating) {
    await sendJson(`/messages/${message.id}/feedback`, "PUT", { rating });
    setMessages((old) => old.map((m) => (m.id === message.id ? { ...m, rating } : m)));
  }

  async function remove(id: string) {
    if (!window.confirm("Delete this chat? This can't be undone.")) return;
    await api(`/conversations/${id}`, { method: "DELETE" });
    if (active.current === id) await open(null);
    await refreshList();
  }

  const sum = totals(messages.flatMap((m) => m.usage ?? []));
  const waiting = pending?.chat === activeId ? pending : null;
  const onSend = (text: string, file: File | null) => void guard(send(text, file));

  return (
    <div className="flex h-dvh overflow-hidden bg-white">
      <aside
        className={`w-full flex-col border-r border-line md:flex md:w-80 lg:w-96 ${showList ? "flex" : "hidden"}`}
      >
        <Sidebar
          conversations={conversations}
          activeId={activeId}
          onOpen={(id) => void guard(open(id))}
          onNew={() => void open(null)}
          onDelete={(id) => void guard(remove(id))}
        />
      </aside>

      <main className={`min-w-0 flex-1 flex-col md:flex ${showList ? "hidden" : "flex"}`}>
        <header className="flex h-16 shrink-0 items-center gap-3 bg-brand px-3 text-white sm:px-4">
          <button
            aria-label="Back to chats"
            className="grid size-10 place-items-center rounded-full hover:bg-white/15 md:hidden"
            onClick={() => setShowList(true)}
          >
            <ArrowLeft size={22} />
          </button>
          <div className="grid size-10 shrink-0 place-items-center rounded-full bg-white text-lg font-bold text-brand">
            A
          </div>
          <div className="min-w-0">
            <p className="truncate font-semibold leading-tight">Alumnx AI Labs Assistant</p>
            <p className="text-xs text-white/85">{waiting ? "typing…" : "online"}</p>
          </div>
          {sum.input > 0 && (
            <p className="ml-auto text-right text-xs leading-tight text-white/85">
              This chat
              <br />
              {formatNumber(sum.input + sum.output)} tokens · {formatCost(sum.cost)}
            </p>
          )}
        </header>

        <div className="min-h-0 flex-1 overflow-y-auto bg-wall" aria-live="polite">
          <div className="mx-auto flex min-h-full max-w-4xl flex-col gap-2 px-3 py-4 sm:px-6">
            {messages.length === 0 && !waiting && (
              <div className="m-auto max-w-md rounded-xl bg-white p-5 text-center shadow-sm">
                <p className="text-lg font-semibold">Hi! How can I help you today?</p>
                <p className="mt-1 text-sm text-muted">
                  Ask about Alumnx AI Labs, or attach your resume to find jobs that fit you.
                </p>
                <div className="mt-4 flex flex-wrap justify-center gap-2">
                  {SUGGESTIONS.map((s) => (
                    <button
                      key={s}
                      className="rounded-full border border-brand-light px-3 py-2 text-sm text-brand hover:bg-[#e7f5ef]"
                      onClick={() => onSend(s, null)}
                    >
                      {s}
                    </button>
                  ))}
                </div>
                <p className="mt-4 text-xs text-muted">
                  Your resume file isn't stored. We keep only skills and experience.
                </p>
              </div>
            )}
            {messages.map((m, i) => {
              const day = formatDay(m.created_at);
              return (
                <div key={m.id} className="space-y-2">
                  {(i === 0 || day !== formatDay(messages[i - 1].created_at)) && (
                    <p className="mx-auto my-1 w-fit rounded-md bg-white px-3 py-1 text-xs text-muted shadow-sm">
                      {day}
                    </p>
                  )}
                  <MessageBubble message={m} onRate={(rating) => void guard(rate(m, rating))} />
                </div>
              );
            })}
            {waiting && (
              <>
                <MessageBubble
                  message={{
                    id: 0,
                    role: "user",
                    content: waiting.text,
                    attachment: waiting.file,
                    sources: [],
                    jobs: [],
                    created_at: new Date().toISOString(),
                    rating: null,
                    question_type: null,
                    ai_sentiment: null,
                  }}
                />
                <div className="w-fit rounded-lg rounded-tl-none bg-white px-4 py-3 text-sm text-muted shadow-sm">
                  {waiting.file ? "Reading your resume and searching jobs…" : "typing…"}
                </div>
              </>
            )}
            {error && (
              <p role="alert" className="mx-auto rounded-md bg-[#fdecea] px-3 py-2 text-sm text-[#8c1d18]">
                {error}
              </p>
            )}
            <div ref={end} />
          </div>
        </div>
        <Composer busy={pending !== null} onSend={onSend} />
      </main>
    </div>
  );
}
