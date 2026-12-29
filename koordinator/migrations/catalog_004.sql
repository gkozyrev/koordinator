-- A link issued by a delegated agent is confined to its project.
ALTER TABLE invitation ADD COLUMN scope_project text;
ALTER TABLE invitation ADD FOREIGN KEY (org, scope_project) REFERENCES project(org, name);
