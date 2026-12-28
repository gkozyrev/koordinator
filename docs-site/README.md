# Koordinator documentation

Use Node 22.23.5 or a compatible newer release. Run from this directory.
The Astro build includes Starlight and Pagefind. Only serve `dist/`.

```sh
npm ci
DOCS_URL=http://127.0.0.1:8926 npm run build
python3 -m http.server 8926 --bind 127.0.0.1 --directory dist
```

Stop with Ctrl+C. For a bb preview use `bb connect expose 8926`, then repeat
the build with DOCS_URL set to the returned origin. Anonymous clients may
encounter bb authentication. The default origin is https://docs.koordinator.work.
Use a dedicated origin at its root. Serve Markdown as text/markdown and
keep the Pagefind assets, including WASM. No Node process is needed to serve the site.

Edit both `pages/en/` and `pages/ru/`. Each file starts with one H1, a blank
line and a plain summary. Register new slugs in `catalog.mjs`. Write internal
links as `[Team](@team)` so HTML stays localized and raw links resolve to
absolute Markdown URLs. Review the selected upstream snippets in `prepare.mjs`
after changing CLI examples. Never put credentials or local notes in those blocks.
The build recreates public/, src/content/docs/ and src/mark.svg and checks
the page inventory, links and exports. Keep generated files out of Git.

With the preview running, use `CHROMIUM=/absolute/path/to/chromium npm run smoke`
to check both locales, search, widths and Markdown copy with an isolated clipboard.
Set PREVIEW to change the local test origin. The test maps index links to that
origin so an authenticated preview can be checked locally.
