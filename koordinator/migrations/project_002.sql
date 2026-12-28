CREATE INDEX question_source ON question(source, id);
CREATE INDEX question_target ON question(target, id);
CREATE INDEX closed_question_time ON question(updated_at DESC, id DESC) WHERE decision IS NOT NULL;
CREATE INDEX correction_actor ON event(subject, seq DESC) WHERE action = 'correct';
