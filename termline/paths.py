"""Match repository-relative path globs one component at a time."""

import fnmatch
from functools import lru_cache


@lru_cache(maxsize=8192)
def matches_glob(path, pattern):
    if not pattern:
        return not path
    segment, *rest = pattern
    tail = tuple(rest)
    if segment == "**":
        return matches_glob(path, tail) or bool(path and matches_glob(path[1:], pattern))
    return bool(path and fnmatch.fnmatchcase(path[0], segment) and matches_glob(path[1:], tail))
