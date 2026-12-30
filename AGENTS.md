# Working on ~gg

- Read README.md for the Hugo version, authoring commands, CV workflow and deployment steps. Keep code minimal and comment-free. Use native Hugo, semantic HTML, plain CSS and JavaScript only for theme preference.
- Follow `_resources/index.html` for layout, spacing, palette, fonts and option 5 branding. Keep the reference files separate from published assets. Preserve the portrait framing.
- Keep editorial copy in `content/en/` and `content/pt/`. Preserve approved facts, links and spelling, including Brasil. Never invent entries, projects, personal details or credentials. End the homepage after the interests paragraph.
- Use Markdown bundles, shared tag names and matching paths or translation keys. Localize controls through `i18n/`. Derive filters and project navigation from published content in each language.
- Start each article from `main` on `technical-YYYYMMDD-slug` or `personal-YYYYMMDD-slug`. Use the São Paulo start date and the lowercase, hyphenated bundle slug. Keep the URL independent of the date. Put figures in the bundle's `figures/` directory and optional reproducible examples beside `index.md`. Keep private source material out of Git. Leave drafts unpublished until approved.
- Keep both public CVs in Markdown with an email link for PDF requests. Keep PDF files, LaTeX sources and local build tools in the ignored root `cv/` directory. Never stage them or copy them into `static/`.
- Preview with `hugo server -D`. Check narrow and wide screens, both themes and languages, translations, shared tags, feeds and downloads. Test with temporary fixtures outside the project when necessary.
- Run `hugo --minify --cleanDestinationDir --panicOnWarning --printI18nWarnings --printPathWarnings`. Keep build output and caches out of Git. Use Conventional Commits and separate shared changes from language-specific work. A push to main triggers Pages. Do not push or publish without explicit authorization.
