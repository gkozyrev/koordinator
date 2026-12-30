CREATE TABLE ai_policy (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    mode text NOT NULL DEFAULT 'approved' CHECK(mode IN ('off','local','approved')),
    routes jsonb NOT NULL DEFAULT '{}',
    monthly_usd numeric CHECK(monthly_usd >= 0)
);
INSERT INTO ai_policy DEFAULT VALUES;
CREATE TABLE ai_context (
    resource text PRIMARY KEY REFERENCES memory_resource(id),
    mode text NOT NULL CHECK(mode IN ('inherit','off','local'))
);
CREATE TABLE ai_usage (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    started timestamptz NOT NULL DEFAULT now(),
    operation text NOT NULL,
    profile text NOT NULL,
    model text NOT NULL,
    status text NOT NULL DEFAULT 'pending',
    input_tokens bigint,
    output_tokens bigint,
    estimated_usd numeric
);
CREATE INDEX ai_usage_time ON ai_usage(started);
