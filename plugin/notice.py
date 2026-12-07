"""Return a user-visible SessionStart message within the interactive startup budget."""
import os

from termline.notice import emit
from termline.project import plugin_project

if __name__ == "__main__":
    # SessionStart systemMessage is visible in the person's transcript.
    # https://code.claude.com/docs/en/hooks#json-output
    emit(plugin_project(os.environ["CLAUDE_PROJECT_DIR"]), "/termline:review", os.environ["CLAUDE_PLUGIN_DATA"])
