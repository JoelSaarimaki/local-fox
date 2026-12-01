"""
Tests of the user's changes to the project's tools config: the filemap's "Add path to …" actions, the
checks before writing, and the settings view's form, which keeps the settings it does not know.
"""
import json
import os

import pytest

from local_fox import tools_config

def make_project(tmp_path, **settings):
    (tmp_path / ".ollmcp-tools").mkdir()
    config = {"project_dir": "..", "forbidden_paths": [".ollmcp-tools", "secrets"], "allowed_paths": [".ollmcp-tools/context"],
              "read_only_files": [], "max_output_chars": 40000, "future_setting": 1, **settings}
    (tmp_path / ".ollmcp-tools" / "tools-config.json").write_text(json.dumps(config), encoding="utf-8")
    (tmp_path / "secrets").mkdir()
    (tmp_path / "secrets" / "key.txt").write_text("x", encoding="utf-8")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("x", encoding="utf-8")
    return tmp_path

def saved(project):
    return json.loads((project / ".ollmcp-tools" / "tools-config.json").read_text(encoding="utf-8"))

def test_actions_follow_the_paths_state(tmp_path):
    project = make_project(tmp_path)
    labels = lambda path: [label for label, _, _ in tools_config.path_actions(project, path)]
    assert labels(project / "src" / "app.py") == ["Add path to read-only", "Add path to forbidden"]
    assert labels(project / "src") == ["Add path to forbidden"]
    assert labels(project / "secrets" / "key.txt") == ["Add path to allowed", "Add path to read-only", "Add path to forbidden"]
    assert labels(project / "secrets") == ["Remove path from forbidden"]

def test_change_adds_and_removes_relative_paths(tmp_path):
    project = make_project(tmp_path)
    text = tools_config.change_path(project, "forbidden_paths", project / "src" / "app.py", True)
    assert "Added `src/app.py` to forbidden_paths" in text
    assert saved(project)["forbidden_paths"] == [".ollmcp-tools", "secrets", "src/app.py"]
    assert saved(project)["future_setting"] == 1  # Kept as it was
    tools_config.change_path(project, "forbidden_paths", project / "secrets", False)
    assert saved(project)["forbidden_paths"] == [".ollmcp-tools", "src/app.py"]
    assert "nothing was changed" in tools_config.change_path(project, "forbidden_paths", project / "secrets", False)

def test_no_actions_without_a_tools_config(tmp_path):
    assert tools_config.path_actions(tmp_path, tmp_path / "a.py") == []

def test_check_catches_wrong_kinds():
    good = {"project_dir": ".."}
    tools_config.check(good)
    for bad in ({}, {"project_dir": "..", "forbidden_paths": "secrets"}, {"project_dir": "..", "max_output_chars": "many"},
                {"project_dir": "..", "ignored_dirs": ["src/build"]}):
        with pytest.raises(tools_config.ToolsConfigError):
            tools_config.check(bad)

@pytest.fixture(scope="module")
def app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])

def test_form_keeps_the_file_and_its_changes(app, tmp_path):
    from local_fox.ui.settings_view import ToolsConfigForm
    project = make_project(tmp_path)
    path, values = tools_config.read(project)
    form = ToolsConfigForm(path, values)
    assert form.values() == values and not form.changed()
    form.fields["read_only_files"].setPlainText("README.md\n\n docs/a.md ")
    form.fields["disabled_toolsets"].setPlainText("web")
    form.fields["max_output_chars"].setText("12 000")
    changed = form.values()
    assert changed["read_only_files"] == ["README.md", "docs/a.md"]
    assert changed["disabled_toolsets"] == ["web"] and changed["max_output_chars"] == 12000
    assert "backup_folder" not in changed and changed["future_setting"] == 1

# --- The tools check a config before it is saved ---

def plain_project(tmp_path):
    """A project whose config the tools take: like make_project's, without the setting the tools do not know."""
    project = make_project(tmp_path)
    values = saved(project)
    del values["future_setting"]
    (project / ".ollmcp-tools" / "context").mkdir()
    (project / ".ollmcp-tools" / "tools-config.json").write_text(json.dumps(values), encoding="utf-8")
    return project

