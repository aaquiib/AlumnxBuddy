import { useState, type FormEvent } from "react";
import { sendJson } from "../api";

export function Login({ onDone }: { onDone: () => void }) {
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  async function submit(event: FormEvent) {
    event.preventDefault();
    try {
      await sendJson("/dashboard/login", "POST", { password });
      onDone();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <main className="grid min-h-dvh place-items-center bg-[#f0f2f5] p-4">
      <form onSubmit={submit} className="w-full max-w-sm rounded-xl bg-white p-6 shadow-sm">
        <h1 className="text-xl font-semibold">AlumnxBuddy dashboard</h1>
        <p className="mt-1 text-sm text-muted">For the Alumnx team. It shows user conversations.</p>
        <label className="mt-5 block text-sm font-medium" htmlFor="password">
          Password
        </label>
        <input
          id="password"
          type="password"
          autoComplete="current-password"
          required
          autoFocus
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          className="mt-1 w-full rounded-lg border border-[#aebac1] px-3 py-2.5"
        />
        {error && (
          <p role="alert" className="mt-2 text-sm text-[#b3261e]">
            {error}
          </p>
        )}
        <button className="mt-4 w-full rounded-lg bg-brand py-2.5 font-semibold text-white">
          Log in
        </button>
      </form>
    </main>
  );
}
