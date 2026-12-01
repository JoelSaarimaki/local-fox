"""
The project's tools config (.local-fox/tools-config.json, or where .mcp.json's MCP_TOOLS_CONFIG points), as
the user changes it in Local Fox: in the settings view, and with "Add path to allowed", "Add path to read-only" and
"Add path to forbidden" in the filemap's menu.

Only the user changes it, never the model: the tools protect the file from their own tools, so that the AI
cannot lift its own limits, and Local Fox writes it only for the user's actions. The tools read it when they
start, so a change applies when Local Fox restarts them, which starts a new conversation.

The checks here are of the kinds of the values only, so that a typo is caught before the file is written. The
tools' own rules (what a path may be, which names exist) stay in ollmcp-generic-tools: before a changed config is
saved, verify lets the bundled tools load it, and a config they refuse is not saved; their message is shown,
after an explanation for the mistakes users make (explain). A server that does not start with a config changed
elsewhere shows the same in the feed. Settings Local Fox does not know are kept as they are.

A temporary project's config is in memory (temporary_project.py): it is read and changed in its TemporaryProject,
and no file is written. Its path is None where a file's path is returned.
"""
import json
import os
import re
import subprocess
from pathlib import Path

from . import tools_setup
from .filemap import Rules, tools_config_path
from .temporary_project import CONFIG_JSON_ENV_VAR, TemporaryProject

# How the tools name a config given as JSON at the start of their messages; a config file is named by its path
JSON_SOURCE = f"The tools config of {CONFIG_JSON_ENV_VAR}: "
# The tools' messages for the mistakes users make, with what to do instead, said before the tools' own message
HINTS = [
    ("'allowed_paths' must be inside a folder of 'forbidden_paths'",
     "allowed_paths only makes paths inside a forbidden folder usable again: everything else in the project is "
     "allowed already. A file that .gitignore hides can be read and changed already, when the model asks for it by its "
     "path; to show it in the file list, outlines and searches and keep it from being changed, add it to "
     "read_only_files instead."),
    ("'read_only_files' names a file that does not exist",
     "Each file of read_only_files must exist, relative to project_dir. Remove the line, or correct its path."),
]
# A line of a traceback that gives the error, e.g. "ValueError: …"
_ERROR_LINE = re.compile(r"^(?:[A-Za-z_][\w.]*)?(?:Error|Exception): (.+)$")

# The settings of the tools config, in the order of the tools' README, with how they are edited and what they do
SETTINGS = {
    "project_dir": ("str", "The project folder the tools can access, relative to the config file's own folder (a temporary "
                           "project's is its folder). Every other path here is relative to it. Required."),
    "forbidden_paths": ("paths", "Folders and files the tools never access, one per line."),
    "allowed_paths": ("paths", "Folders and files inside forbidden folders that the tools may use again, one per line. Only "
                               "for those: everything else in the project is allowed already, also files that .gitignore hides."),
    "read_only_files": ("paths", "Files the AI can read anywhere but never change, move or delete, one per line. They are shown "
                                 "in the file list, outlines and searches also when .gitignore hides them."),
    "instructions_file": ("str?", "The project instructions, which Local Fox gives the model at the start of every conversation. "
                                  "Keep it in read_only_files. Empty: instructions.md next to this config."),
    "max_output_chars": ("int?", "The largest tool response in characters (about 4 per token). Empty: 40 000; at least 2 000."),
    "gitignore_path": ("str?", "The .gitignore used by the outline and search tools. Empty: .gitignore in the project folder."),
    "command_registry": ("str?", "The command registry of the commands toolset; always protected."),
    "command_suggestions": ("str?", "Where suggest_command saves the AI's suggested commands for you to review."),
    "backup_folder": ("str?", "Where restore_file keeps its backups. Empty: a folder for the project in ~/.ollmcp-tools/backups."),
    "ignored_dirs": ("names?", "Folder names the outline and search tools skip at any depth, one per line. "
                               "Empty: node_modules, .git, build and other common build and cache folders."),
    "disabled_toolsets": ("names?", "Toolsets that are not loaded, one per line: filesystem, outline, search, git, commands, web."),
    "disabled_tools": ("names?", "Single tools that are not offered to the AI, one per line."),
}
PATH_LISTS = ("allowed_paths", "read_only_files", "forbidden_paths")

