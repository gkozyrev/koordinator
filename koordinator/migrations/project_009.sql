ALTER TABLE memory_version ADD COLUMN labels text[] NOT NULL DEFAULT '{}';
ALTER TABLE memory_version ADD COLUMN embed boolean NOT NULL DEFAULT false;
ALTER TABLE memory_version ADD COLUMN conflict boolean NOT NULL DEFAULT false;
ALTER TABLE memory_fragment ADD COLUMN embedding_model text;
