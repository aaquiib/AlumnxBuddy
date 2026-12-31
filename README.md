# AlumnxBuddy

A WhatsApp-style AI assistant for Alumnx AI Labs. It answers questions from the Alumnx Knowledge Base, matches a resume to jobs on the Alumnx Jobs portal, and shows the team what users ask, how they feel and what it costs.

This is an entry for the Alumnx AI FDE Talent Hunt, not an official Alumnx product.

## Run it

You need [uv](https://docs.astral.sh/uv/), Node 20+, and a Postgres database with the `vector` extension (Neon has it).

1. Copy `.env.example` to `.env` and fill it in.
2. Load the Knowledge Base: `uv run python backend/scripts/load_kb.py`
3. Build the web app: `cd frontend && npm install && npm run build && cd ..`
4. Start: `uv run uvicorn app.main:app --app-dir backend --port 8000`

Open http://localhost:8000 for the chat and http://localhost:8000/dashboard for analytics.

While editing the frontend, run `npm run dev` in `frontend/` next to the server.

## How it works

One LangGraph agent chooses between three tools: `search_knowledge_base`, `search_jobs` and `match_resume`. An uploaded resume always goes straight to matching.

| Choice | Why |
|---|---|
| One agent, three tools | Easier to test and cheaper than several agents, and one question can still use two tools |
| Search by meaning and by rare words | Meaning alone missed names such as "AgriGPT" and "CrewAI" |
| Small chunks to search, full sections to read | An answer is never cut in half |
| Embeddings run on our server through fastembed | No API cost; used 245 MB in our test, against 640 MB with PyTorch |
| Replies are checked by code before sending | Fees, links, phone numbers and week numbers must appear in the source, and Alumnx facts need a citation |
| Jobs are scored by code; AI only writes the reason | The same profile and jobs always get the same scores, and links always come from the portal |
| A skill can also come from a described project, with proof | "Built a chatbot over company documents" counts as RAG, but only if the quoted proof is really in the resume |
| A second model takes over when the first is rate-limited | The chat keeps working |

## Privacy and security

- The resume file is read in memory and never saved. Phone, email and links are removed before the text reaches the AI model.
- The jobs portal receives skills, roles, experience and location, not the resume.
- Only the portal's two search tools can be called.
- Each guest can open only their own chats. The dashboard needs a password.
- There is an hourly message limit per guest and a daily cost limit.

## Tests

- `uv run pytest`: unit tests, no API calls
- `uv run python backend/evals/check_search.py`: does search find the right section? (40 questions)
- `uv run python backend/evals/check_answers.py`: does the live agent answer correctly? (10 questions, uses model quota)
