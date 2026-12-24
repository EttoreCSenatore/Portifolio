# Ettore Senatore · Portfolio

The source of https://ettorecsenatore.github.io/Portifolio/

Twelve projects drawn as a transit map: four lines, one for each kind of work, and one page per project. It's plain HTML, CSS and a little JavaScript, with light and dark themes and nothing loaded from other sites.

## How it's organised

```text
index.html, 404.html, projects/   Built pages. Don't edit these by hand.
_src/projects.toml                Every project: text, links, licence, line and place on the map
_src/pages/<project>.html         The story on each project's own page
_src/home.html                    Home page: introduction, experience, skills, contact
_src/shell.html, project.html     What the pages share: head, header, footer, layout
_src/art/                         The two architecture diagrams and the source of the share image
_src/build.py                     Builds and checks the pages. Python 3.11 or newer, nothing to install.
css/style.css                     Colours, type, layout and both themes
js/theme.js, js/main.js           Saved theme, project filter, menu highlight
assets/                           Photo, screenshots, fonts, icon, share image
```

GitHub Pages skips folders that start with an underscore, so `_src/` is not published.

## Change something

```bash
python3 _src/build.py
```

```bash
python3 -m http.server 5500
```

The first command rebuilds the pages. The second serves them at http://localhost:5500. Commit the built pages together with the source.

## Add a project

1. Add a `[[project]]` block to `_src/projects.toml` and its short name to the `stops` of one or two lines. The comments in the file explain each field.
2. Write its story in `_src/pages/<project>.html`.
3. Save a screenshot as `assets/projects/<project>.webp` (720 × 450) and a larger one as `assets/projects/<project>-large.webp`.
4. Run the build and look at the page on a wide and a narrow window, in both themes.

Numbers that change, such as merged pull requests, are in the `[facts]` block at the top of `projects.toml`.

## Publish

Merging to `main` publishes the site through GitHub Pages. On every pull request, a check rebuilds the pages and fails if they are out of date or if a link, image, heading or section is broken.

## Security and privacy

- A strict Content-Security-Policy allows only this site's own scripts, styles, images and fonts. No inline code, no forms, no trackers.
- GitHub Pages can't set HTTP headers, so `frame-ancestors` and HSTS preload aren't possible here.
- Don't commit personal documents or private contact details to this public repository.

## Credits

Typeface: [Instrument Sans](https://github.com/Instrument/instrument-sans), under the SIL Open Font License ([copy](assets/fonts/OFL.txt)). The line colours follow the São Paulo metro.
