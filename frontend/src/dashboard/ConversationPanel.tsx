import { X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api, type Message } from "../api";
import { MessageBubble, RATINGS } from "../chat/MessageBubble";

interface Detail {
  title: string;
  messages: Message[];
}

const moodLabel = (value: string | null) => RATINGS.find((r) => r.value === value)?.label;

export function ConversationPanel({ id, onClose }: { id: string; onClose: () => void }) {
  const [detail, setDetail] = useState<Detail | null>(null);
  const [error, setError] = useState("");
  const dialog = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    dialog.current?.showModal();
    api<Detail>(`/dashboard/conversations/${id}`)
      .then(setDetail)
      .catch((e: Error) => setError(e.message));
  }, [id]);

  return (
    <dialog
      ref={dialog}
      onClose={onClose}
      aria-label="Conversation"
      className="ml-auto h-dvh max-h-none w-full max-w-xl bg-wall backdrop:bg-black/40"
    >
      <header className="sticky top-0 z-10 flex items-center justify-between bg-brand px-4 py-3 text-white">
        <h2 className="truncate font-semibold">{detail?.title ?? "Conversation"}</h2>
        <button aria-label="Close" className="p-1" onClick={() => dialog.current?.close()}>
          <X size={20} />
        </button>
      </header>
      <div className="space-y-2 p-4">
        {error && <p role="alert">{error}</p>}
        {detail?.messages.map((m) => (
          <div key={m.id}>
            <MessageBubble message={m} />
            {m.role === "user" && (m.question_type || m.ai_sentiment) && (
              <p className="mt-1 text-right text-xs text-muted">
                {m.question_type} · AI evaluated: {moodLabel(m.ai_sentiment)}
              </p>
            )}
            {m.role === "assistant" && m.rating && (
              <p className="mt-1 text-xs font-semibold text-muted">
                Human provided: {moodLabel(m.rating)}
              </p>
            )}
          </div>
        ))}
      </div>
    </dialog>
  );
}
