"""
Choosing the project: the start dialog with the recent projects, Choose folder and Temporary project, the setup
question for a folder that is not a project yet, and the temporary project question. Local Fox starts with them,
before the window, and "Open project" uses them too.

Opening is always deliberate: nothing is selected at first, Enter does nothing, and a project opens only with
Open or a double click. A folder that is not a project gets the setup question, which lists what setting it up
creates, with "Set up the project", "Open as temporary project" and Back (to the projects). "Temporary project"
asks for a folder and then what opening it as a temporary project means (temporary_project.py), warning about an
existing setup, which a set-up project can be opened with normally instead. A drive root or system folder is never
set up or opened (tools_setup.refusal). Closing a dialog (X, Esc) cancels: at the start that quits Local Fox, later
it keeps the open project.
"""
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QKeyEvent
from PySide6.QtWidgets import (QDialog, QFileDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMenu, QMessageBox,
                               QPushButton, QVBoxLayout)

from .. import APP_NAME, __version__, recent_projects, temporary_project, tools_setup
from ..config import config_path
from . import theme
from .logo import fox_pixmap

BACK = 2  # The setup question's result for Back; Accepted (1) is Create, Rejected (0) is closing it
TEMPORARY = 3  # The setup question's result for "Open as temporary project"
NORMALLY = 4  # The temporary project question's result for "Open normally", for a set-up project
DESCRIPTION = "Python-based harness for running small local models using Ollama and ollmcp-generic-tools."
def _button(text: str, slot, primary: bool = False) -> QPushButton:
    button = QPushButton(text, objectName="primary" if primary else "")
    # No default button: Enter must not open or create anything
    button.setAutoDefault(False)
    button.setDefault(False)
    button.clicked.connect(slot)
    return button

class _NoEnterDialog(QDialog):
    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            return  # Opening and creating are clicks, never an Enter by accident
        super().keyPressEvent(event)

class ProjectDialog(_NoEnterDialog):
    """
    The recent projects, Choose folder, and Open config folder (the folder of config.json, e.g. to fix it before a
    project opens). After exec() returns Accepted, chosen is the folder, and temporary whether it is to be opened as
    a temporary project ("Temporary project").
    """

    def __init__(self, parent=None, startup: bool = True):
        super().__init__(parent)
        self.chosen: Path | None = None
        self.temporary = False
        self.setWindowTitle("Choose a project")
        self.resize(860, 500)
        layout = QVBoxLayout(self)
        header = QHBoxLayout()
        header.addSpacing(14)  # The fox's dots reach its left edge, so it gets room of its own from the window's side
        fox = QLabel()
        fox.setPixmap(fox_pixmap(theme.ACCENT))
        fox.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        header.addWidget(fox)
        header.addSpacing(16)
        about = QVBoxLayout()
        about.addStretch(1)
        name = QHBoxLayout()
        name.addWidget(QLabel(APP_NAME, objectName="title"))
        name.addSpacing(6)
        name.addWidget(QLabel(__version__, objectName="version"), 0, Qt.AlignBottom)
        name.addStretch(1)
        about.addLayout(name)
        description = QLabel(DESCRIPTION)
        description.setWordWrap(True)
        about.addWidget(description)
        about.addStretch(1)
        header.addLayout(about, 1)
        layout.addLayout(header)
        layout.addSpacing(8)
        intro = QLabel("Choose a project folder where you want the local AI to run in. Local Fox will generate .mcp.json and "
                       ".local-fox folder to the project folder if they don't exist already. The generated folder is used to "
                       "store the project-specific configuration and instruction files. \"Temporary project\" opens a folder "
                       "without them: nothing is written into it, and its settings are gone when you close it.", objectName="dim")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        self.list = QListWidget()
        # Long paths are shortened in the middle, where they differ least, instead of scrolling sideways
        self.list.setTextElideMode(Qt.ElideMiddle)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._menu)
        self.list.itemDoubleClicked.connect(lambda item: self._open())
        self.list.itemSelectionChanged.connect(self._selection_changed)
        layout.addWidget(self.list, 1)
        # Shown instead of the list when it is empty: a text, not a row that could be hovered or clicked
        self.empty = QLabel("No recent projects.", objectName="dim")
        self.empty.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        layout.addWidget(self.empty, 1)
        self._fill()

        buttons = QHBoxLayout()
        buttons.addWidget(_button("Quit" if startup else "Cancel", self.reject))
        buttons.addWidget(_button("Open config folder", self._open_config_folder))
        buttons.addStretch(1)
        temporary = _button("Temporary project", self._choose_temporary)
        temporary.setToolTip("Open a folder without setting it up: Local Fox writes nothing into it, the settings are kept "
                             "in memory, and the conversations are not saved")
        buttons.addWidget(temporary)
        choose = _button("Choose folder", self._choose_folder)
        buttons.addWidget(choose)
        self.open_button = _button("Open", self._open, primary=True)
        self.open_button.setEnabled(False)
        buttons.addWidget(self.open_button)
        layout.addLayout(buttons)
        # Not the list: a list with the focus marks its first row, which would look like a choice made for the user
        choose.setFocus()

    def _fill(self) -> None:
        self.list.clear()
        projects = recent_projects.load()
        for project in projects:
            if not project.is_dir():
                state = "  (missing)"
            elif not tools_setup.is_set_up(project):
                state = "  (not set up)"
            else:
                state = ""
            item = QListWidgetItem(f"{project.name or project.as_posix()}{state}\n    {project.as_posix()}")
            item.setData(Qt.UserRole, str(project))
            item.setToolTip(str(project))
            if not project.is_dir():
                item.setFlags(Qt.NoItemFlags)  # Shown so that the user sees it is gone; removed with the menu
                item.setForeground(QColor(theme.DARK))
            self.list.addItem(item)
        self.list.setVisible(bool(projects))
        self.empty.setVisible(not projects)
        self.list.clearSelection()
        self.list.setCurrentRow(-1)

    def _selected(self) -> Path | None:
        items = self.list.selectedItems()
        return Path(items[0].data(Qt.UserRole)) if items and items[0].data(Qt.UserRole) else None

    def _selection_changed(self) -> None:
        self.open_button.setEnabled(self._selected() is not None)

    def _menu(self, point) -> None:
        item = self.list.itemAt(point)
        if not item or not item.data(Qt.UserRole):
            return
        menu = QMenu(self)
        menu.addAction("Remove from the list", lambda: (recent_projects.remove(Path(item.data(Qt.UserRole))), self._fill()))
        menu.exec(self.list.viewport().mapToGlobal(point))

    def _open(self) -> None:
        project = self._selected()
        if project:
            self.chosen = project
            self.accept()

    def _open_config_folder(self) -> None:
        folder = config_path().parent
        folder.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def _choose_folder(self, temporary: bool = False) -> None:
        start = self._selected() or (recent_projects.load() or [Path.home()])[0]
        title = "Choose the folder for a temporary project" if temporary else "Choose the project folder"
        folder = QFileDialog.getExistingDirectory(self, title, str(start if start.is_dir() else Path.home()))
        if folder:
            self.chosen = Path(folder)
            self.temporary = temporary
            self.accept()

    def _choose_temporary(self) -> None:
        self._choose_folder(temporary=True)

