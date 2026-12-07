"""Kept so that a SessionStart entry installed by an earlier termline version exits quietly.

termline no longer announces waiting review items when a session starts; the person sees
them when running review. Installing termline again removes the entry.
"""


def main(argv=None):
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
