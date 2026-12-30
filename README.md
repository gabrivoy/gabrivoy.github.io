# ~gg

[English site](https://gabrivoy.github.io/) · [Site em português](https://gabrivoy.github.io/pt/) · [Ler este guia em português](README.pt-BR.md)

I'm Gabriel Ribeiro Gomes, **gg** to friends and [gabrivoy](https://github.com/gabrivoy) online. In my terminal, `~` stands for my home directory. This is my home on the internet.

I wanted a place where a technical note and a reflection on a book could live side by side. I write in English and Brazilian Portuguese. Each piece can have its own language, photos, and other files, all in one folder.

[![The English homepage in dark mode, with the ~gg mark, portrait and biography](docs/home-en.png)](https://gabrivoy.github.io/)

[Run locally](#run-locally) · [Edit the site](#edit-the-site) · [Write a post](#write-a-post) · [Translate](#translate) · [Publish](#publish)

Open the [visual identity guide](docs/identity/index.html) in a browser from your local checkout. The guide is in Portuguese and includes both themes, logos, typography and chart colors. The entire `docs/identity/` folder works offline and stays out of the Hugo build.

## Run locally

[Hugo](https://gohugo.io/) reads the Markdown in `content/`, combines it with templates from `layouts/`, and writes a static site to `public/`. Hugo is the only build dependency. The Pages workflow uses version **0.173.2**.

Run these commands from the repository root.

```sh
hugo version
hugo server -D
```

Open [English](http://localhost:1313/) or [Português](http://localhost:1313/pt/). Leave the terminal running, edit a Markdown file, and save. The browser reloads automatically.

| Task | Command |
| --- | --- |
| Preview drafts | `hugo server -D` |
| Preview published content only | `hugo server` |
| Stop the server | `Ctrl+C` |
| Build the static site | `hugo --minify` |

## Edit the site

| What to edit | English | Português |
| --- | --- | --- |
| Introduction, biography and profile links | [Home](content/en/_index.md) | [Início](content/pt/_index.md) |
| Technical writing | [Technical](content/en/technical/) | [Técnico](content/pt/technical/) |
| Reflections, reviews and photos | [Personal](content/en/personal/) | [Pessoal](content/pt/personal/) |
| Project entries | [Projects](content/en/projects/) | [Projetos](content/pt/projects/) |
| Web CV | [CV](content/en/cv.md) | [CV](content/pt/cv.md) |
| Interface labels | [en.toml](i18n/en.toml) | [pt.toml](i18n/pt.toml) |

**Home.** The YAML between the first two `---` lines is called front matter. Edit `subtitle`, `nickname`, and `lead` for the introduction beside the portrait. The biography follows the second `---`. The homepage ends with personal interests. Keep the spelling **Brasil** in both languages.

**CV.** The public CV lives in Markdown. Each language version includes an email link for requesting a PDF. Keep the full PDFs, LaTeX sources, and build tools in the ignored root `cv/` directory. Back them up separately. Hugo copies everything in `static/` to the site, so keep private files outside it.

## Write a post

Start one branch per article from `main`. Use `technical-YYYYMMDD-slug` or `personal-YYYYMMDD-slug` with the date you start writing in São Paulo. Use the same lowercase, hyphenated slug for the page bundle. The publication date can change without changing the URL.

```sh
git switch main
git switch -c technical-20261229-my-slug
```

Keep `index.md`, optional `figures/` and any downloadable example together in `content/en/technical/my-slug/` or the equivalent section and language. Anything in the bundle can become public. Store private notes in the ignored `_notes/` folder. Even drafts are visible in a public Git branch.

1. **Create a draft.** Choose one command and replace `my-slug` with a short, stable URL name. The first command creates a page at `/technical/my-slug/`.

   ```sh
   hugo new content content/en/technical/my-slug/index.md
   hugo new content content/pt/personal/my-slug/index.md
   hugo new content content/en/projects/my-slug/index.md
   ```

2. **Edit the new `index.md`.** Hugo fills in the title and date from the [default archetype](archetypes/default.md). Use `index.md` for an entry and `_index.md` for a section or the homepage.

   ```markdown
   ---
   title: "Post title"
   date: 2026-01-15
   description: "A short summary for readers and search engines."
   tags: [Python, AI]
   draft: true
   ---

   Start with a paragraph.

   ## A section

   Use **bold**, *italics*, and [links](https://gohugo.io/).
   ```

   Use the actual publication date. For a revision, add `lastmod` with a later date. Use `tags: []` for an untagged post.

3. **Add media.** The folder containing `index.md` is a Hugo page bundle. Put files beside the Markdown and reference them with relative paths. For a cover, add `cover: cover.jpg` and a descriptive `coverAlt` to the front matter.

   ```markdown
   ![Describe the photograph](photo.jpg)

   [Download the attachment](attachment.pdf)
   ```

4. **Preview and check the links.** Technical and Personal list posts newest first. Each has its own RSS feed at `index.xml`. Projects joins the menu once the first project in that language is published.

### Tags

A new tag appears automatically when a post using it is published. Keep the same tag names and spelling across languages. Hugo builds the tag pages. Each filter shows only the current section and language, even when two sections share a tag. **All** returns to the unfiltered section.

## Translate

Create the same bundle under the other language directory. Hugo pairs these files automatically.

```text
content/en/technical/my-slug/index.md
content/pt/technical/my-slug/index.md
```

Translate the title, description, body, and image descriptions. To use different slugs, set the same `translationKey` in both files. Translations are optional. If a post exists in only one language, the other flag opens the corresponding section.

## Publish

1. Set `draft: false`. Future posts appear on the first build after their publication time. The site uses the São Paulo time zone.
2. Stop the preview server and run a clean production build.

   ```sh
   hugo --minify --cleanDestinationDir --panicOnWarning --printI18nWarnings --printPathWarnings
   ```

3. Review the changes. Stage only the intended bundle, including its media.

   ```sh
   git status --short
   git add content/en/technical/my-slug/
   git diff --cached
   git commit -m "feat(technical): publish my-slug"
   ```

4. For the first deployment, select **Settings → Pages → Build and deployment → Source → GitHub Actions** in the GitHub repository. When ready to publish, `git push origin main` triggers the [Pages workflow](.github/workflows/pages.yml). It can also run manually. Check the Actions run and both language versions after deployment.

Only `public/` is deployed. Git ignores that folder, the build cache, the Hugo lock, and local reference files in `_resources/`. Everything committed to a public repository is still publicly readable.

## Design notes

The homepage is a short introduction. The writing indexes take inspiration from [Steph Ango](https://stephango.com/). The [templates](layouts/) and [CSS](static/style.css) use local Space Grotesk and DM Sans fonts, the [~gg mark](static/images/gg.svg), and a cream and green palette. Hugo resizes the [portrait](assets/portrait.png) without cropping it.

The site opens in dark mode. The only [JavaScript](static/theme.js) handles the theme switch and remembers the reader's choice. Navigation, language links, tag filters, and RSS work without it.
