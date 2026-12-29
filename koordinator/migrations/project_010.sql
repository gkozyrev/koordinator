ALTER TABLE memory_policy ALTER COLUMN categories SET DEFAULT '{
  "finance":{"keywords":["salary","зарплат","payroll"],"protected":true},
  "personal":{"keywords":["личное рассуждение","personal reflection"],"protected":true},
  "development":{"keywords":["API","backend","разработк"],"protected":false},
  "marketing":{"keywords":["marketing","маркетинг"],"protected":false}
}';
UPDATE memory_policy SET categories=DEFAULT WHERE categories='{}';
