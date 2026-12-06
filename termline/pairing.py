"""Resolve page moves from locale-relative redirect tables."""

import re
from pathlib import PurePosixPath
from urllib.parse import unquote


def redirect_files(config):
    names = config.get("pairing", {}).get("redirects", [])
    if not isinstance(names, list) or any(not isinstance(n, str) or not re.fullmatch(r"[\w-][\w.-]*", n)
                                          for n in names):
        raise ValueError("Use a list of redirect filenames relative to each language prefix.")
    return {prefix.rstrip("/") + "/" + n: PurePosixPath(prefix).name.lower()
            for prefix in config.get("langs", {}) for n in names}


def page_key(url, locale=None):
    if not url.startswith("/"):
        # A relative path uses the corpus filenames exactly, including case.
        if (not locale or re.search(r"[:?#\\\x00-\x1f]", url)
                or any(not p or p.startswith(".") for p in url.split("/"))):
            return None
        return locale, url
    match = re.fullmatch(r"/([\w-]+)/docs/([^?#\\]+?)/?", url, re.I)
    if not match:
        return None
    slug = unquote(match[2]).lower()
    if any(not part or part.startswith(".") for part in slug.split("/")) or re.search(r"[\x00-\x1f\\]", slug):
        return None
    slug = slug.replace("::", "_doublecolon_").replace(":", "_colon_").replace("*", "_star_")
    return match[1].lower(), slug + "/index.md"


def parse_redirects(files):
    """Key both ends by locale and disk suffix. Conflicting targets stay unresolved."""
    links = {}
    for locale, body in files:
        for line in body.splitlines():
            if line.startswith("#"):
                continue
            fields = line.split("\t") if "\t" in line else line.split()
            if len(fields) != 2:
                continue
            old, new = (page_key(field.strip(), locale) for field in fields)
            if old and old[0] == locale:
                if old in links and links[old] != new:
                    new = None
                links[old] = new
    return links


def moved_source(suffix, local, source, links, exists):
    """After a direct miss, prefer the English move, then try the locale's moves."""
    def follow(key):
        seen = {key}
        while (key := links.get(key)) and key not in seen:
            seen.add(key)
            yield key

    def source_move(start):
        for locale, path in follow((source, start)):
            if locale != source:
                break
            if exists(path):
                return path
        return None

    found = source_move(suffix)
    if found:
        return found
    for locale, path in follow((local, suffix)):
        if locale not in {source, local}:
            break
        if exists(path):
            return path
        found = source_move(path)
        if found:
            return found
    return None
