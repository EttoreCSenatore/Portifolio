#!/usr/bin/env python3
"""Builds the site from _src/ with the Python standard library only (3.11 or newer).

    python3 _src/build.py            write the pages
    python3 _src/build.py --check    change nothing; fail if a page is out of date or broken

GitHub Pages ignores folders that start with an underscore, so _src/ is never published.
"""
import json
import re
import struct
import sys
import tomllib
from html import escape
from html.parser import HTMLParser
from pathlib import Path

SRC = Path(__file__).resolve().parent
ROOT = SRC.parent
SITE = "https://ettorecsenatore.github.io/Portifolio/"
WORDS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen".split()

data = tomllib.loads((SRC / "projects.toml").read_text())
facts, lines, projects = data["facts"], data["line"], data["project"]
by_slug = {p["slug"]: p for p in projects}
for number, line in enumerate(lines, 1):
    line["n"] = number


def fill(text, /, **slots):
    """Replaces {{name}} in text. An unknown name is an error, not an empty space."""
    return re.sub(r"\{\{(\w+)\}\}", lambda m: str(slots[m[1]]), text)


def template(name, /, **slots):
    return fill((SRC / name).read_text().rstrip("\n"), **slots)


def text(project, key):
    return escape(fill(project[key], **facts))


def lines_of(project):
    return [line for line in lines if project["slug"] in line["stops"]]


def webp_size(path):
    raw = path.read_bytes()[:32]
    kind = raw[12:16]
    if kind == b"VP8X":
        return 1 + int.from_bytes(raw[24:27], "little"), 1 + int.from_bytes(raw[27:30], "little")
    if kind == b"VP8L":
        bits = int.from_bytes(raw[21:25], "little")
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    return tuple(v & 0x3FFF for v in struct.unpack("<HH", raw[26:30]))


# ── Pieces ───────────────────────────────────────────────────────────────────

def badges(project):
    marks = "".join(f'<span class="ln l{line["n"]}" aria-hidden="true">{line["n"]}</span>' for line in lines_of(project))
    names = ", ".join(escape(line["name"]) for line in lines_of(project))
    return f'<p class="lns" title="{names}">{marks}<span class="vh">Lines: {names}</span></p>'


def picture(project, root, large=False):
    alt = text(project, "alt")
    if "art" in project:
        return template(f'art/{project["art"]}.svg', alt=alt)
    small, big = (f'assets/projects/{project["image"]}{end}.webp' for end in ("", "-large"))
    width, height = webp_size(ROOT / (big if large else small))
    if large:
        return f'<img src="{root}{big}" width="{width}" height="{height}" alt="{alt}" fetchpriority="high">'
    extra = ""
    if project["size"] == "top":
        extra = f' srcset="{root}{small} {width}w, {root}{big} {webp_size(ROOT / big)[0]}w" sizes="(max-width: 800px) 92vw, 630px"'
    return f'<img src="{root}{small}"{extra} width="{width}" height="{height}" alt="{alt}" loading="lazy">'


def links(project, css=None):
    out = []
    for i, (label, url) in enumerate(project["links"]):
        cls = f' class="{css}{" primary" if i == 0 else ""}"' if css else ""
        name = "" if css else f'<span class="vh"> of {escape(project["name"])}</span>'
        out.append(f'<a{cls} href="{escape(url)}" rel="noopener">{escape(label)}{name}</a>')
    return out


def means(project, tag="p"):
    return f'<{tag} class="means">Portuguese for “{escape(project["means"])}”</{tag}>' if "means" in project else ""


def card(project):
    keys = " ".join(line["key"] for line in lines_of(project))
    proof = f'\n            <p class="proof">{text(project, "proof")}</p>' if "proof" in project else ""
    return f"""        <li class="card {project["size"]}" data-lines="{keys}">
          <div class="shot">{picture(project, "")}</div>
          <div class="words">
            <div class="title"><h3><a href="projects/{project["slug"]}/">{escape(project["name"])}</a></h3>{badges(project)}</div>
            {means(project)}
            <p class="sum">{text(project, "summary")}</p>{proof}
            <p class="stack">{escape(", ".join(project["stack"]))}</p>
            <p class="links">{" ".join(links(project))}</p>
          </div>
        </li>""".replace("            \n", "")


def legend():
    return "\n".join(
        f'        <li data-line="{line["key"]}"><span class="pick"><span class="ln l{line["n"]}">{line["n"]}</span> '
        f'{escape(line["name"])}</span></li>' for line in lines)


