# Local Fox

A harness for local AI models run with Ollama (`qwen3.6:35b` by default, see [Choosing a model](#choosing-a-model)) and the MCP tools of
[ollmcp-generic-tools](https://github.com/JoelSaarimaki/ollmcp-generic-tools). It replaces ollmcp; what it does
differently is in "How a session goes to the model" below. What each version changed is in [CHANGELOG.md](CHANGELOG.md).

![The Local Fox window: the project's files on the left, and on the right the conversation with flint:40b fixing a bug, with its tool calls, thinking and answer](docs/window.png)

Local Fox runs on Windows, MacOS and Linux.

## Prerequisites

- **Python** 3.11 or newer (Local Fox is developed with 3.14). [Installation instructions.](https://wiki.python.org/python/getting-started/BeginnersGuide/Download.html)
- **Ollama** run locally or hosted on a remote machine. [Installation instructions.](https://ollama.com/download) The default model, `qwen3.6:35b` (about 22 GB), can be downloaded with:

  ```powershell
  ollama pull qwen3.6:35b
  ```

### Choosing a model

**`qwen3.6:35b` is the default and the recommended model.** In the comparison scenarios run through Local Fox
(`tools/compare.py`, see [Comparing models through Local Fox](#comparing-models-through-local-fox)) it worked in the
mode the request asked for (answering, planning or implementing) and read the files it needed first in 14 of 14
runs, and its code passed every hidden test. It made 4 failed tool calls against flint:40b's 25, and took 44 seconds
a run against flint's 103. It is a mixture-of-experts model that uses about 3B of its 35B parameters for each token,
so it is fast even when most of it runs on the CPU, and it can see images (`read_image`). It
checks the existing plans and reviews its changes with the diff less often than flint:40b did: asking for those in
your message helps when they matter.

Other models can be chosen in the model menu at any time; pull them first with `ollama pull`.
`flint:40b`, the default before 1.1.0, does as well in the scenarios but is about twice as slow, thinks at length
and cannot see images. `gemma4:26b` (18 GB) is smaller and can see images. Local Fox also runs calls that name a tool
without its server's prefix, which some models do.

## Local development

### ollmcp-generic-tools submodule

Local Fox has the [ollmcp-generic-tools](https://github.com/JoelSaarimaki/ollmcp-generic-tools)
repository as a dependency. It is included as a [Git submodule](https://git-scm.com/book/en/v2/Git-Tools-Submodules).

Clone the repository with its submodule in one step:

```bash
git clone --recurse-submodules https://github.com/JoelSaarimaki/local-fox.git
```

If you already cloned it without the submodule, fetch it with:

```bash
git submodule update --init --recursive
```

To move the submodule to the latest commit of its default branch,
run `git submodule update --remote` and commit the change as usual.
For more, see the official [Git submodules guide](https://git-scm.com/book/en/v2/Git-Tools-Submodules).

### Installing dependencies

On Windows:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pip install .\ollmcp-generic-tools
```

On MacOS and Linux:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip install ./ollmcp-generic-tools
```

### Launching the app

On Windows:

```powershell
.venv\Scripts\python -m local_fox <path\to\project\folder>
```

On MacOS and Linux:

```sh
.venv/bin/python -m local_fox <path/to/project/folder>
```

## Tests

On Windows:

```bash
.venv\Scripts\python -m pytest
```

On MacOS and Linux:

```sh
.venv/bin/python -m pytest
```

The tests point `LOCAL_FOX_CONFIG` at a scratch file themselves (in `tests/conftest.py`), so your own `config.json` is not created or changed. When running Local Fox itself for testing (the window or the command line), set `LOCAL_FOX_CONFIG` to a scratch file for the same reason.

## Building the executable

When building the app for a particular OS, the build must happen on that OS.

### On Windows

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

Windows does not run PowerShell scripts by default, nor downloaded ones; `-ExecutionPolicy Bypass` allows
this one run. The first build creates a virtual environment, `.venv`, and downloads the dependencies
into it, which takes a few minutes; every build installs the tools again from their folder,
so the executable has their current version. The result is `dist\LocalFox\LocalFox.exe`.
The folder `dist\LocalFox` is a portable application and can be moved anywhere.

**Start `LocalFox.exe`**, optionally with a project folder as its argument. Choose your project's folder and
    "Set up the project" (see [Choosing the project](#choosing-the-project) below), then add the commands the AI
    may run, such as your tests, to `.local-fox/commands.json` (see [The bundled tools](#the-bundled-tools)).
    The context size needs no setting: Local Fox sends one with every request (`num_ctx`, 65 536 tokens by
    default, see [Settings](#settings)).

### On MacOS and Linux

```sh
sh build.sh
```

It builds into `dist/`. On macOS it creates `dist/LocalFox.app`, which you start from the Finder or the Dock,
and also `dist/LocalFox/LocalFox`, the same application unpacked, to run from a terminal. On Linux only
`dist/LocalFox/LocalFox` is created.

### Additional notes for macOS and Linux

Local Fox is developed and tested on Windows; macOS has basic support.

Started from the Finder or the Dock, an application gets only the system's PATH, so
Local Fox asks your login shell for its PATH at the start. Programs installed with e.g.
Homebrew are then found by the tools' commands and by the MCP servers of `.mcp.json`.

The settings are in `~/Library/Application Support/LocalFox` on macOS and in `~/.config/LocalFox` on Linux.

MacOS uses Qt's Fusion style, which follows Local Fox's colors as the Windows style does, and the
SF Mono or Menlo font. Copy and paste are ⌘C and ⌘V.

MacOS builds are unsigned, so MacOS blocks a built `LocalFox.app` at its first start.
Open it once with right-click → "Open", or run it from the source.

### Ollama on another computer

The model can run on another computer of your network, e.g. one with a larger GPU, while Local Fox and the
project stay on yours: only the requests to the model go there, and the tools still run here.

1.  **On the other computer**, install Ollama, pull the model, and make Ollama listen on the network. By default it
    accepts only connections from the same computer (127.0.0.1); the environment variable `OLLAMA_HOST=0.0.0.0`
    opens it to the network. Set it before Ollama starts, and start Ollama again:
    - **In a terminal**, for one run: `OLLAMA_HOST=0.0.0.0 ollama serve` (macOS, Linux), or in PowerShell
      `$env:OLLAMA_HOST="0.0.0.0"; ollama serve` (Windows).
    - **For the Ollama app**: on Windows `setx OLLAMA_HOST 0.0.0.0`, then quit and start the app; on macOS
      `launchctl setenv OLLAMA_HOST "0.0.0.0"`, then quit and start the app.
    - **For the Linux service**: `sudo systemctl edit ollama`, add `[Service]` and `Environment="OLLAMA_HOST=0.0.0.0"`,
      then `sudo systemctl restart ollama`.

    Allow incoming connections to TCP port 11434 in its firewall.
2.  **In Local Fox**, type `/host` with the other computer's address, e.g. `/host 192.168.1.20` (the port 11434 is
    added), or set `ollama_host` in the settings. It applies at once, and the conversation stays. The Ollama panel
    shows the other computer's server; it has no start or stop button, as those work only for a server on your
    computer. The model menu lists the other computer's models, and so does the settings view's model field as soon
    as the address is typed there: if that Ollama does not have the model, the feed says so and names the models it has.
    Or choose **Connect to Ollama server** in the Ollama panel below the filemap and give the address there: it
    is switched to only if Ollama answers at it.
3.  **Back to your own computer**: **Disconnect** in the Ollama panel, `/host default`, or the **Default** button
    beside `ollama_host` in the settings.

Ollama has no passwords: anyone who can reach that port can use the server. Open it only on a network you trust.

### Choosing the project

Local Fox starts by asking for the project, before the window opens:

![The start dialog: the fox logo, the name and version, the recent projects, and the "Quit", "Open config folder", "Choose folder" and "Open" buttons](docs/start-dialog.png)

- **The start dialog** shows the name and version, and lists the recent projects (missing folders dimmed; right-click to remove one from the list)
  and has **Temporary project** and **Choose folder** (next to **Open**), **Quit**, and **Open config folder** (the folder of `config.json`). Nothing is selected at first and Enter does nothing: a project opens with **Open**
  or a double click.
- **A folder that is not a project yet** gets the setup question: the folder, exactly what setting it up would
  create or change, **Set up the project**, **Open as temporary project**, and **Back** to the start dialog. A drive
  root or system folder gets only the reason and **Back**.
- **Temporary project** asks for a folder and opens it without setting it up (below).
- **Closing either dialog (X, Esc, Quit) quits Local Fox** before anything else starts.
- A folder given as an argument (`LocalFox.exe C:\...\project`) opens at once if it is a project, otherwise it
  starts with the setup question for it.
- **Open project** in the ≡ menu (and `/project`) uses the same dialogs later; closing them then keeps the
  open project.

### The bundled tools

- **Only a project is prompted.** A folder is a project when it is set up: it has a `.local-fox` folder with
  the tools config (or the `.ollmcp-tools` folder of the tools' own init). A `.mcp.json` alone does not count.
  The window only ever opens a project, and the command line refuses to start in any other folder, except a
  folder you choose to open as a [temporary project](#temporary-projects).
- **Setting up is always deliberate**: only from the setup question (above), or `--setup` on the command line.
  `/setup` (**Set up project** in the ≡ menu) creates an open project's missing files, after confirming them.
  Nothing is created before you confirm. A drive root (`C:\`, `D:\`, or a disk under `/Volumes`), the home
  folder and the folder of all homes, the application data folders (and `~/Library` on macOS), and system folders
  (Windows, Program Files, `/usr`, `/System`) are never set up. Setting up creates `.mcp.json` and the project's **`.local-fox` folder** and
  shows what to adapt next; it changes no existing file, except that a `.mcp.json` of other applications gets
  the tools' server added (the confirmation says so). The folder holds:

  | In `.local-fox` | What |
  |---|---|
  | `instructions.md` | The project instructions, given to the model at the start of every conversation |
  | `tools-config.json` | The tools' config; `instructions_file` names the instructions |
  | `commands.json` | The commands the AI may run: **empty at first**, so it runs none until you add them |
  | `commands-examples.json` | Commands for common Python, npm and Rust (cargo) projects, to copy into `commands.json`; nothing reads it |
  | `context/` | The AI's plans; the only part of the folder the tools may use |
  | `conversations/` | The saved conversations (below) |
  | `suggested-commands.json`, `.gitignore` | Commands the AI suggested; what is each person's own (plans, suggestions, conversations) |

  These are the files of the tools' own `python -m ollmcp_tools init`, which puts them in `.ollmcp-tools`. The
  tools find their config wherever `.mcp.json` points (`MCP_TOOLS_CONFIG`), so the folder can be named after
  Local Fox; the project still works in ollmcp and other clients. A project set up with the tools' init keeps
  its `.ollmcp-tools` folder, and Local Fox uses that folder for everything instead.
- **Local Fox's own instructions template**: the project instructions come from `local_fox/templates/instructions.md`
  instead of the tools' template, which is written for ollmcp. It has the same workflow (answering, planning
  and implementing modes, verifying with the listed commands), but names the tools as the model sees them
  (`edit_file`, not `dev_edit_file`), points the model to the file list that follows the instructions, tells it to
  read the project's `AGENTS.md` (if it has one) before planning or implementing, and tells it that nobody prompts it
  to continue. A project set up before keeps its file: to switch, delete its
  `instructions.md` (or merge your changes into the new template) and run `/setup`.
- **Running them**: a project's `.mcp.json` starts the tools with `python -m ollmcp_tools`, as ollmcp and other
  clients do. Local Fox runs that server with its own copy instead: from the source with the Python that runs
  Local Fox, from the executable as `LocalFox.exe --tools-server`. The file is not changed, so the project keeps
  working in other clients. The tools entry of the feed says what each server runs. Set `bundled_tools` to
  `false` to run the command of `.mcp.json` as it is, e.g. to try a development version of the tools.
- Other servers of `.mcp.json` run as they are given.

### Temporary projects

A temporary project is a folder opened without setting it up, e.g. to try something in a folder that should get
no Local Fox files. Choose **Temporary project** in the start dialog, or **Open as temporary project** in the setup
question. A question says what it means first, and the folder opens only with **Open as temporary project**.

- **Local Fox writes nothing into the folder**: no `.mcp.json` and no `.local-fox`. The AI's tools can read and
  change its files as in a set-up project.
- **The settings are kept in memory** and are gone when you close Local Fox or open another project. The tools
  config can be changed in the settings view's **Project tools** tab and with the filemap's **Add path to …**
  actions, as in a project; the tools get it when they start (in `MCP_TOOLS_CONFIG_JSON`, from
  ollmcp-generic-tools 1.0.3 on), so no config file is written anywhere.
- **The instructions** are Local Fox's own for a temporary project (`local_fox/templates/temporary-instructions.md`):
  the workflow of a project's instructions without saved plans, as there is no folder for them. They neither ask
  for plans nor rule them out: if you want a plan, ask for one and say how.
- **Not available**: the project's own commands (the `commands` toolset is off, as there is no `commands.json`;
  it can be turned on in **Project tools** for a registry elsewhere), saved conversations, and the recent projects
  list. The backups of the files the AI changes are kept in the tools' backup folder outside the folder, as in a
  set-up project, so that its edits can be undone after the project closes.
- **A folder that is set up already** can be opened as a temporary project too: the question warns about it and
  offers **Open normally**. Opened as a temporary project, the project's own tools config, instructions and saved
  conversations are not used, and the tools cannot reach its `.local-fox` (or `.ollmcp-tools`) folder.
- The window's title and the project name say **(temporary)**. `/setup` sets the folder up and opens it as a
  project, without the temporary project's settings.
- Drive roots, home folders and system folders are refused as in a setup.

## The window

- **Top bar**: the version and three dropdowns for the session: the model, the context size (4 096 tokens
  doubled up to the model's maximum; `/context <size>` sets any other), and the CPU threads Ollama runs the model
  with ("threads auto / 16" when Ollama chooses them on a computer with 16 processors; 1 up to the computer's
  processors, the last marked "(all)", to choose from; for Ollama on another computer only "auto" is listed, and
  `/threads <n>` sets any number). Ollama loads the model again with new threads on the next request (about 20 seconds
  for gemma4:26b). Fewer threads use less of the CPU, so
  the computer stays cooler and quieter, without limiting other programs; the model may get slower, the more so
  the more of it runs on the CPU. Measured with gemma4:26b, partly on the GPU, on a 16-processor laptop (2026-11-13):
  2 threads took about 25 % of the CPU and 4 threads 31–38 %, against 53–56 % with Ollama's choice of 8, and the
  replies came at 7–11 tokens a second with all of them. Ollama does not tell its own choice: there, its log showed
  8, so choosing 8 changes nothing.
  **Export** and the ≡ menu with the other commands are on the right.
- **Bottom bar**: **Clear** and **Help** on the left, and on the right how much of the context the conversation
  uses and **Send** (**Stop** while the model runs), far apart so that one is not pressed for the other. The
  filemap reaches down to it; the prompt is as wide as the feed above it.
- **Filemap** on the left: the project folder. A click on a folder opens or closes it, and a click on a file
  opens it for reading in a tab beside the feed (see **Files** below); right-click a file or
  folder for **Add path to prompt** (relative to the project folder, as the tools take paths) and **Copy path**.
  Forbidden files are darker, read-only files are marked `ro`, ignored folders are dimmed, and the files the AI
  changed in the session are orange.
- **Ollama panel** below the filemap: the address of the Ollama server; the model, with where it runs as
  `ollama ps` shows it ("77 % CPU / 23 % GPU", or "not loaded"; other loaded models are in its tooltip), or "GPU
  share unknown" when Ollama lists the model with less memory than its file takes (`ollama list`, read once per
  model): Ollama 0.40 showed a model run by its llama.cpp server as "100 % GPU" although most of it ran on the CPU; and what
  the server is doing, checked with `ollama ps` every two seconds while a server is starting or a model is loading
  for a request, otherwise every 10 seconds and whenever you return to the window: "Loading the model…" (into
  memory), "Reading the prompt…" (the long wait before a reply on the CPU), "Thinking…", "Writing…" or "Idle". It
  only knows Local Fox's own requests: another program's request shows as the model being loaded. A long model
  name or address is cut with "…" (the whole of it is in the tooltip), and the panel keeps its height.
  When Ollama on this computer does not answer, it says "Not running" and has **Start Ollama server**, which runs
  `ollama serve` for the address of `ollama_host` in a window of its own, where you see what it does and can stop
  it with Ctrl+C or by closing the window: a console window on Windows, Terminal on macOS (macOS asks once
  whether Local Fox may control Terminal), and on Linux the first of gnome-terminal, konsole, xfce4-terminal,
  x-terminal-emulator and xterm that is installed. Without a display or a terminal, on Linux, it runs hidden, with
  its output in `logs/ollama-serve.log`. It runs until Local Fox closes. Nothing starts it but the button; to keep Ollama running without Local Fox, start the
  Ollama app instead. A server that takes the connection but does not answer within 5 seconds shows as
  "Not answering".
  While an Ollama server of this computer runs, the panel has **Stop Ollama server**, e.g. to run `ollama serve`
  in a console of your own and see its output. Ollama has no command that stops its server (`ollama stop` only
  unloads a model), and a server running hidden has no console for Ctrl+C, so its process is ended: the one
  listening at the address's port, and only if it is Ollama. A server that Local Fox did not start is stopped
  after you confirm it, as other programs that use it lose it too; one that the Ollama app started may be
  started again by the app, so quit the app from its icon instead. On Linux, Ollama's installer sets the server
  up as a system service that runs as another user, which Local Fox cannot stop: use `sudo systemctl stop ollama`. Whatever the server was doing ends with it:
  a reply in progress fails, and an `ollama pull` continues where it was when run again.
  **Connect to Ollama server**, below them, asks for the address of an Ollama server that already runs, e.g. on
  another computer (the current address is filled in), and uses it if Ollama answers there, as `/host` does: the
  conversation stays, and the address is saved as `ollama_host`. If Ollama does not answer, the dialog stays open
  and says why, so that the address can be corrected. While the address is another computer's, the
  panel has **Disconnect** instead of the stop button, which goes back to this computer's Ollama (the last address
  of this computer used, or the default) and leaves the other computer's server running. Both are greyed out while
  the model runs, as its requests go to the server it started with.
- **Add path to allowed**, **Add path to read-only** and **Add path to forbidden** in the filemap's menu add the
  path to `allowed_paths` (inside a forbidden folder),
  `read_only_files` or `forbidden_paths` of the project's tools config, or remove it from there. Only you make
  these changes, never the model. The tools check the change first, and a change they refuse is not made. The
  feed says what changed and offers **Restart tools and clear**: the tools
  read their config when they start, and the model gets the tools and the filemap again in a new conversation.
- **Feed**: the instructions, filemap and tool definitions given to the model (collapsed), your prompts, the
  model's thinking and answers, and its tool calls. The **latest** tool call (with its arguments and response; an
  edit shows its changed lines), the latest thinking and the latest answer are open; when a newer one arrives, the
  one before it collapses: a tool call to one line with the tool and its main argument, thinking to its title, and
  an answer to its first two lines. Click a collapsed line to open it again; what you open stays open. Your
  prompts are always shown whole. This also keeps a long conversation quick to show.
- **Files**: a file clicked in the filemap opens in a tab after **Conversation**, above the notice bar and the
  prompt, which stay as they are. Markdown is shown rendered, and other text files, such as code, as raw text;
  the tab's tooltip has the file's path. A click on an open file shows its tab again, and **×**
  closes it. The file is read again when it changes, e.g. when the model edits it. Only you see it: nothing of it
  goes to the model. Links in Markdown open in the browser, or, to another file of the project, in a tab of their own.
  Binary files and files over 2 MB are not shown. Sending a message or a command shows the conversation again, and
  while a question waits there, its tab is marked **Conversation •**. The tabs close when another project opens.
- **Notice bar**: approvals of tool calls (**Allow**, **Allow all for this session**, **Skip**, **Stop**) and
  other decisions, such as **Larger context** when a reply stopped because the context was full.
- **Auto mode**, the checkbox beside **Send**: tool calls run without asking, and the questions that would pause
  a running turn (the `max_steps` limit, repeated reads of shortened or removed responses) are answered
  **Continue**, shown in the feed as a notice. Ticked while such a question waits, it answers it. It never sends a
  message: a turn you stop, an error, a full context, a reply stopped for repeating itself or a call that keeps
  failing the same way still ends the turn.
  It is off at every start.
- **Prompt**: Enter sends, Shift + Enter adds a line, Up and Down recall sent messages, Esc stops the model.
  **There is no queue**: while the model runs, Enter does not send (the button is **Stop**); the message stays
  in the input, and a tooltip says to stop the model (Esc) or wait. Stopping and then pressing Enter sends it.
- **Copy and paste** are the usual Ctrl + C, Ctrl + X and Ctrl + V (⌘ on macOS), and nothing is copied or pasted on its
  own. In the feed, select text with the mouse and press Ctrl + C; the selection stays while a reply streams
  in. Pasting into the prompt only inserts the text, whatever it contains (line breaks, a leading `/`): only
  Enter typed by you sends. The filemap's **Copy path** and **Add path to prompt** are the only other ways.

Commands: `/clear`, `/export`, `/instructions`, `/model [name]`, `/context [size]`, `/threads [n|auto]`, `/host [address]`, `/settings`, `/config`,
`/log`, `/setup`, `/reopen`, `/project`, `/help`.

## Settings

Every setting is in `config.json`, in `%APPDATA%\LocalFox` on Windows, `~/Library/Application Support/LocalFox`
on macOS and `~/.config/LocalFox` on Linux (or where `LOCAL_FOX_CONFIG` points); `/config` opens its folder, and
a clear reads it again.

**The settings view** (`/settings`, or **Settings** in the ≡ menu) shows the same file as a form, with what each
setting does. **Save** writes it: the model, context size, CPU threads and Ollama address apply at once, the font size from the next start, the others from the next clear.
**Save and clear** applies them all at once. A **Default** button beside each setting sets it back to its
default, and **Restore defaults** sets them all but the API key; nothing is written until you save. Its **Project tools** tab shows the open project's tools config
(`.local-fox/tools-config.json`) the same way; settings it does not know are kept, and a saved change asks
to restart the tools (Save and clear restarts them). The tools' own rules are checked by the tools: before a
changed tools config is saved, the bundled tools load it (about a second), and a config they refuse is not saved.
The view says why, with what to do instead for the common mistakes, such as a gitignored file put in
`allowed_paths` (it can be read already; `read_only_files` shows it in the file list). A config edited by hand
outside Local Fox is not checked before: the feed then says why the tools did not start.

`config.json` is created with these defaults:

| Setting | Default | |
|---|---|---|
| `ollama_host` | `http://127.0.0.1:11434` | Where Ollama runs; another computer's address for Ollama there (see [Ollama on another computer](#ollama-on-another-computer)). Applies at once; also set by `/host` (`/host default` for this computer's) |
| `ollama_api_key` | empty | Your Ollama API key for the web tools (search and fetch through ollama.com; create one at ollama.com/settings/keys). Empty: the web tools are not offered (a key in the tools' own `~/.ollmcp-tools/user-config.json` is not used). Given only to the tools' server when it starts, never to the model, and not written to the log; hidden in the settings view |
| `model` | `qwen3.6:35b` | Also set by the model menu |
| `num_ctx` | `65536` | The context size sent with every request; a larger one needs more memory and can move more of the model to the CPU |
| `num_thread` | `null` | The CPU threads Ollama runs the model with; `null`: auto, Ollama's own choice. Fewer use less of the CPU; the model may get slower. Also set for a session in the top bar or by `/threads` |
| `think` | `null` | `null`: on for models that can think; `true`, `false` or a level such as `"high"` |
| `temperature` | `null` | `null`: the model's own |
| `seed` | `null` | A fixed seed, for repeatable runs |
| `max_steps` | `null` | Model requests per turn before asking whether to continue; `null` for no limit |
| `auto_approve_tools` | `[]` | Tools that run without asking, e.g. `["read_file_with_metadata", "get_outline"]` |
| `filemap_for_model` | `true` | Whether the model gets the filemap at the start of a session |
| `filemap_max_tokens` | `2000` | A larger project is shown to the model with its folders only |
| `prompt_full_paths` | `false` | Add full paths to the prompt instead of relative ones |
| `font_size` | `10` | In points |
| `bundled_tools` | `true` | Run `python -m ollmcp_tools` servers with Local Fox's own copy of the tools |

The prompt history is in the same folder, and the logs in its `logs` folder.

## The log

Local Fox keeps one log of the current run: `logs/session.jsonl` next to `config.json`, one JSON object per line,
written as it happens, with every conversation of the run (each clear starts a new one with a `conversation`
line). The output of the MCP servers (their stderr) is in `logs/server-<key>.log`, and that of an Ollama server
started with **Start Ollama server** without a terminal (Linux without a display) in `logs/ollama-serve.log`. **Every start of Local Fox
empties them**, so after something goes wrong the log is right there and holds only that run; save a copy before
starting again if you need it. `/log` opens the `logs` folder (**Open config folder** in the ≡ menu, the folder
it is in).

Unlike the export, the log is written without asking and holds what the feed does not show:

| Event | What |
|---|---|
| `conversation` | The version, project, model, context size, all settings, and the servers with their tool counts and errors |
| `system`, `tools` | The system message (again when the instructions are reloaded) and the tool definitions as sent |
| `request` | One request to Ollama: its options and thinking setting, and the messages added since the request before |
| `reply` | The reply, thinking and tool calls as the model made them, why it stopped (`repeating` when Local Fox stopped a loop), the token counts and the durations |
| `tool` | A call by the name the model used, the tool that ran, the arguments, status, response and duration |
| `made_room` | Tool responses shortened or replaced with a note to fit the context: which, how many tokens, and the estimate after |
| `context_note` | The note added to a tool response when room was made in the context |
| `same_failures` | The turn ended because the model made the same tool call three times and it failed the same way each time |
| `cut` | Ollama's count of a request dropped without a removal, in a request that could have overflowed the context: it cut the conversation, and the turn stopped |
| `smaller_count` | Ollama's count dropped in a request far from filling the context: not a cut, but the model's chat template counting less (llama3.1 sends the tool definitions only with your message) |
| `decision` | A question to the user, the options and the choice; `auto` if auto mode answered it |
| `reopen` | A saved conversation reopened: its file and how many entries and messages it had |
| `notice`, `error`, `setting`, `close` | The notices and errors of the feed, model and context changes, the end |

The system message and the messages of the requests make up exactly what the model was given. Images are
not written, only their number.

## How a session goes to the model

- **System message**: the project instructions and the filemap, read at the start of every
  session, also after a clear, and nothing else: Local Fox has no instructions of its own besides the template
  the setup copies into the project. The instructions are the file the tools config names in `instructions_file`
  (`.local-fox/instructions.md` after setup; `instructions.md` next to the config if a config has no such
  setting); the feed's entry shows which file it is. Both are shown in the feed as collapsed entries. **Both are read again
  before the first prompt** of a conversation, so files added (or instructions edited) while the window was open
  are in it; their entries then say so. The instructions start with a line naming their file and saying the model
  already has them, so a task that asks to read them does not send it looking. After the first prompt they stay as
  the model got them (the model sees
  later changes with its tools); `/instructions` reads the instructions again when you want.
- **The tools config edited by hand**: the tools read `.local-fox/tools-config.json` only when they start. When
  the file changes outside Local Fox, the feed says so and offers **Restart tools and clear**; until then the
  tools keep the config they started with. Changes made in Local Fox (the settings view, the filemap's menu) offer
  the same. Local Fox's own filemap colors follow the file at the next clear or restart.
- **Tools**: with one server, by their own names (`read_file_with_metadata`); with several, prefixed with the
  server key (`dev_read_file_with_metadata`). A call by a name that is prefixed with a server key, or a bare name
  only one server has, runs that tool, so instructions written for ollmcp's `dev_` names still work. The feed
  shows "(ran dev:x)" when the called name was not the exact one.
- **Faulty calls get a response** the model sees: an unknown tool lists the tools, broken JSON or a missing
  required argument gets the error, a skipped call gets "The user skipped this call.", and calls stopped with Stop
  get a response too.
- **The thinking** is shown as it arrives and stays open until newer thinking arrives; as in ollmcp, it is not
  sent back to the model in later requests.
- **Images** from `read_image` are passed to models with the vision capability; for others the feed says they
  were not passed.

## When something goes wrong

Errors are shown in the feed in orange, with what to try first and the original message after it. Local Fox
recognizes these:

| What happened | What the feed suggests |
|---|---|
| The model ran out of memory (GPU or system) | A smaller context, closing other programs that use the GPU, or a smaller model |
| The model's runner process stopped | Often memory as well; where Ollama's log is |
| The model took too long to load | Asking again; a smaller context or model if it repeats |
| Ollama is not running or not reachable | Starting the Ollama app, running `ollama serve`, or **Start Ollama server** below the filemap; checking `ollama_host`. When it answers again, a notice under the error says so, after the model's check that failed is done again |
| Ollama closed the connection in the middle of a reply | Asking again; Ollama's log |
| The model is not installed, cannot call tools, or cannot think | `ollama pull`, another model, or the `think` setting |
| The tools' server stopped | **Restart tools and clear**; its log in `logs/server-<key>.log` (the model is told not to call tools until then) |
| The tools did not start, as they refuse their config | The tools' reason first, with what to do instead for the common mistakes, and correcting the config in the settings view's **Project tools** tab with **Save and clear** |

## Fitting the context

A model sees only as much of the conversation as fits in its context (`num_ctx`, 65 536 tokens by default).
Ollama does not refuse a longer request: it silently drops the oldest messages, the user's request first, and the
model goes on without knowing its task. Local Fox keeps that from happening:

- **Before every request**, it estimates the request's size (calibrated with Ollama's own counts) and leaves room
  for the reply: an eighth of the context, or one and a half times the model's longest reply in the conversation if
  that is more (at most half the context). A model that thinks at length needs it: flint:40b thought for 9 000 tokens
  while drafting a change, more than the eighth of a 64k context, and the reply was cut off with all its thinking.
  If the request would not fit, it makes room until the request takes three quarters of the room.
  Making room seldom, with a margin, matters for speed: every change to earlier messages makes Ollama process the
  whole conversation again, which took two to three minutes per request for 55 000 tokens on a laptop's CPU.
- **First, old responses are shortened** to what is still in use. A file read keeps the functions and classes that
  the conversation has named since the read (in the model's thinking and replies, the arguments of its later calls,
  or your messages); the others keep only their first line (a function's signature, with its decorators and doc comment), with the lines left out marked
  (`⋯ lines 120-180 left out ⋯`), so the model still sees what the file has and where, and can read one part again
  by its section. A Markdown document is kept whole if its path was named since, and otherwise as its headings. A
  text search keeps the matches in the files named since, and gives the line numbers of the others. Only the
  current conversation counts: what was said before "Clear" does not. Replayed on a logged session, this lost about
  a quarter less of what the model needed later than removing whole responses, for the same room. The feed marks
  such a call "(response shortened in the model's context)" and shows both what the model has and the whole response.
- **Then the parts that were named are left out too**, across all the old responses, those named longest ago
  first; the parts you named in your messages stay. On a logged session this lost 25 to 45 % less of what the model
  needed later than removing whole responses; counting the mentions or weighting them by age or by who wrote them
  did no better than this plain order.
- **Only if that is not enough**, whole responses are replaced with a short note ("Removed by Local Fox to make room
  in the context: the response of read_file_with_metadata(path='src/app.py'), about 5 900 tokens. Read it again only
  if you need its exact text, and then only the section you need: read_file_with_metadata(path='src/app.py',
  section=...)."), and the feed marks those calls "(response removed from the model's context)".
- **The order**: out-of-date reads go first, removed whole: a part of a file the model read again later (or the
  whole file), text it then edited, or a file it rewrote, moved or deleted. An edit elsewhere in the file leaves a
  read in place. Then the oldest responses, and last the latest read of each file you named in your messages (by its
  path in the project or its full path, as "Add path to prompt" writes it): you named them for the model to know.
  If even those have to go, the feed says so. Your messages, the model's replies and the latest step's tool
  responses always stay, so the model keeps its task and can read a file again.
- **The model is told when room was made**: a note at the end of the newest tool response says what was shortened
  or replaced, so it knows why older responses changed. It only says what happened and gives no instructions. The note
  is part of the response the feed shows.
- **If it still does not fit**, the request is not sent, and the feed offers **Clear**, **Export** and **Larger
  context**.
- **If the model keeps reading again what was removed or shortened** (three such calls in one turn), Local Fox asks whether to
  go on, with **Continue**, **Larger context** and **Stop**: the context is then too small for how the model works on
  the task, and each read fills it again and removes the next response. In one run, flint:40b spent 19 minutes this
  way without reading anything new.
- **If Ollama cuts the conversation anyway** (its count of a request drops although nothing was removed), the turn
  stops and the feed says so.
- **New projects limit a tool response** to 16 000 characters (`max_output_chars` in the tools config, about 4 000
  tokens; the tools' own default is 40 000), and the outline of a folder to half of that, at most 8 000 characters.

## Stopping and continuing

- **Esc or Stop** stops the turn: the reply being written, the approval being asked, or the tool call running.
  Every tool call still gets a response the model sees ("The user stopped the session before this call ran.",
  or "while this call ran; its result is unknown.").
- **An interrupted reply is marked**, in the feed and in what the model gets, so that neither takes it as
  finished: "[The user stopped this reply here.]", or "[This reply was cut off here: the context was full.]".
  A reply stopped before any text arrived is not sent to the model at all.
- **A reply that keeps repeating itself is stopped**, as "Stop" would: a line written 12 times, or the same code
  written out in 10 code blocks (in the thinking or the answer), which some models do until the context is full. It
  is marked "[Local Fox stopped this reply here: it kept repeating the same lines.]", its tool calls are not run, and
  a notice says so; your next message continues. Drafting the same code a few times is not stopped.
- **A call that keeps failing the same way ends the turn.** When the model makes a tool call again in a turn, with
  the same arguments, and it fails with the same error, its response ends with a note that it will fail again unless
  its arguments change. The third such failure ends the turn with a notice, and the calls after it in the same reply
  are not run; your next message continues. A small model once sent one failing edit four times, 15 minutes, as
  nothing in the error told it what was wrong.
- **Only your next message continues.** Local Fox never sends anything on its own; type e.g. "continue", or a
  new instruction. The model gets the whole conversation with the marks and the stopped calls' responses.

## Saved conversations

Every conversation is saved after each turn (except in a temporary project), and when the window closes or another project opens, as a file in
the project's `.local-fox/conversations` folder (forbidden to the tools, and left out of git by a `.gitignore`
of its own). When a project opens, the notice bar offers to reopen its last conversation (**Reopen it**);
**≡ > Conversations** lists all of them, and `/reopen` reopens the last one. A reopened conversation starts as a
new one, with the instructions, filemap and tools as they are now, followed by the saved messages, and goes on
being saved to the same file. A clear starts a new file. Delete the files you do not need from the folder.

## The core and its command line

The core (`local_fox` without `local_fox.ui`) needs only `ollama` and `mcp`. A small command line runs it:

```bash
.venv\Scripts\python -m local_fox.cli --project <folder> [--model qwen3.6:35b] [--context 65536] [--yes] [--verbose] [--setup | --temporary] ["first message"]
# The folder must be a project; --setup sets it up first, --temporary opens it as a temporary project (never a drive root or system folder)
```

## Comparing models through Local Fox

`tools/compare.py` runs the scenarios of ollmcp-generic-tools' `local_ai_tests/compare_scenarios.py` through the
core, with the checks and summary of its `compare_models.py`. Run it with the Python that has ollmcp installed (the
`.venv` does not). The `local_ai_tests` folder is gitignored in the tools repository, so a fresh submodule clone does
not have it: point `--tools-repo` at a full clone of ollmcp-generic-tools that does (the submodule is the default):

```bash
python tools/compare.py --models qwen3.6:35b,gemma4:26b --seeds 1,2,3
python tools/compare.py --models qwen3.6:35b --scenarios plan_new,implement_fix --tools-repo <full clone of ollmcp-generic-tools>
```

The results go to `runs/compare/<time>/`. The differences from `compare_models.py` are those of Local Fox: the
instructions and filemap are given at the start, faulty calls get a response, and no "Continue." is sent after a
stall (it is counted instead).
