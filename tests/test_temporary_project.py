"""
Tests of temporary projects: a folder opened without setting it up gets its tools config and instructions from
memory, nothing is written into it (no .mcp.json, no .local-fox, no saved conversations), an earlier setup in it is
neither used nor reachable by the tools, and folders that must not be projects are refused as in a setup.
"""
import asyncio
import importlib.util
import json
import re
from pathlib import Path

import pytest

from local_fox import config, temporary_project, tools_config, tools_setup
from local_fox import conversation as c
from local_fox.filemap import FORBIDDEN, SHOWN, Rules
from local_fox.mcp_servers import Servers, ServerTool
from local_fox.session import NotSetUp, Session

from test_session import SCHEMA, Decider, FakeClient, FakeMcp, chunk

@pytest.fixture
def folder(tmp_path) -> Path:
    folder = tmp_path / "folder"
    (folder / "src").mkdir(parents=True)
    (folder / "src" / "app.py").write_text("x = 1\n", encoding="utf-8")
    return folder

def files_in(folder: Path) -> list[str]:
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*"))

def make_temporary_session(folder: Path, replies=()) -> tuple[Session, FakeClient]:
    temp = temporary_project.create(folder)
    session = Session(dict(config.DEFAULTS), folder, Decider([]), log_dir=folder.parent / "logs", temporary=temp)
    client = FakeClient(replies)
    session.client = client
    servers = Servers(folder, folder.parent / "logs")
    servers.sessions = {"dev": FakeMcp()}
    servers.tools = [ServerTool("dev", "read_file_with_metadata", "read_file_with_metadata", "Reads a file.", SCHEMA)]
    session.servers = servers
    session.capabilities = ["completion", "tools"]
    asyncio.run(session.new_conversation())
    return session, client

def test_the_config_is_in_memory_with_the_folder_as_project_dir(folder):
    temp = temporary_project.create(folder)
    assert temp.config["project_dir"] == str(folder.resolve()) and Path(temp.config["project_dir"]).is_absolute()
    assert temp.config["forbidden_paths"] == [] and temp.config["disabled_toolsets"] == ["commands"]
    assert "instructions_file" not in temp.config and "command_registry" not in temp.config
    spec = temporary_project.server_spec(temp)
    assert tools_setup.runs_the_tools(spec)  # Runs the bundled tools like a set-up project's server
    assert json.loads(spec["env"][temporary_project.CONFIG_JSON_ENV_VAR]) == temp.config
    assert "MCP_TOOLS_CONFIG" not in spec["env"]
    assert files_in(folder) == ["src", "src/app.py"]

def test_folders_that_must_not_be_projects_are_refused(tmp_path):
    with pytest.raises(tools_setup.SetupRefused):
        temporary_project.create(Path(tmp_path.anchor))
    session = Session(dict(config.DEFAULTS), Path(tmp_path.anchor), log_dir=tmp_path / "logs",
                      temporary=temporary_project.TemporaryProject(Path(tmp_path.anchor), {"project_dir": tmp_path.anchor}))
    with pytest.raises(NotSetUp):
        asyncio.run(session.start())

def test_an_earlier_setup_is_warned_about_and_forbidden(folder):
    assert temporary_project.existing_setup(folder) is None
    (folder / ".mcp.json").write_text("{}", encoding="utf-8")
    assert "This folder has .mcp.json" in temporary_project.existing_setup(folder)
    (folder / ".local-fox").mkdir()
    (folder / ".local-fox" / "tools-config.json").write_text(json.dumps({"project_dir": ".."}), encoding="utf-8")
    assert tools_setup.is_set_up(folder)
    warning = temporary_project.existing_setup(folder)
    assert "set up as a project (.local-fox)" in warning and "open it normally instead" in warning
    temp = temporary_project.create(folder)
    assert temp.config["forbidden_paths"] == [".local-fox"]
    # The project's own config is not used: its rules come from the temporary config, which hides its folder
    rules = Rules(folder, temp.config)
    assert rules.config_path is None and rules.protected == set()
    assert rules.state(folder / ".local-fox" / "tools-config.json") == FORBIDDEN
    assert rules.state(folder / "src" / "app.py") == SHOWN

