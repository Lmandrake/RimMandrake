"""Report findings in rule prose without making them landing failures."""


def is_rule_prose(path):
    """Take a repository-relative path."""
    path = path.replace("\\", "/")
    return (path == "CLAUDE.md"
            or path.startswith("infrastructure/state/lessons/")
            or path.rsplit("/", 1)[-1] == "SKILL.md")


def warning(path, finding):
    return f"WARNING: rule prose {path}: {finding}"
