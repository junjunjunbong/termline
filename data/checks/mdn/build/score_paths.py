"""Reviewer-only path conversion for eval.score, after predictions have been archived."""


def score_path(path):
    prefix, locale, rest = path.split("/", 2)
    if prefix != "files" or locale not in {"en-us", "ja", "zh-cn"} or not rest:
        raise ValueError(f"Expected a repository-relative MDN page: {path}")
    lang = "en" if locale == "en-us" else locale
    return f"content/{lang}/{rest}"


def tables_for_score(english, retained, local):
    return {
        "ko": [],
        "english": [dict(row, parent_path=score_path(row["parent_path"])) for row in english],
        "retained": [dict(row, parent_path=score_path(row["parent_path"])) for row in retained],
        "local": [dict(row, eval_path=score_path(row["eval_path"])) for row in local],
    }


def batches_for_score(batches):
    for batch in batches:
        methods = {}
        for name, original in batch["methods"].items():
            result = dict(original)
            for field in ("mentions", "spelling"):
                if field in result:
                    result[field] = [dict(row, path=score_path(row["path"])) for row in result[field]]
            methods[name] = result
        yield dict(batch, present=[score_path(p) for p in batch["present"]], methods=methods)
