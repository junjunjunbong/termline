"""Run termline's lifecycle hooks, the same ones a project installation gives Claude Code and Codex."""
import os
import sys

from termline import agent_hooks
from termline.project import plugin_project

if __name__ == "__main__":
    folder = os.environ["CLAUDE_PROJECT_DIR"]
    sys.exit(agent_hooks.main(["--client", "claude-code", "--project", str(plugin_project(folder)),
                               "--workspace", folder, "--plugin"]))
