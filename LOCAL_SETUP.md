# Continue development on your computer

The ZIP includes the full Python source, browser interface, tests, design documents, synthetic sample, and a generated real-demo narrative. It excludes the cloud virtual environment, browser installation, and large raw demo file; those do not need to move to your computer.

1. Extract the ZIP. Open the resulting `cs2-narrative` folder in your editor.
2. Install Python 3.12 if you do not already have Python 3.11 or newer. On Windows, enable the installer's option to add Python to PATH.
3. Open a terminal in the extracted folder and run the command for your system.

**Windows (PowerShell or Command Prompt):**

```powershell
py -3.12 start_local.py
```

**macOS or Linux:**

```bash
python3 start_local.py
```

The launcher creates `.venv`, installs the project in editable mode with its test dependencies, and starts the server. Internet access is needed for the initial dependency installation. You do not need to activate the virtual environment manually.

Open **http://127.0.0.1:8000** and select **Explore a synthetic sample**. The app and local narrative writer need no API key. Press Ctrl+C in the terminal to stop the server. If port 8000 is occupied, append `--port 8001` and open the corresponding address.

## Tests and development

Run `py -3.12 start_local.py --test` on Windows or `python3 start_local.py --test` on macOS/Linux. Without the downloaded raw fixture, the real-demo integration test is skipped; the remaining tests can run immediately. The raw fixture can be fetched using `scripts/download_test_demo.py`; see README.md for details.

The editable installation uses this source folder, so Python changes take effect when you restart the server. Browser changes appear after refreshing the page; use a hard refresh if static files are cached. If you change dependencies in `pyproject.toml`, run the launcher with `--install`.

| File | Purpose |
|---|---|
| `cs2story/parser.py` | Demo decoding and normalization |
| `cs2story/models.py` | Evidence data model |
| `cs2story/story.py` | Life boundaries, player/team selection, and local prose |
| `cs2story/writer.py` | Optional OpenAI prose polishing |
| `cs2story/server.py` | Local upload and story API |
| `cs2story/static/` | Browser interface |
| `tests/` | Domain, API, parser, and optional-writer checks |
| `DESIGN.md` | System design and evaluation plan |

If your editor asks which Python interpreter to use, select `.venv/Scripts/python.exe` on Windows or `.venv/bin/python` on macOS/Linux.

You can start a local Git repository in this folder with `git init`, `git add .`, and `git commit -m "Initial CS2 narrative prototype"`. The included `.gitignore` excludes virtual environments, downloaded demos, generated output, and `.env` files.
