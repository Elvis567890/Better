name: BOAT verify - present

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.11"

      - name: 1. Verify environment & workspace
        run: |
          echo "=== DATE & PATH ==="
          date -u
          pwd
          echo "=== PYTHON & PIP ==="
          python --version
          pip --version
          pip list
          echo "=== ROOT & TOP-LEVEL TREE ==="
          ls -la
          find . -maxdepth 3 -not -path '*/.*' -o -path './.github*' -o -path './.boat*' | sort

      - name: 2. Verify expected files & workflows
        run: |
          echo "=== EXPECTED FILES CHECK ==="
          for f in main.py bot.py requirements.txt .env .env.example README.md boat.db \
                   boat/__init__.py boat/memory.py boat/planner.py boat/brain.py boat/run_once.py \
                   boat/tools/__init__.py boat/tools/shell_tool.py boat/tools/browser_tool.py \
                   boat/tools/phone_tool.py boat/tools/gmail_tool.py boat/tools/momo_tool.py \
                   boat/tools/github_tool.py boat/tools/social_tool.py boat/tools/telegram_tool.py \
                   boat/triggers/__init__.py boat/triggers/telegram_trigger.py boat/triggers/whatsapp_trigger.py; do
            if [ -e "$f" ]; then
              size=$(wc -c < "$f" 2>/dev/null || echo "dir")
              echo "PRESENT  | $f | bytes: $size"
            else
              echo "MISSING  | $f"
            fi
          done

          echo "=== WORKFLOWS CHECK ==="
          ls -la .github/workflows 2>/dev/null || echo "No .github/workflows directory"
          ls -la github 2>/dev/null || true

      - name: 3. Verify requirements.txt & boat.db
        run: |
          echo "=== REQUIREMENTS.TXT ==="
          if [ -f requirements.txt ]; then
            cat requirements.txt
            python -m pip install --dry-run -r requirements.txt || true
          else
            echo "No requirements.txt found"
          fi

          echo "=== BOAT.DB CHECK ==="
          if [ -f boat.db ]; then
            python - <<'EOF'
          import sqlite3
          conn = sqlite3.connect("boat.db")
          cur = conn.cursor()
          tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
          print("SQLite tables in boat.db:", tables)
          for t in tables:
              cnt = cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              print(f"  - {t}: {cnt} rows")
          conn.close()
          EOF
          else
            echo "No boat.db found"
          fi

      - name: 4. Verify Python syntax & imports (skipping Telegram)
        run: |
          python - <<'EOF'
          import importlib, pathlib, py_compile, sys

          sys.path.insert(0, ".")
          py_files = sorted(pathlib.Path("boat").rglob("*.py")) if pathlib.Path("boat").exists() else []
          print(f"Found {len(py_files)} Python files under boat/")

          for p in py_files:
              try:
                  py_compile.compile(str(p), doraise=True)
                  print(f"SYNTAX OK | {p}")
              except Exception as e:
                  print(f"SYNTAX ERR | {p} -> {e}")

          modules = [
              "boat.memory",
              "boat.planner",
              "boat.tools",
              "boat.tools.shell_tool",
              "boat.tools.browser_tool",
              "boat.tools.phone_tool",
              "boat.tools.gmail_tool",
              "boat.tools.momo_tool",
              "boat.tools.github_tool",
              "boat.tools.social_tool",
              "boat.triggers.whatsapp_trigger",
              "boat.brain",
              "boat.run_once",
          ]
          for mod in modules:
              try:
                  importlib.import_module(mod)
                  print(f"IMPORT OK | {mod}")
              except Exception as e:
                  print(f"IMPORT ERR | {mod} -> {e}")
          EOF
