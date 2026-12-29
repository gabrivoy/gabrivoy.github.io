# ~gg

Gabriel Ribeiro Gomes's personal site at [gabrivoy.github.io](https://gabrivoy.github.io/). Hugo builds English at `/` and Brazilian Portuguese at `/pt/`. Use Hugo 0.173.2 to match the Pages workflow.

## Develop

```sh
hugo server -D
```

Open [localhost:1313](http://localhost:1313/). Omit `-D` to hide drafts. For a clean production preview, stop the server and run the following command.

```sh
hugo --minify --cleanDestinationDir --panicOnWarning --printI18nWarnings --printPathWarnings
```

Hugo writes to `public/`. Git ignores this output, `_resources/`, build caches, the Hugo lock and generated CV PDFs.

## Write and publish

Run one of these commands from the repository root, replacing `slug` with a short, stable name.

```sh
hugo new content content/en/technical/slug/index.md
hugo new content content/pt/personal/slug/index.md
hugo new content content/en/projects/slug/index.md
```

Edit the generated Markdown. Its folder is a Hugo leaf bundle. Keep images and other files beside `index.md`. A section's `_index.md` controls its title and description.

| Field | Use |
| --- | --- |
| `title` | Page heading and listing link |
| `date` | Publication date in ISO 8601, with an optional time and offset |
| `lastmod` | Optional revision date, displayed when later than `date` |
| `description` | Short summary for listings and search results |
| `tags` | YAML list of tag names, or `[]` |
| `draft` | Starts as `true`. Set to `false` when ready |
| `cover`, `coverAlt` | Optional bundle image filename and its alternative text |

Use Markdown headings starting at `##`, images such as `![Description](photo.jpg)`, and links such as `[Download](file.pdf)`. Hugo's built-in figure shortcode supports captions. Use Personal for reflections, reviews and photography. Add only real projects. Projects appears in a language's menu once that language has a published entry.

Preview the page, check links and media, change `draft` to `false`, then run the production build. Future dates stay hidden until a build runs after the publication time. The default time zone is São Paulo. Publishing requires no template edits.

## Tags and translations

Use the same spelling and case for each tag in both languages, for example `tags: [AI, Python]`. Hugo derives the tag URLs from those names. Filters show the current language and section only. All returns to the section. When two sections share a tag, links select a section on the same Hugo term page with a URL fragment and CSS. No tag registry is needed.

To translate an entry, create the matching bundle under the other language directory. For different paths, give both files the same `translationKey`. Translate the prose, description and alternative text. A missing article translation sends the flag link to the corresponding section. Interface text lives in `i18n/`.

Each writing section has its own feed at `index.xml`, including under `/pt/`. Entries appear newest first.

## Home and CV

Edit `content/en/_index.md` and `content/pt/_index.md` for the homepages. The nickname field accepts Markdown links. The GitHub and Instagram fields supply the footer links. Keep the introduction and portrait together. End the biography with personal interests and jiu-jitsu. Always spell Brasil with an S.

Edit `content/en/cv.md` and `content/pt/cv.md`. Both are public adaptations of the general LaTeX CV. Keep private contact details and client financial figures out of these files. Add verified publications under a Markdown heading when available.

To refresh both downloads locally, run the following commands at the project root with Chrome installed.

```sh
sh scripts/cv.sh
hugo server
```

The script prints each localized CV to A4 using a temporary Chrome profile. Set `CHROME` to override the browser executable. Inspect `static/cv/gg-en.pdf` and `static/cv/gg-pt.pdf` for page breaks and working links. Hugo shows a download only when its file exists at build time. A fresh checkout works without Chrome or PDFs. The Pages workflow generates both files before building the production site.

## Design and files

- `_resources/` holds the approved reference files outside Hugo's publish paths. The prototype determines the visual design. [Steph Ango](https://stephango.com/) inspired the simple writing indexes.
- `assets/portrait.png` is a copy of the cropped source. Hugo generates a smaller WebP without cropping. Replace this copy when changing the photo.
- `static/` contains the option 5 SVG mark and favicon, local Space Grotesk and DM Sans fonts with their licenses, CSS, PDFs and the theme switcher. JavaScript only manages the theme.
- `layouts/` contains the shared page shell, templates and reusable partials. Keep the cream and green palette, readable line lengths and sparse navigation.

## Deployment

The intended repository is `gabrivoy/gabrivoy.github.io`. When ready to deploy, connect the local project to the correct repository and select **Settings → Pages → Build and deployment → Source → GitHub Actions**. See the [Hugo Pages guide](https://gohugo.io/host-and-deploy/deploy-to-github-pages/).

An authorized push to `main` or a manual run of `.github/workflows/pages.yml` builds the site and deploys only `public/`. Review source files before pushing. Files outside `public/` may still be visible in a public Git repository. Check the Actions run and both live homepages after deployment.