class ToolsConfigError(Exception):
    pass

def read(project: Path, temporary: TemporaryProject | None = None) -> tuple[Path | None, dict]:
    """
    Returns the path of the project's tools config and its settings. Raises ToolsConfigError if it cannot be read.
    A temporary project's path is None, and its settings are a copy, changed only by saving them.
    """
    if temporary is not None:
        return None, json.loads(json.dumps(temporary.config))
    path = tools_config_path(Path(project).resolve())
    try:
        values = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ToolsConfigError(f"The project has no tools config: {path.as_posix()}. Set the project up with /setup.") from None
    except (OSError, ValueError) as error:
        raise ToolsConfigError(f"{path.as_posix()} cannot be read: {error}") from None
    if not isinstance(values, dict):
        raise ToolsConfigError(f"{path.as_posix()} must contain a JSON object.")
    return path, values

def check(values: dict) -> None:
    """
    Checks the kinds of the known settings. Raises ToolsConfigError with what is wrong.
    """
    for key, (kind, _) in SETTINGS.items():
        value = values.get(key)
        if kind == "str" and (not isinstance(value, str) or not value.strip()):
            raise ToolsConfigError(f"'{key}' is required: a path.")
        if kind == "str?" and value is not None and not isinstance(value, str):
            raise ToolsConfigError(f"'{key}' must be a path, or empty.")
        if kind == "int?" and value is not None and (isinstance(value, bool) or not isinstance(value, int)):
            raise ToolsConfigError(f"'{key}' must be a whole number, or empty.")
        if kind in ("paths", "names?") and value is not None and (not isinstance(value, list) or not all(isinstance(v, str) for v in value)):
            raise ToolsConfigError(f"'{key}' must be a list of {'paths' if kind == 'paths' else 'names'}.")
    for name in values.get("ignored_dirs") or []:
        if "/" in name or "\\" in name:
            raise ToolsConfigError(f"'ignored_dirs' takes folder names, not paths: {name}. Forbid one folder in 'forbidden_paths' instead.")

def error_line(output: str) -> str | None:
    """
    Returns the error of the tools in their output (the last 'SomeError: …' line of a traceback), or None.
    """
    for line in reversed(output.strip().splitlines()):
        match = _ERROR_LINE.match(line.strip())
        if match:
            return match.group(1).strip()
    return None

def explain(message: str) -> str:
    """
    Returns the tools' message about a config with an explanation before it if it is a mistake users make (HINTS),
    and without the name of a config given as JSON, which says nothing to the user.
    """
    message = message.removeprefix(JSON_SOURCE).strip()
    hint = next((text for known, text in HINTS if known in message), None)
    return f"{hint}\n\nThe tools: {message}" if hint else message

