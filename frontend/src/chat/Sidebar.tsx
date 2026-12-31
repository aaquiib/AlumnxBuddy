import { MessageSquarePlus, Trash2 } from "lucide-react";
import type { Conversation } from "../api";
import { formatDay, formatTime } from "../format";

interface Props {
  conversations: Conversation[];
  activeId: string | null;
  onOpen: (id: string) => void;
  onNew: () => void;
  onDelete: (id: string) => void;
}

export function Sidebar({ conversations, activeId, onOpen, onNew, onDelete }: Props) {
  return (
    <>
      <header className="flex h-16 shrink-0 items-center justify-between bg-brand px-4 text-white">
        <h1 className="text-xl font-semibold">AlumnxBuddy</h1>
        <button
          title="New chat"
          aria-label="New chat"
          className="grid size-10 place-items-center rounded-full hover:bg-white/15"
          onClick={onNew}
        >
          <MessageSquarePlus size={22} />
        </button>
      </header>
      <nav aria-label="Your chats" className="min-h-0 flex-1 overflow-y-auto">
        {conversations.length === 0 && (
          <p className="p-6 text-center text-sm text-muted">Your chats will appear here.</p>
        )}
        {conversations.map((c) => {
          const day = formatDay(c.updated_at);
          return (
            <div
              key={c.id}
              className={`group relative border-b border-line ${c.id === activeId ? "bg-[#f0f2f5]" : "hover:bg-[#f7f8f9]"}`}
            >
              <button className="block w-full px-4 py-3 pr-12 text-left" onClick={() => onOpen(c.id)}>
                <span className="flex items-baseline justify-between gap-2">
                  <span className="truncate font-medium">{c.title}</span>
                  <span className="shrink-0 text-xs text-muted">
                    {day === "Today" ? formatTime(c.updated_at) : day}
                  </span>
                </span>
                <span className="block truncate text-sm text-muted">
                  {c.preview?.replace(/\*/g, "") || "No messages yet"}
                </span>
              </button>
              <button
                aria-label={`Delete chat: ${c.title}`}
                className="absolute bottom-2 right-3 grid size-8 place-items-center rounded-full text-muted opacity-60 hover:bg-black/5 hover:text-[#b3261e] hover:opacity-100"
                onClick={() => onDelete(c.id)}
              >
                <Trash2 size={16} />
              </button>
            </div>
          );
        })}
      </nav>
    </>
  );
}
