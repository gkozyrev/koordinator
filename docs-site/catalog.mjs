export const site = new URL(process.env.DOCS_URL || 'https://docs.koordinator.work').origin;
export const groups = [
  ['Start here', 'Начало работы', ['index','start','team']],
  ['Daily work', 'Работа в проекте', ['inbox','campaign']],
  ['AI agents', 'ИИ-агенты', ['mcp']],
  ['Operations', 'Администрирование', ['postgres','troubleshooting','limits']],
];
export const ids = groups.flatMap(group => group[2]);
export const locales = { en: '/', ru: '/ru/' };
