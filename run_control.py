from __future__ import annotations

import os
import sys
import traceback
from datetime import datetime
from pathlib import Path


def startup_log_path() -> Path:
    app_data = os.environ.get("APPDATA")
    base = Path(app_data) / "Control" if app_data else Path.home() / ".control"
    base.mkdir(parents=True, exist_ok=True)
    return base / "startup.log"


def write_startup_log(message: str) -> None:
    try:
        with startup_log_path().open("a", encoding="utf-8") as log:
            log.write(f"[{datetime.now().isoformat(timespec='seconds')}] {message}\n")
            log.flush()
    except Exception:
        # Startup diagnostics must never prevent the app from launching.
        pass


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parent
    os.chdir(project_root)
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))

    write_startup_log(
        f"Launcher started. Executable={sys.executable}; cwd={os.getcwd()}"
    )
    try:
        from agent.desktop import main

        write_startup_log("Imported agent.desktop; entering Control main().")
        main()
        write_startup_log("Control main() returned.")
    except BaseException:
        write_startup_log("Control startup failed:\n" + traceback.format_exc())
        raise
