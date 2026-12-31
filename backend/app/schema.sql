CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS guests (
    id          uuid PRIMARY KEY,
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS conversations (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    guest_id    uuid NOT NULL REFERENCES guests(id) ON DELETE CASCADE,
    title       text NOT NULL DEFAULT 'New chat',
    summary     text NOT NULL DEFAULT '',
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS conversations_guest ON conversations (guest_id, updated_at DESC);

-- question_type and ai_sentiment are filled in on the user's message after the reply is sent.
CREATE TABLE IF NOT EXISTS messages (
    id               bigserial PRIMARY KEY,
    conversation_id  uuid NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role             text NOT NULL CHECK (role IN ('user', 'assistant')),
    content          text NOT NULL,
    attachment       text,
    sources          jsonb NOT NULL DEFAULT '[]',
    jobs             jsonb NOT NULL DEFAULT '[]',
    question_type    text,
    ai_sentiment     text CHECK (ai_sentiment IN ('happy', 'neutral', 'not_happy')),
    created_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS messages_conversation ON messages (conversation_id, id);

-- Structured profile only: no contact details and no file.
CREATE TABLE IF NOT EXISTS resume_profiles (
    guest_id    uuid PRIMARY KEY REFERENCES guests(id) ON DELETE CASCADE,
    profile     jsonb NOT NULL,
    updated_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS recommended_jobs (
    guest_id        uuid NOT NULL REFERENCES guests(id) ON DELETE CASCADE,
    position        int NOT NULL,
    job             jsonb NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (guest_id, position)
);

-- Human-provided rating of one assistant reply.
CREATE TABLE IF NOT EXISTS feedback (
    message_id  bigint PRIMARY KEY REFERENCES messages(id) ON DELETE CASCADE,
    rating      text NOT NULL CHECK (rating IN ('happy', 'neutral', 'not_happy')),
    created_at  timestamptz NOT NULL DEFAULT now()
);

-- One row per Gemini call. message_id is the user message that caused it.
CREATE TABLE IF NOT EXISTS llm_calls (
    id               bigserial PRIMARY KEY,
    conversation_id  uuid REFERENCES conversations(id) ON DELETE CASCADE,
    message_id       bigint REFERENCES messages(id) ON DELETE CASCADE,
    stage            text NOT NULL,
    model            text NOT NULL,
    input_tokens     int NOT NULL,
    output_tokens    int NOT NULL,
    cost_usd         numeric(12, 8) NOT NULL,
    duration_ms      int NOT NULL,
    created_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS llm_calls_message ON llm_calls (message_id);
CREATE INDEX IF NOT EXISTS llm_calls_created ON llm_calls (created_at);

CREATE TABLE IF NOT EXISTS kb_sections (
    id       int PRIMARY KEY,
    title    text NOT NULL,
    kind     text NOT NULL CHECK (kind IN ('fact', 'testimonial')),
    content  text NOT NULL
);

CREATE TABLE IF NOT EXISTS kb_chunks (
    id          int PRIMARY KEY,
    section_id  int NOT NULL REFERENCES kb_sections(id) ON DELETE CASCADE,
    content     text NOT NULL,
    embedding   vector(768) NOT NULL,
    search      tsvector NOT NULL
);
CREATE INDEX IF NOT EXISTS kb_chunks_search ON kb_chunks USING gin (search);
