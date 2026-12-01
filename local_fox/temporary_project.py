"""
Temporary projects: a folder opened without setting it up. Local Fox writes nothing into it; the AI's tools can read
and change its files as in a set-up project.

The tools config and the instructions are kept in Local Fox's memory and are gone when the project closes. The tools
get the config itself as JSON in MCP_TOOLS_CONFIG_JSON (ollmcp-generic-tools 1.0.3 and later), so no config file is
written anywhere, and the model gets Local Fox's temporary instructions (templates/temporary-instructions.md), which
leave out saving plans: a temporary project has no folder of its own for them, and a user who wants a plan asks for it.
The conversations are not saved, and the folder is not added to the recent projects.

A folder that is set up already can be opened as a temporary project too, without its configuration: its Local Fox
folder (with its tools config, instructions, plans and saved conversations) is forbidden to the tools, so that the
temporary session neither reads nor changes the project's own setup. The user is asked first whether to open it
normally instead (ui/project_dialog.py). Drive roots, home folders and system folders are refused as in a setup.
"""
import json
from dataclasses import dataclass, field
from importlib.resources import files
from pathlib import Path

from . import tools_setup
from .filemap import LEGACY_FOLDER, PROJECT_FOLDER, mcp_json_config, project_folder

CONFIG_JSON_ENV_VAR = "MCP_TOOLS_CONFIG_JSON"
SERVER_KEY = "dev"  # The tools' server, as in the .mcp.json of a set-up project
TOOLS_NEEDED = (1, 0, 3)  # The first version of the tools that takes the config as JSON
# Without a command registry, which is a file of the project, the commands toolset could run nothing: it is left out,
# so its definitions do not take context on every request. The user can turn it on in the Project tools settings.
DISABLED_TOOLSETS = ["commands"]

@dataclass
class TemporaryProject:
    """
    A temporary project: its folder, its tools config (project_dir is the folder's absolute path, as the config is in
    no file it could be relative to) and the instructions the model gets.
    """
    folder: Path
    config: dict = field(default_factory=dict)
    instructions: str = ""

def instructions_template() -> str:
    """
    Returns Local Fox's instructions for a temporary project: the workflow of a set-up project's instructions
    without the plans saved in the project's Local Fox folder, and without the project's own commands.
    """
    return (files(__package__) / "templates" / "temporary-instructions.md").read_text(encoding="utf-8")

def setup_folders(folder: Path) -> list[Path]:
    """
    Returns the folders of an earlier setup in a folder that exist: .local-fox, .ollmcp-tools, and the folder of the
    tools config that its .mcp.json names, if it is inside the folder.
    """
    folder = Path(folder).resolve()
    found = [folder / name for name in (PROJECT_FOLDER, LEGACY_FOLDER) if (folder / name).is_dir()]
    named = mcp_json_config(folder)
    if named and named.parent.is_dir() and named.parent.resolve().is_relative_to(folder) and named.parent.resolve() != folder:
        if named.parent.resolve() not in found:
            found.append(named.parent.resolve())
    return found

def existing_setup(folder: Path) -> str | None:
    """
    Returns what of a Local Fox or tools setup a folder already has, as a sentence for the warning before it opens as
    a temporary project, or None if it has none. A set-up project can be opened normally instead.
    """
    folder = Path(folder).resolve()
    if tools_setup.is_set_up(folder):
        own = project_folder(folder).resolve()
        shown = own.relative_to(folder).as_posix() if own.is_relative_to(folder) else own.as_posix()
        return (f"This folder is set up as a project ({shown}). "
                "Opened as a temporary project, it does not use the project's tools config, instructions or saved "
                "conversations, and the AI's tools cannot reach its Local Fox folder. You can open it normally instead.")
    parts = [p.relative_to(folder).as_posix() for p in setup_folders(folder)]
    if (folder / ".mcp.json").is_file():
        parts.append(".mcp.json")
    if not parts:
        return None
    folders = len(setup_folders(folder))
    return (f"This folder has {', '.join(parts)} from an earlier setup or another application. A temporary project does "
            f"not use {'it' if len(parts) == 1 else 'them'}"
            + (f", and the AI's tools cannot reach {'that folder' if folders == 1 else 'those folders'}." if folders else "."))

def unsupported() -> str | None:
    """
    Returns why this Local Fox cannot open temporary projects, or None if it can: its bundled tools must take the config
    as JSON. Tools of an unknown version are let through; their server reports it if it cannot.
    """
    version = tools_setup.bundled_version()
    if not version:
        return "This Local Fox has no bundled tools to run a temporary project with."
    try:
        numbers = tuple(int(part) for part in version.split(".")[:3])
    except ValueError:
        return None
    if numbers < TOOLS_NEEDED:
        return (f"The bundled tools (ollmcp-generic-tools {version}) are too old for temporary projects: they need "
                f"{'.'.join(map(str, TOOLS_NEEDED))} or later.")
    return None

def create(folder: Path) -> TemporaryProject:
    """
    Returns a new temporary project for a folder, with the default tools config and instructions. Raises
    tools_setup.SetupRefused for a folder that must not be a project (tools_setup.refusal).
    """
    folder = Path(folder).resolve()
    reason = tools_setup.refusal(folder)
    if reason:
        raise tools_setup.SetupRefused(reason)
    config = {
        "project_dir": str(folder),
        "forbidden_paths": [p.relative_to(folder).as_posix() for p in setup_folders(folder)],
        "max_output_chars": tools_setup.MAX_OUTPUT_CHARS,
        "disabled_toolsets": list(DISABLED_TOOLSETS),
    }
    return TemporaryProject(folder, config, instructions_template())

def server_spec(project: TemporaryProject) -> dict:
    """
    Returns the tools' server of a temporary project, as an entry of .mcp.json would give it: 'python -m ollmcp_tools',
    which runs the bundled tools, with the config in MCP_TOOLS_CONFIG_JSON.
    """
    return {"command": "python", "args": ["-m", tools_setup.TOOLS_MODULE],
            "env": {CONFIG_JSON_ENV_VAR: json.dumps(project.config, ensure_ascii=False)}}

def config_text(project: TemporaryProject) -> str:
    """
    Returns the temporary project's tools config as text, as the settings view and the session log show a config file.
    """
    return json.dumps(project.config, indent=4, ensure_ascii=False) + "\n"
