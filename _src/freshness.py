#!/usr/bin/env python3
"""Compares the facts on the site with GitHub. Python standard library only (3.11 or newer).

    python3 _src/freshness.py            print what is out of date and change nothing
    python3 _src/freshness.py --issue    for the weekly job: also keep one issue on GitHub in step with it

It only reports. A person checks the fact and edits _src/. Set GITHUB_TOKEN to raise GitHub's limit
of 60 requests an hour. An item that gives no answer is listed as "could not check", never as wrong.
"""
import http.client
import json
import os
import re
import socket
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

from build import SITE, SRC, Audit, build, data, facts, fill, projects

OWNER = "EttoreCSenatore"
OMEN = "omenspace/omen-space"
API = "https://api.github.com/"
NO_ROBOTS = {"www.linkedin.com"}  # refuses automated visits, so a failure there means nothing
NUMBER = r"(\d+\.\d+(?:\.\d+)?)"
WAITS = (3, 10)  # seconds before the second and the third try
TITLE = "Facts on the site that need an update"
MARK = "<!-- written by _src/freshness.py -->"


class Unchecked(Exception):
    """No clear answer arrived, so nothing can be said about the fact."""


class NothingToCompare(Exception):
    """The repository publishes no version."""


# ── Asking ───────────────────────────────────────────────────────────────────

def no_such_host(error):
    """True if DNS says the name doesn't exist. If github.com is unknown too, the fault is on this side."""
    if not isinstance(error, socket.gaierror):
        return False
    if error.errno not in {socket.EAI_NONAME, getattr(socket, "EAI_NODATA", socket.EAI_NONAME)}:
        return False
    try:
        socket.getaddrinfo("github.com", 443)
        return True
    except OSError:
        return False


def send(url, accept="*/*", token=None, method="GET", fields=None):
    request = urllib.request.Request(url, method=method, headers={"User-Agent": "link-check", "Accept": accept})
    if fields:
        request.data = json.dumps(fields).encode()
        request.add_header("Content-Type", "application/json")
    if token:
        request.add_unredirected_header("Authorization", f"Bearer {token}")  # a redirect never takes it along
    return urllib.request.urlopen(request, timeout=20)


def ask(url, accept="*/*", token=None, read=True):
    """Returns the status and the body. 404, 410 and 0 (no such host) are answers; anything else is tried again."""
    for wait in (*WAITS, None):
        gone = None
        try:
            with send(url, accept, token) as answer:
                return answer.status, answer.read() if read else b""
        except urllib.error.HTTPError as error:
            gone, reason = error.code if error.code in (404, 410) else None, f"HTTP {error.code}"
        except urllib.error.URLError as error:
            gone, reason = 0 if no_such_host(error.reason) else None, str(error.reason)
        except (OSError, http.client.HTTPException) as error:
            reason = str(error) if isinstance(error, OSError) else type(error).__name__  # no words from the server
        if gone is not None:
            return gone, b""
        if wait is None:
            raise Unchecked(reason)
        time.sleep(wait)


def github(path, accept="application/vnd.github+json"):
    """Reads from GitHub's API. None means it doesn't exist."""
    status, body = ask(API + path, accept, os.environ.get("GITHUB_TOKEN"))
    if status == 0:
        raise Unchecked("GitHub's API has no address")
    if status != 200:
        return None
    return body.decode() if accept.endswith("raw+json") else json.loads(body)


def every(path):
    """All the items of a list that GitHub gives in pages."""
    items = []
    for number in range(1, 51):
        page = github(f"{path}&per_page=100&page={number}")
        if page is None:
            raise Unchecked("GitHub has no such list")
        items += page
        if len(page) < 100:
            return items
    raise Unchecked("the list is longer than 5,000 items")


def trust(found, on_site):
    """GitHub can leave things out without an error, so a list with nothing the site already has is no answer."""
    if not found & on_site:
        raise Unchecked("GitHub's list has nothing that the site already has")


# ── Comparing: each function returns what is out of date, or raises Unchecked ────