def line_map():
    """The map repeats the list below it, so it is hidden from screen readers and from the tab order."""
    out = ['      <svg class="map" id="map" viewBox="0 0 1120 362" aria-hidden="true" focusable="false">']
    out += [f'        <path class="track t{line["n"]}" data-line="{line["key"]}" pathLength="1" d="{line["path"]}"/>' for line in lines]
    for line in lines:
        x, y = line["badge"]
        out.append(f'        <g class="badge b{line["n"]}" data-line="{line["key"]}"><circle cx="{x}" cy="{y}" r="12"/>'
                   f'<text x="{x}" y="{y + 5}" text-anchor="middle">{line["n"]}</text></g>')
    for project in projects:
        x, y, ty = project["at"]
        on = lines_of(project)
        tx, anchor = {"middle": (x, "middle"), "start": (0, "start"), "left": (x - 25, "end")}[project["label"]]
        out.append(f'        <a href="projects/{project["slug"]}/" tabindex="-1" data-lines="{" ".join(l["key"] for l in on)}">'
                   f'<circle class="hit" cx="{x}" cy="{y}" r="26"/><circle class="stop" cx="{x}" cy="{y}" r="{12 if len(on) > 1 else 9}"/>'
                   f'<text x="{tx}" y="{ty}" text-anchor="{anchor}">{escape(project["name"])}</text></a>')
    return "\n".join(out + ["      </svg>"])


def strip(line, current, root):
    stops = []
    for slug in line["stops"]:
        here = slug == current["slug"]
        name = escape(by_slug[slug]["name"])
        stops.append(f'<li class="here"><span aria-current="page">{name}</span></li>' if here
                     else f'<li><a href="{root}projects/{slug}/">{name}</a></li>')
    n = line["n"]
    return (f'        <h2><span class="ln l{n}" aria-hidden="true">{n}</span> {escape(line["name"])}</h2>\n'
            f'        <ol class="strip s{n}">{"".join(stops)}</ol>')


def toc(body):
    """A list of sections with the number of entries in each, for pages that have entries."""
    if 'class="entry"' not in body:
        return ""
    items = []
    for sid, title, rest in re.findall(r'<section id="(\w+)">\s*<h2>(.*?)</h2>(.*?)</section>', body, re.S):
        count = rest.count('class="entry"')
        items.append(f'<li><a href="#{sid}">{title}</a>{f" {count}" if count else ""}</li>')
    return f'<nav class="toc" aria-label="On this page"><ul>{"".join(items)}</ul></nav>\n'


# ── Pages ────────────────────────────────────────────────────────────────────

def page(main, title, description, path="", root="", head="", home=None):
    return template("shell.html", main=main, title=escape(title), description=escape(description), site=SITE,
                    url=SITE + path, root=root, head=head, home=root if home is None else home,
                    on_projects=' aria-current="true"' if path.startswith("projects/") else "") + "\n"


def home_page():
    person = {
        "@context": "https://schema.org", "@type": "Person", "name": "Ettore Ciambra Senatore", "url": SITE,
        "image": SITE + "assets/images/photo.jpg", "jobTitle": "Cloud and DevOps engineer",
        "address": {"@type": "PostalAddress", "addressLocality": "São Paulo", "addressCountry": "BR"},
        "knowsLanguage": ["en", "pt-BR"], "alumniOf": {"@type": "CollegeOrUniversity", "name": "Conestoga College"},
        "sameAs": ["https://github.com/EttoreCSenatore", "https://www.linkedin.com/in/ettoresenatore/"],
    }
    main = template("home.html", Count=WORDS[len(projects)].capitalize(), legend=legend(), map=line_map(),
                    cards="\n".join(map(card, projects)), **facts)
    return page(main, "Ettore Senatore, cloud and DevOps engineer",
                f"Cloud and DevOps engineer in São Paulo, open to remote work. {WORDS[len(projects)].capitalize()} public projects in AWS, "
                "Azure, Terraform, Kubernetes, network security and Linux, with their source.",
                head='\n  <script type="application/ld+json">' + json.dumps(person, ensure_ascii=False) + "</script>", home="./")


