export type Rating = "happy" | "neutral" | "not_happy";

export interface Usage {
  stage: string;
  model: string;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
}

export interface JobCard {
  job: {
    link: string;
    title: string;
    company: string;
    mode: string;
    locations: string[];
    experience: string;
    skills: string[];
  };
  score: number;
  stretch: boolean;
  matched_skills: string[];
  missing_skills: string[];
  notes: string[];
  reason: string;
}

export interface Message {
  id: number;
  role: "user" | "assistant";
  content: string;
  attachment: string | null;
  sources: string[];
  jobs: JobCard[];
  created_at: string;
  rating: Rating | null;
  question_type: string | null;
  ai_sentiment: Rating | null;
  usage?: Usage[];
}

export interface Conversation {
  id: string;
  title: string;
  updated_at: string;
  preview?: string | null;
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, options);
  } catch {
    throw new ApiError("You appear to be offline. Check your connection and try again.", 0);
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const detail = typeof body?.detail === "string" ? body.detail : "Something went wrong.";
    throw new ApiError(detail, response.status);
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

export function sendJson<T>(path: string, method: string, body: unknown): Promise<T> {
  return api<T>(path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}
