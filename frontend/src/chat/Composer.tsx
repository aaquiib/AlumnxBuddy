import { FileText, Paperclip, SendHorizontal, X } from "lucide-react";
import { useRef, useState, type FormEvent, type KeyboardEvent } from "react";

const MAX_MB = 5;

interface Props {
  busy: boolean;
  onSend: (text: string, file: File | null) => void;
}

export function Composer({ busy, onSend }: Props) {
  const [text, setText] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState("");
  const picker = useRef<HTMLInputElement>(null);
  const ready = !busy && (text.trim() !== "" || file !== null);

  function choose(chosen: File | undefined) {
    if (!chosen) return;
    if (!/\.(pdf|docx)$/i.test(chosen.name)) return setError("Please choose a PDF or Word (.docx) file.");
    if (chosen.size > MAX_MB * 1024 * 1024) return setError(`Please choose a file under ${MAX_MB} MB.`);
    setError("");
    setFile(chosen);
  }

  function submit(event?: FormEvent) {
    event?.preventDefault();
    if (!ready) return;
    onSend(text.trim(), file);
    setText("");
    setFile(null);
  }

  function onKeyDown(event: KeyboardEvent) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      submit();
    }
  }

  return (
    <form onSubmit={submit} className="bg-[#f0f2f5] px-2 py-2 pb-[max(0.5rem,env(safe-area-inset-bottom))] sm:px-4">
      {error && (
        <p role="alert" className="px-2 pb-2 text-sm text-[#b3261e]">
          {error}
        </p>
      )}
      {file && (
        <div className="mb-2 flex items-center gap-2 rounded-lg bg-white px-3 py-2 text-sm">
          <FileText size={18} className="text-[#c0392b]" aria-hidden />
          <span className="min-w-0 flex-1 truncate">{file.name}</span>
          <button type="button" aria-label="Remove file" className="p-1" onClick={() => setFile(null)}>
            <X size={16} />
          </button>
        </div>
      )}
      <div className="flex items-end gap-2">
        <div className="flex min-w-0 flex-1 items-end rounded-3xl bg-white">
          <button
            type="button"
            title="Attach your resume (PDF or Word)"
            aria-label="Attach your resume (PDF or Word)"
            className="grid size-11 shrink-0 place-items-center rounded-full text-muted hover:text-brand"
            onClick={() => picker.current?.click()}
          >
            <Paperclip size={21} />
          </button>
          <input
            ref={picker}
            type="file"
            hidden
            accept=".pdf,.docx"
            onChange={(e) => {
              choose(e.target.files?.[0]);
              e.target.value = "";
            }}
          />
          <textarea
            rows={1}
            value={text}
            maxLength={2000}
            aria-label="Type a message"
            placeholder="Type a message"
            className="field-sizing-content max-h-32 min-w-0 flex-1 resize-none bg-transparent py-2.5 pr-4 text-base outline-none"
            onChange={(e) => setText(e.target.value)}
            onKeyDown={onKeyDown}
          />
        </div>
        <button
          type="submit"
          aria-label="Send"
          disabled={!ready}
          className="grid size-11 shrink-0 place-items-center rounded-full bg-brand text-white transition disabled:cursor-default disabled:opacity-40"
        >
          <SendHorizontal size={20} />
        </button>
      </div>
    </form>
  );
}