def project_page(project):
    root = "../../"
    body = fill((SRC / "pages" / f'{project["slug"]}.html').read_text().rstrip("\n"), **facts)
    rows = [("Role", text(project, "role")), ("Status", text(project, "status")),
            ("Built with", escape(", ".join(project["stack"]))), ("Licence", escape(project["license"]))]
    main = template(
        "project.html", root=root, name=escape(project["name"]), means=means(project), lead=text(project, "lead"),
        links="\n".join("            " + a for a in links(project, "btn")),
        facts="\n".join(f"          <div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in rows),
        picture=picture(project, root, large=True),
        caption=f'<figcaption>{text(project, "caption")}</figcaption>' if "caption" in project else "",
        toc=toc(body), body=body, strips="\n".join(strip(line, project, root) for line in lines_of(project)))
    description = fill(project.get("description", project["summary"]), **facts)
    return page(main, f'{project["name"]} · Ettore Senatore', description, f'projects/{project["slug"]}/', root)


def moved(target, title):
    """Keeps an old address working."""
    return (f'<!DOCTYPE html>\n<html lang="en">\n<head>\n  <meta charset="utf-8">\n  <title>{escape(title)}</title>\n'
            f'  <meta http-equiv="Content-Security-Policy" content="default-src \'none\'">\n'
            f'  <link rel="canonical" href="{SITE}{target}">\n  <meta http-equiv="refresh" content="0; url={target}">\n</head>\n'
            f'<body>\n  <p>This page moved: <a href="{target}">{escape(title)}</a></p>\n</body>\n</html>\n')


def build():
    pages = {"index.html": home_page(), "omen-space.html": moved("projects/omen-space/", "OMEN Space · Ettore Senatore")}
    for project in projects:
        pages[f'projects/{project["slug"]}/index.html'] = project_page(project)
    # GitHub Pages serves 404.html at any depth, so its links start at the site's own folder.
    base = "/" + SITE.split("/", 3)[3]
    pages["404.html"] = page(template("notfound.html", root=base), "Page not found · Ettore Senatore",
                             "This page does not exist.", "404.html", base)
    return pages


# ── Checks ───────────────────────────────────────────────────────────────────

class Audit(HTMLParser):
    VOID = {"area", "br", "circle", "hr", "img", "input", "link", "meta", "path", "source"}

    def __init__(self):
        super().__init__()
        self.stack, self.ids, self.refs, self.levels, self.problems = [], [], [], [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag not in self.VOID:
            self.stack.append(tag)
        if "id" in a:
            self.ids.append(a["id"])
        for key in a:
            if key == "style" or key.startswith("on"):
                self.problems.append(f"<{tag}> has {key}=, which the content security policy blocks")
        if tag == "script" and "src" not in a and a.get("type") != "application/ld+json":
            self.problems.append("inline script, which the content security policy blocks")
        if tag == "img" and not (a.get("alt") and a.get("width") and a.get("height")):
            self.problems.append(f'image without alt, width or height: {a.get("src")}')
        if re.fullmatch("h[1-6]", tag):
            self.levels.append(int(tag[1]))
        for key in ("href", "src"):
            if a.get(key):
                self.refs.append((a[key], a.get("rel") or ""))
        for part in filter(None, (a.get("srcset") or "").split(",")):
            self.refs.append((part.split()[0], ""))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID:
            self.stack.pop()

    def handle_endtag(self, tag):
        if tag in self.VOID:
            return
        if not self.stack or self.stack.pop() != tag:
            self.problems.append(f"</{tag}> closes the wrong element")


def check(pages):
    audits = {}
    for path, html in pages.items():
        audits[path] = audit = Audit()
        audit.feed(html)
    found = [f"{path}: {p}" for path, audit in audits.items() for p in audit.problems]
    for path, audit in audits.items():
        say = lambda message: found.append(f"{path}: {message}")
        if audit.stack:
            say(f"not closed: {audit.stack}")
        for i in {i for i in audit.ids if audit.ids.count(i) > 1}:
            say(f"id used twice: {i}")
        if path != "omen-space.html":
            if audit.levels.count(1) != 1:
                say("needs exactly one h1")
            if any(b - a > 1 for a, b in zip(audit.levels, audit.levels[1:])):
                say(f"skips a heading level: {audit.levels}")
        base = (ROOT / path).parent
        for ref, rel in audit.refs:
            if ref.startswith(("mailto:", SITE)):
                continue
            if ref.startswith("https://"):
                if "noopener" not in rel:
                    say(f"external link without rel=noopener: {ref}")
                continue
            if ref.startswith("/Portifolio/"):
                target, _, anchor = (str(ROOT / ref.removeprefix("/Portifolio/"))).partition("#")
            else:
                target, _, anchor = ref.partition("#")
                target = str(base / target) if target else str(ROOT / path)
            file = Path(target).resolve()
            if file.is_dir():
                file /= "index.html"
            name = str(file.relative_to(ROOT)) if file.is_relative_to(ROOT) else str(file)
            if name not in pages and not file.is_file():
                say(f"broken link: {ref}")
            elif anchor and name in audits and anchor not in audits[name].ids:
                say(f"link to a missing section: {ref}")
    for line in lines:
        found += [f'projects.toml: {line["key"]} has an unknown stop: {s}' for s in line["stops"] if s not in by_slug]
    for project in projects:
        if not lines_of(project):
            found.append(f'projects.toml: {project["slug"]} is on no line')
        if len(fill(project["summary"], **facts).split()) > 40:
            found.append(f'projects.toml: the summary of {project["slug"]} is longer than 40 words')
    known = {ROOT / path for path in pages}
    found += [f"{f.relative_to(ROOT)}: not built from _src/, delete it" for f in ROOT.glob("projects/*/index.html") if f not in known]
    return found


def main():
    pages = build()
    problems = []
    for path, html in pages.items():
        file = ROOT / path
        if "--check" in sys.argv:
            if not file.is_file() or file.read_text() != html:
                problems.append(f"{path}: out of date, run python3 _src/build.py")
        else:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(html)
    problems += check(pages)
    print("\n".join(problems) or f"{len(pages)} pages, no problems")
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main())