def _text(text: str, style: str) -> QLabel:
    """
    Returns a wrapped, selectable paragraph of the setup question.
    """
    label = QLabel(text, objectName=style)
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextSelectableByMouse)
    label.setAlignment(Qt.AlignTop | Qt.AlignLeft)
    return label

class SetupDialog(_NoEnterDialog):
    """
    The question for a folder that is not a project: what setting it up changes in existing files (on its own, in the
    accent color) and what it creates, with "Set up the project", "Open as temporary project" and "Back".
    A folder that must not be set up gets the reason and Back only. exec() returns Accepted for Create, TEMPORARY
    for a temporary project, BACK for Back, and Rejected when it is closed.
    """

    def __init__(self, project: Path, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Set up a project")
        self.resize(760, 440)
        layout = QVBoxLayout(self)
        reason = tools_setup.refusal(project)
        changed: list[str] = []
        created: list[str] = []
        if not reason and not tools_setup.bundled_version():
            reason = "This Local Fox has no bundled tools to set it up with."
        if not reason:
            try:
                changed, created = tools_setup.plan(project)
            except tools_setup.SetupRefused as error:
                reason = str(error)
        title = "This folder cannot be a project" if reason else "Set up this folder as a project?"
        layout.addWidget(QLabel(title, objectName="accent"))
        path = QLabel(project.as_posix())
        path.setTextInteractionFlags(Qt.TextSelectableByMouse)
        path.setWordWrap(True)
        layout.addWidget(path)
        layout.addSpacing(6)
        if reason:
            layout.addWidget(_text(f"{reason}\n\nGo back and choose a project's own folder.", "error"), 1)
        else:
            # A change to an existing file comes first and stands out: read as one more item of the list, it would be
            # taken for a new file, and the reason for it missed
            for change in changed:
                layout.addWidget(_text(change, "accent-text"))
            if changed:
                layout.addSpacing(6)
            listed = "\n".join(f"    {item}" for item in created)
            layout.addWidget(_text(f"Setting it up creates:\n\n{listed}\n\nThe AI's tools can then read and change the files "
                                   "in this folder and its subfolders, except the paths you forbid. Nothing is created or "
                                   "changed unless you choose \"Set up the project\".", "dim"), 1)
        buttons = QHBoxLayout()
        buttons.addWidget(_button("Back", lambda: self.done(BACK)))
        buttons.addStretch(1)
        if not reason:
            if not temporary_project.unsupported():
                temporary = _button("Open as temporary project", lambda: self.done(TEMPORARY))
                temporary.setToolTip("Open the folder without setting it up: Local Fox writes nothing into it")
                buttons.addWidget(temporary)
            buttons.addWidget(_button("Set up the project", self.accept, primary=True))
        layout.addLayout(buttons)

class TemporaryDialog(_NoEnterDialog):
    """
    The question before a folder opens as a temporary project: what that means, a warning about an existing setup
    (in the accent color), with "Open as temporary project", "Open normally" for a set-up project, and "Back". A
    folder that must not be a project, or a Local Fox whose tools cannot run one, gets the reason and Back only.
    exec() returns Accepted for a temporary project, NORMALLY, BACK, or Rejected when it is closed.
    """

    def __init__(self, folder: Path, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Temporary project")
        self.resize(760, 440)
        layout = QVBoxLayout(self)
        reason = tools_setup.refusal(folder) or temporary_project.unsupported()
        title = "This folder cannot be a project" if reason else "Open this folder as a temporary project?"
        layout.addWidget(QLabel(title, objectName="accent"))
        path = QLabel(folder.as_posix())
        path.setTextInteractionFlags(Qt.TextSelectableByMouse)
        path.setWordWrap(True)
        layout.addWidget(path)
        layout.addSpacing(6)
        set_up = False
        if reason:
            layout.addWidget(_text(f"{reason}\n\nGo back and choose a project's own folder.", "error"), 1)
        else:
            set_up = tools_setup.is_set_up(folder)
            existing = temporary_project.existing_setup(folder)
            if existing:
                layout.addWidget(_text(existing, "accent-text"))
                layout.addSpacing(6)
            layout.addWidget(_text(
                "The AI's tools can read and change the files in this folder and its subfolders, as in a set-up project. "
                "Local Fox writes nothing into it: the tools config and the instructions are kept in memory, and are gone "
                "when you close Local Fox or open another project, with the conversation, which is not saved. You can "
                "change the tools config in the settings view's \"Project tools\" tab while the project is open.\n\n"
                "The instructions do not mention plans: if you want one, ask for it and say how. The project's own "
                "commands (tests and the like) are not available, so the model cannot run them. Backups of the files the AI "
                "changes are kept outside the folder, as in a set-up project, so that its edits can be undone.", "dim"), 1)
        buttons = QHBoxLayout()
        buttons.addWidget(_button("Back", lambda: self.done(BACK)))
        buttons.addStretch(1)
        if set_up:
            buttons.addWidget(_button("Open normally", lambda: self.done(NORMALLY)))
        if not reason:
            buttons.addWidget(_button("Open as temporary project", self.accept, primary=True))
        layout.addLayout(buttons)

def choose_project(parent=None, startup: bool = True, folder: Path | None = None) -> tuple[Path, str, bool] | None:
    """
    Asks for the project: the start dialog (or the given folder first), then the setup question for a folder that is
    not a project, or the temporary project question. Returns the project, the setup's report ('' if it was a project
    already) and whether it opens as a temporary project, or None if the user closed a dialog: at the start Local Fox
    then quits, later the open project stays.
    """
    temporary = False
    while True:
        if folder is None:
            dialog = ProjectDialog(parent, startup)
            if dialog.exec() != QDialog.Accepted or dialog.chosen is None:
                return None
            folder, temporary = dialog.chosen, dialog.temporary
        folder = Path(folder).resolve()
        if not folder.is_dir():
            QMessageBox.warning(parent, APP_NAME, f"{folder.as_posix()} does not exist.")
            folder = None
            continue
        if temporary:
            answer = TemporaryDialog(folder, parent).exec()
            if answer == QDialog.Accepted:
                return folder, "", True
            if answer == NORMALLY:
                return folder, "", False
            if answer != BACK:
                return None
            folder, temporary = None, False
            continue
        if tools_setup.is_set_up(folder):
            return folder, "", False
        answer = SetupDialog(folder, parent).exec()
        if answer == BACK:
            folder = None
            continue
        if answer == TEMPORARY:
            temporary = True  # Asked again with what a temporary project means
            continue
        if answer != QDialog.Accepted:
            return None
        try:
            return folder, tools_setup.set_up(folder), False
        except Exception as error:
            QMessageBox.critical(parent, APP_NAME, f"{folder.as_posix()} was not set up: {error}")
            folder = None