def test_the_tools_check_a_config_by_their_own_rules(tmp_path):
    project = plain_project(tmp_path)
    _, values = tools_config.read(project)
    assert tools_config.verify(project, values) is None
    refused = tools_config.verify(project, {**values, "allowed_paths": ["src/app.py"]})
    # The tools' rule, explained: a gitignored file is readable already, and read_only_files shows it
    assert refused.startswith("allowed_paths only makes paths inside a forbidden folder usable again")
    assert "read_only_files instead" in refused and "The tools: 'allowed_paths' must be inside a folder of 'forbidden_paths'" in refused
    assert "MCP_TOOLS_CONFIG_JSON" not in refused
    assert "unknown settings" in tools_config.verify(project, {**values, "forbiden_paths": []})
    assert tools_config.verify(project, {**values, "allowed_paths": ["src/app.py"]}, settings={"bundled_tools": False}) is None

def test_a_refused_change_from_the_filemap_is_not_written(tmp_path):
    project = plain_project(tmp_path)
    before = saved(project)
    with pytest.raises(tools_config.ToolsConfigError, match="Not changed: allowed_paths only"):
        tools_config.change_path(project, "allowed_paths", project / "src" / "app.py", True, settings={})
    assert saved(project) == before
    tools_config.change_path(project, "forbidden_paths", project / "src" / "app.py", True, settings={})
    assert saved(project)["forbidden_paths"] == [".ollmcp-tools", "secrets", "src/app.py"]

def test_the_error_of_a_traceback_is_found_and_explained():
    output = ("Traceback (most recent call last):\n  File \"common.py\", line 266, in <module>\n"
              "ValueError: The tools config of MCP_TOOLS_CONFIG_JSON: 'read_only_files' names a file that does not exist: a.md.\n")
    line = tools_config.error_line(output)
    assert line.startswith("The tools config of MCP_TOOLS_CONFIG_JSON: 'read_only_files'")
    assert tools_config.explain(line).startswith("Each file of read_only_files must exist")
    assert tools_config.explain("C:/p/tools-config.json: unknown settings ['x'].") == "C:/p/tools-config.json: unknown settings ['x']."
    assert tools_config.error_line("no error here") is None

def test_the_settings_view_does_not_save_a_config_the_tools_refuse(app, tmp_path, monkeypatch):
    from local_fox.ui.settings_view import SettingsDialog
    monkeypatch.setenv("LOCAL_FOX_CONFIG", str(tmp_path / "data" / "config.json"))
    (tmp_path / "project").mkdir()
    project = plain_project(tmp_path / "project")
    before = saved(project)
    dialog = SettingsDialog(None, project=project)
    dialog.tools_form.fields["allowed_paths"].setPlainText("src/app.py")
    dialog._save(False)
    assert "Not saved: the tools refuse this tools config" in dialog.error.text() and "read_only_files instead" in dialog.error.text()
    assert dialog.tabs.currentIndex() == 1 and saved(project) == before
    assert not (tmp_path / "data" / "config.json").exists()  # Neither tab is saved
    dialog.tools_form.fields["allowed_paths"].setPlainText(".ollmcp-tools/context")
    dialog.tools_form.fields["read_only_files"].setPlainText("src/app.py")
    dialog._save(False)
    assert saved(project)["read_only_files"] == ["src/app.py"]

def test_the_feed_says_why_the_tools_did_not_start(tmp_path):
    from local_fox.mcp_servers import Servers
    logs = tmp_path / "logs"
    logs.mkdir()
    (logs / "server-dev.log").write_text(
        "--- 2026-12-01T21:11:17 C:/p: tools\nTraceback (most recent call last):\nValueError: an earlier start's error\n"
        "--- 2026-12-01T21:12:22 C:/p: tools\nTraceback (most recent call last):\n  File \"common.py\", line 266\n"
        "ValueError: The tools config of MCP_TOOLS_CONFIG_JSON: 'allowed_paths' must be inside a folder of 'forbidden_paths', "
        "as everything else in 'project_dir' is allowed already: C:/p/a.txt.\n", encoding="utf-8")
    servers = Servers(tmp_path, logs)
    text = servers._failure("dev", {"command": "python", "args": ["-m", "ollmcp_tools"]}, ConnectionError("Connection closed"))
    assert text.startswith("The tools' server 'dev' did not start: allowed_paths only makes paths inside a forbidden folder")
    assert "\"Project tools\" tab" in text and "\"Save and clear\"" in text and "The end of its log" in text
    other = servers._failure("other", {"command": "node", "args": ["server.js"]}, ConnectionError("Connection closed"))
    assert other.startswith("The server 'other' did not start: ConnectionError")