def omen_space():
    entries = {int(n) for n in re.findall(rf"{OMEN}/pull/(\d+)", (SRC / "pages" / "omen-space.html").read_text())}
    # Not the search or the list of issues: both leave pull requests out, without an error, if the token has no
    # permission for them. This list shows them to any token.
    closed = every(f"repos/{OMEN}/pulls?state=closed")
    merged = {pull["number"] for pull in closed if pull["merged_at"] and (pull["user"] or {}).get("login") == OWNER}
    trust(merged, entries)
    print(f"GitHub lists {len(merged)} merged pull requests in {OMEN}.")
    out = []
    if facts["omen_prs"] != len(merged):
        out.append(f"**OMEN Space:** the site says {facts['omen_prs']} merged pull requests, GitHub counts {len(merged)}.")
    # Plain numbers on purpose: "#1" or a full link would leave a mark on the other project's pages.
    if missing := sorted(merged - entries):
        out.append(f"**OMEN Space:** no entry yet for pull request {', '.join(map(str, missing))}.")
    if extra := sorted(entries - merged):
        out.append(f"**OMEN Space:** has an entry for pull request {', '.join(map(str, extra))}, which GitHub doesn't list as merged.")
    return out


def order(version):
    return (*map(int, version.split(".")), 0)[:3]


def published(repository):
    """The newest version and where it was found: the latest release, else the tags, else the changelog."""
    release = github(f"repos/{repository}/releases/latest")
    if release and (found := re.fullmatch("v?" + NUMBER, release["tag_name"])):
        return found[1], "latest release"
    tags = github(f"repos/{repository}/tags?per_page=100") or []
    if versions := [found[1] for tag in tags if (found := re.fullmatch("v?" + NUMBER, tag["name"]))]:
        return max(versions, key=order), "newest tag"
    changelog = github(f"repos/{repository}/contents/CHANGELOG.md", "application/vnd.github.raw+json") or ""
    found = re.search(rf"^##\s*\[?v?{NUMBER}", changelog, re.M)
    return (found[1], "changelog") if found else None


def on_github(project):
    """The repositories a project links to."""
    links = (re.fullmatch(r"https://github\.com/([\w.-]+/[\w.-]+)", url) for _, url in project["links"])
    return [link[1] for link in links if link]


def versions():
    """Every (project, repository, version on the site) that can be compared."""
    for project in projects:
        if found := re.search(rf"\bv{NUMBER}\b", fill(project["status"], **facts)):
            yield from ((project["name"], repository, found[1]) for repository in on_github(project))


def version(name, repository, on_site):
    newest = published(repository)
    if not newest:
        raise NothingToCompare(f"{name} says v{on_site}, but `{repository}` has no release, tag or changelog.")
    if order(newest[0]) != order(on_site):
        return [f"**{name}:** the site says v{on_site}, `{repository}` is at v{newest[0]} ({newest[1]})."]
    return []


def repositories():
    on_site = {repository.lower() for project in projects for repository in on_github(project)}
    public = {r["full_name"].lower(): r for r in every(f"users/{OWNER}/repos?type=owner") if not r["private"]}
    trust(set(public), on_site)
    print(f"GitHub lists {len(public)} public repositories of {OWNER}.")
    return [f"**New repository:** `{r['name']}` is public but not on the site. Add it, or put its name in `off_site` in `_src/projects.toml`."
            for full_name, r in public.items() if not r["fork"] and r["name"] not in data["off_site"] and full_name not in on_site]


def external_links():
    """Every address outside the site, with the first page that uses it. omen_space() covers the pull requests."""
    used = {}
    for path, html in build().items():
        audit = Audit()
        audit.feed(html)
        for ref, _ in audit.refs:
            url = ref.partition("#")[0]
            if url.startswith("https://") and not url.startswith((SITE, f"https://github.com/{OMEN}/pull/")) \
                    and urlsplit(url).hostname not in NO_ROBOTS:
                used.setdefault(url, path)
    return used


