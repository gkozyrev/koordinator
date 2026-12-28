import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';
import { site, groups } from './catalog.mjs';

export default defineConfig({
  site,
  output: 'static',
  integrations: [starlight({
    title: 'Koordinator',
    favicon: '/favicon.svg',
    logo: { src: './src/mark.svg' },
    defaultLocale: 'root',
    locales: { root: { label: 'English', lang: 'en' }, ru: { label: 'Русский' } },
    sidebar: groups.map(([label, ru, pages]) => ({
      label, translations: { ru }, items: pages.map(id => id === 'index' ? '' : id)
    })),
    components: { PageTitle: './src/Title.astro' },
    customCss: ['./src/relay.css'],
  })],
});