def verify(project: Path, values: dict, temporary: TemporaryProject | None = None, settings: dict | None = None) -> str | None:
    """
    Lets the bundled tools load a tools config, without starting their server, and returns why they refuse it,
    explained, or None if they take it. So a change in the settings view or the filemap is checked by the tools'
    own rules before it is saved. The config is given as JSON (temporary_project.CONFIG_JSON_ENV_VAR) with
    project_dir made absolute, so nothing is written; the few checks that compare a path with the config file itself
    are left to the start. Nothing is checked without bundled tools, with the setting bundled_tools off (the start
    then runs other tools), or if the check cannot run: the start shows a refusal in the feed then.
    """
    settings = settings or {}
    command = tools_setup.check_command() if settings.get("bundled_tools", True) else None
    if command is None:
        return None
    config = dict(values)
    folder = temporary.folder if temporary is not None else tools_config_path(Path(project).resolve()).parent
    project_dir = config.get("project_dir")
    if isinstance(project_dir, str) and project_dir.strip():
        path = Path(project_dir.strip())
        config["project_dir"] = str(path if path.is_absolute() else (folder / path).resolve())
    env = {key: value for key, value in os.environ.items() if key != "MCP_TOOLS_CONFIG"}
    env.update({CONFIG_JSON_ENV_VAR: json.dumps(config, ensure_ascii=False), "PYTHONIOENCODING": "utf-8",
                # As at the start (mcp_servers.Servers._enter): the key decides whether the web toolset can be served
                tools_setup.API_KEY_ENV_VAR: str(settings.get("ollama_api_key") or "").strip()})
    try:
        result = subprocess.run(command, env=env, cwd=str(folder if folder.is_dir() else Path.home()), stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode == 0:
        return None
    return explain(error_line(result.stderr) or result.stderr.strip()[-600:] or f"The tools exited with {result.returncode}.")

def write(path: Path | None, values: dict, temporary: TemporaryProject | None = None) -> None:
    """
    Writes the tools config after checking it, keeping the order of its settings, or for a temporary project keeps
    it in memory. A temporary project's project_dir stays its folder: the config is in no file it could be relative to.
    """
    check(values)
    if temporary is not None:
        temporary.config = {**values, "project_dir": str(temporary.folder)}
        return
    path.write_text(json.dumps(values, indent=4, ensure_ascii=False) + "\n", encoding="utf-8")

def _listed(rules: Rules, values: list, target: Path) -> str | None:
    """
    Returns the entry of a path list that names the target, as it is written in the file, or None.
    """
    for value in values if isinstance(values, list) else []:
        if isinstance(value, str) and value.strip():
            path = Path(value.strip())
            if (path if path.is_absolute() else rules.base / path).resolve() == target:
                return value
    return None

def _rules(project: Path, temporary: TemporaryProject | None) -> Rules:
    return Rules(Path(project).resolve(), temporary.config if temporary is not None else None)

def path_actions(project: Path, path: Path, temporary: TemporaryProject | None = None) -> list[tuple[str, str, bool]]:
    """
    Returns what the filemap's menu offers for a path: (label, path list, add) for each list the path can be
    added to or removed from. Nothing for a project without a tools config, or a path outside the tools' folder.
    """
    try:
        _, values = read(project, temporary)
    except ToolsConfigError:
        return []
    rules = _rules(project, temporary)
    target = Path(path).resolve()
    if not target.is_relative_to(rules.base) or target == rules.base:
        return []
    actions = []
    labels = {"allowed_paths": ("Add path to allowed", "Remove path from allowed"),
              "read_only_files": ("Add path to read-only", "Remove path from read-only"),
              "forbidden_paths": ("Add path to forbidden", "Remove path from forbidden")}
    for key in PATH_LISTS:
        if key == "read_only_files" and target.is_dir():
            continue
        listed = _listed(rules, values.get(key), target) is not None
        if key == "allowed_paths" and not listed and (not rules.is_forbidden(target) or _listed(rules, values.get("forbidden_paths"), target)):
            # Allowing is for paths inside forbidden folders; a forbidden path itself is removed from forbidden_paths
            # instead, as the tools keep a path forbidden when it is both forbidden and allowed
            continue
        add_label, remove_label = labels[key]
        actions.append((remove_label if listed else add_label, key, not listed))
    return actions

def change_path(project: Path, key: str, path: Path, add: bool, temporary: TemporaryProject | None = None,
                settings: dict | None = None) -> str:
    """
    Adds a path to one of the path lists of the tools config, or removes it, and returns what was done, for the feed.
    With Local Fox's settings, the tools check the changed config first (verify); a config they refuse raises
    ToolsConfigError with their explained message, and nothing is changed.
    """
    config_path, values = read(project, temporary)
    rules = _rules(project, temporary)
    target = Path(path).resolve()
    entries = list(values.get(key) or [])
    listed = _listed(rules, entries, target)
    rel = rules.relative(target)
    if add and listed is None:
        entries.append(rel)
        done = f"Added `{rel}` to {key}"
    elif not add and listed is not None:
        entries.remove(listed)
        done = f"Removed `{listed}` from {key}"
    else:
        return f"`{rel}` is already {'in' if add else 'not in'} {key}; nothing was changed."
    values[key] = entries
    if settings is not None and (problem := verify(project, values, temporary, settings)):
        raise ToolsConfigError(f"Not changed: {problem}")
    write(config_path, values, temporary)
    where = "the temporary project's tools config" if temporary is not None else rules.relative(config_path)
    return f"{done} in {where}. The tools apply it when they restart."
