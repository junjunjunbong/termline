"""Read vocabulary rows with physical line numbers for merge diagnostics."""

import csv
import re

from .similarity import normalize


def read_rows(path, name, header):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        lines = stream.readlines()
    markers = [str(i) for i, line in enumerate(lines, 1)
               if re.match(r"^\s*(?:<{7,}|={7,}|>{7,})(?:\s|$)", line)]
    if markers:
        raise ValueError(f"{path.name} contains merge markers on lines {', '.join(markers)}. "
                         "Choose the intended rows, remove the markers and build again.")
    reader = csv.reader(lines, strict=True)
    try:
        fields = next(reader, [])
        required = set(header.split(","))
        optional_reviewer = name in ("proposals", "findings", "passages")
        if optional_reviewer:
            required.discard("decided_by")
        if name == "changes":
            required -= {"from_term", "lang"}
        if not required.issubset(fields):
            raise ValueError(f"{path.name} needs columns {header}")
        seen, decisions, targets = {}, {}, {}
        result = []
        while True:
            start = reader.line_num + 1
            values = next(reader, None)
            if values is None:
                break
            if not values:
                continue
            if len(values) != len(fields):
                raise ValueError(f"Malformed record in {path.name} on line {start}. "
                                 "Check its columns and quotes, then build again.")
            row = dict(zip(fields, values))
            key = row.get("id")
            if name == "terms":
                key = (row["concept_id"], row["lang"].casefold(), normalize(row["text"]))
            if name == "changes":
                # A multilingual decision has one row per retired spelling.
                scope = row.get("from_term", "")
                meta = tuple(row[k] for k in ("from_concept", "decided_by", "date", "note"))
                first, previous, scoped = decisions.setdefault(key, (start, meta, bool(scope)))
                if meta != previous or bool(scope) != scoped:
                    raise conflict(path, first, start)
                lang = row.get("lang", "")
                first, target = targets.setdefault((key, lang), (start, row["to_term"]))
                if target != row["to_term"]:
                    raise conflict(path, first, start)
                key = (key, lang, normalize(scope))
            if optional_reviewer:
                row.setdefault("decided_by", "")
            if key in seen:
                first, previous = seen[key]
                if previous != row:
                    raise conflict(path, first, start)
                continue
            seen[key] = start, row
            result.append(row)
    except csv.Error as exc:
        raise ValueError(f"{path.name} has invalid CSV on line {reader.line_num}. "
                         "Check the quotes and build again.") from exc
    return result


def conflict(path, first, second):
    return ValueError(f"{path.name} has conflicting rows on lines {first} and {second}. "
                      "Keep the intended row for this entry, then build again.")