def test_a_legacy_folder_and_one_named_by_mcp_json_are_forbidden(folder):
    (folder / ".ollmcp-tools").mkdir()
    (folder / "tools").mkdir()
    (folder / ".mcp.json").write_text(json.dumps({"mcpServers": {"dev": {"env": {"MCP_TOOLS_CONFIG": "tools/tools-config.json"}}}}),
                                      encoding="utf-8")
    assert temporary_project.create(folder).config["forbidden_paths"] == [".ollmcp-tools", "tools"]

def test_the_session_gives_the_temporary_instructions_and_saves_nothing(folder):
    session, client = make_temporary_session(folder, [[chunk("Hello.", done=True)]])
    instructions = next(e for e in session.entries if e.kind == c.INSTRUCTIONS)
    assert "Local Fox's instructions for a temporary project" in instructions.title
    assert instructions.text == temporary_project.instructions_template().strip()
    assert session.messages[0]["content"].startswith(instructions.text)
    assert json.loads(session.read_tools_config()) == session.temporary.config
    asyncio.run(session.send("Hi"))
    asyncio.run(session.close())
    assert session.saved_path is None and files_in(folder) == ["src", "src/app.py"]
    assert client.requests[0]["messages"][0]["content"].startswith("# Instructions")

def test_the_session_starts_the_tools_with_the_config_given(folder):
    session, _ = make_temporary_session(folder)
    servers = session._new_servers()
    assert list(servers.given) == ["dev"]
    env = servers.given["dev"]["env"]
    assert json.loads(env[temporary_project.CONFIG_JSON_ENV_VAR]) == session.temporary.config

def test_the_tools_config_is_changed_in_memory(folder):
    temp = temporary_project.create(folder)
    path, values = tools_config.read(folder, temp)
    assert path is None and values == temp.config and values is not temp.config
    actions = tools_config.path_actions(folder, folder / "src", temp)
    assert ("Add path to forbidden", "forbidden_paths", True) in actions
    text = tools_config.change_path(folder, "forbidden_paths", folder / "src", True, temp)
    assert "temporary project's tools config" in text and temp.config["forbidden_paths"] == ["src"]
    values["project_dir"] = "elsewhere"  # The folder stays the project's: the config is in no file it could be relative to
    tools_config.write(None, values, temp)
    assert temp.config["project_dir"] == str(folder.resolve())
    assert files_in(folder) == ["src", "src/app.py"]

def test_old_bundled_tools_are_reported(monkeypatch):
    monkeypatch.setattr(tools_setup, "bundled_version", lambda: "1.0.2")
    assert "too old for temporary projects" in temporary_project.unsupported()
    monkeypatch.setattr(tools_setup, "bundled_version", lambda: "1.0.3")
    assert temporary_project.unsupported() is None
    monkeypatch.setattr(tools_setup, "bundled_version", lambda: None)
    assert "no bundled tools" in temporary_project.unsupported()

def test_the_temporary_instructions_name_only_existing_tools_and_ask_for_no_plans():
    source = (Path(importlib.util.find_spec("ollmcp_tools").origin).parent / "common.py").read_text(encoding="utf-8")
    known = set(re.findall(r'"([a-z_]+)"', source[source.index("TOOLSETS = {"):source.index("DEFAULT_MAX_OUTPUT_CHARS")]))
    text = temporary_project.instructions_template()
    named = set(re.findall(r"\*\*([a-z_]+)\*\*", text))
    assert named and named <= known
    assert not re.search(r"plan", text, re.I) and ".local-fox" not in text and "suggest_command" not in text
