"""Present expected command and filesystem errors on one line."""
import os


def plain_error(exc):
    if isinstance(exc, OSError):
        if isinstance(exc, FileNotFoundError) and exc.filename and os.path.basename(exc.filename) == "termline.toml":
            return "No termline project here. Run the start command first."
        detail = exc.strerror or str(exc)
        if exc.filename:
            detail += " (" + os.fsdecode(exc.filename) + ")"
    else:
        detail = str(exc)
    return " ".join(detail.splitlines()) or "The command could not finish."