def broken(url):
    """Why a link doesn't work, or None. GitHub's pages turn away busy machines, so its API answers where it can."""
    if found := re.fullmatch(r"https://github\.com/([\w.-]+/[\w.-]+(?:/issues/\d+)?)", url):
        return None if github(f"repos/{found[1]}") else "no longer exists"
    status, _ = ask(url, read=False)
    return {0: "is on a domain that has no address", 404: "no longer exists", 410: "no longer exists"}.get(status)


def link(url, page):
    if broken(url):
        time.sleep(WAITS[0])  # look twice before calling a link broken
        if why := broken(url):
            return [f"**Broken link:** `{url}` {why}. It's on `{page}`."]
    return []


def compare():
    """Returns what is out of date, what could not be checked, what has nothing to compare with, and the total."""
    stale, unchecked, alone = [], [], []
    jobs = [("OMEN Space pull requests", omen_space, ()), ("New repositories", repositories, ())]
    jobs += [(f"{name}, version of `{repository}`", version, (name, repository, on_site)) for name, repository, on_site in versions()]
    jobs += [(f"`{url}`", link, (url, page)) for url, page in external_links().items()]

    def attempt(job):
        what, check, arguments = job
        try:
            return stale, check(*arguments)
        except Unchecked as reason:
            return unchecked, [f"{what}: {reason}"]
        except NothingToCompare as reason:
            return alone, [str(reason)]

    with ThreadPoolExecutor(6) as pool:
        for where, items in pool.map(attempt, jobs):
            where += items
    return stale, unchecked, alone, len(jobs)


# ── Reporting ────────────────────────────────────────────────────────────────

def listed(title, items):
    return [title, "", *(f"- {item}" for item in items), ""] if items else []


def report(stale, unchecked):
    lines = listed("These things on the site need an update:", stale) or ["Nothing that was checked is out of date.", ""]
    return "\n".join(lines + listed("Could not be checked this time:", unchecked)).strip()


def write(method, path, **fields):
    """Changes something on GitHub. Tried once, so that a slow answer can't create a second issue."""
    with send(API + path, "application/vnd.github+json", os.environ["GITHUB_TOKEN"], method, fields) as answer:
        return json.load(answer)


def update_issue(stale, unchecked):
    """Opens, rewrites or closes the one issue, and says what it did."""
    home = f"repos/{os.environ['GITHUB_REPOSITORY']}/issues"
    body = "\n\n".join([
        report(stale, unchecked),
        "Check each fact in its repository, change it in `_src/`, run `python3 _src/build.py` and open a pull request. "
        "The weekly check rewrites this text and closes the issue once everything is up to date, so keep notes in comments.",
        MARK])
    ours = [issue for issue in every(f"{home}?state=open")
            if issue["user"]["login"] == "github-actions[bot]" and MARK in (issue["body"] or "")]
    if not ours:
        if not stale:
            return "No issue needed."
        issue = write("POST", home, title=TITLE, body=body, assignees=[OWNER])
        return f"Opened issue {issue['number']}."
    number, before = ours[0]["number"], ours[0]["body"].replace("\r\n", "\n")
    if not stale and not unchecked:
        write("POST", f"{home}/{number}/comments", body="Everything that was checked is up to date again.")
        write("PATCH", f"{home}/{number}", state="closed", state_reason="completed")
        return f"Closed issue {number}."
    if body == before:
        return f"Issue {number} already says this."
    write("PATCH", f"{home}/{number}", body=body)
    if new := [item for item in stale if item not in before]:  # an edit alone notifies nobody
        write("POST", f"{home}/{number}/comments", body="\n".join(listed("New since the last check:", new)).strip())
    return f"Updated issue {number}."


def main():
    stale, unchecked, alone, total = compare()
    text = f"Compared {total} facts and links.\n\n{report(stale, unchecked)}\n\n" + "\n".join(listed("Nothing to compare with:", alone))
    text = text.strip()
    print(text)
    if path := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(path, "a") as summary:
            summary.write(text + "\n")
    if len(unchecked) * 2 > total:
        print("\nMost checks got no answer, so this run says nothing about the site.")
        return 1
    if "--issue" in sys.argv:
        print("\n" + update_issue(stale, unchecked))
    return 0


if __name__ == "__main__":
    sys.exit(main())
