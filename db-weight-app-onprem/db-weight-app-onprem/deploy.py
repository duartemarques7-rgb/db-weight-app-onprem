"""
deploy.py  (updated)

Config-driven deployment script for the SAP Sustainability App on Databricks.

MODES
-----
A) Classic CLI deploy (unchanged from v1/v2):
      python3 deploy.py config/config.onprem_sql.yaml --profile DEFAULT

B) Deploy from inside a Databricks UC workspace (no local IDE or CLI needed):
   Import this file as a notebook and run it.  Set the CONFIG_CONTENT widget
   to the YAML text you would normally put in the config file, and set
   WORKSPACE_DEPLOY=true.

WHAT IT DOES
------------
1. Loads the YAML config.
2. Renders app.yaml with the correct STORE_BACKEND and CONFIG_PATH env vars.
3. Copies the source tree to the workspace path.
4. Calls `databricks apps deploy` (CLI mode) OR the SDK equivalent (notebook mode).
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

import yaml

# ── App YAML template ─────────────────────────────────────────────────────────
APP_YAML_TEMPLATE = """\
command: ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]

env:
  - name: STORE_BACKEND
    value: "{store_backend}"
  - name: CONFIG_PATH
    value: "{workspace_config_path}"

# The app runtime automatically injects DATABRICKS_HOST and DATABRICKS_TOKEN,
# which are used by OnPremSQLStore to call the Secrets API.
"""

# ── Helpers ───────────────────────────────────────────────────────────────────

def load_config(path: str) -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


def render_app_yaml(cfg: dict, workspace_config_path: str) -> str:
    return APP_YAML_TEMPLATE.format(
        store_backend=cfg.get("store_backend", "onprem_sql"),
        workspace_config_path=workspace_config_path,
    )


def run(cmd: list[str], **kwargs) -> None:
    print("▶", " ".join(cmd))
    result = subprocess.run(cmd, check=True, **kwargs)
    return result


# ── CLI deploy (local machine / CI) ──────────────────────────────────────────

def deploy_cli(config_path: str, profile: str = "DEFAULT") -> None:
    cfg = load_config(config_path)
    db_cfg = cfg.get("databricks", {})
    app_name = db_cfg.get("app_name", "sap-sustainability-app")
    ws_path = db_cfg.get("workspace_path", f"/Workspace/Apps/{app_name}")
    ws_config_path = f"{ws_path}/config/config.onprem_sql.yaml"

    repo_root = Path(__file__).parent

    # 1. Write app.yaml
    app_yaml_content = render_app_yaml(cfg, ws_config_path)
    app_yaml_path = repo_root / "app.yaml"
    app_yaml_path.write_text(app_yaml_content)
    print(f"✅  Wrote {app_yaml_path}")

    # 2. Import source tree to workspace
    run([
        "databricks", "--profile", profile,
        "workspace", "import-dir",
        str(repo_root), ws_path,
        "--overwrite",
    ])
    print(f"✅  Uploaded source to {ws_path}")

    # 3. Deploy app
    run([
        "databricks", "--profile", profile,
        "apps", "deploy", app_name,
        "--source-code-path", ws_path,
    ])
    print(f"✅  App '{app_name}' deployed.")


# ── Workspace / Notebook deploy (no local CLI) ────────────────────────────────

def deploy_from_notebook(config_yaml_text: str) -> None:
    """
    Runs inside a Databricks notebook.  Uses the Databricks SDK (always
    available in UC-enabled workspaces) instead of the CLI.
    """
    from databricks.sdk import WorkspaceClient  # type: ignore
    from databricks.sdk.service.apps import AppDeployment  # type: ignore

    cfg = yaml.safe_load(config_yaml_text)
    db_cfg = cfg.get("databricks", {})
    app_name = db_cfg.get("app_name", "sap-sustainability-app")
    ws_path = db_cfg.get("workspace_path", f"/Workspace/Apps/{app_name}")
    ws_config_path = f"{ws_path}/config/config.onprem_sql.yaml"

    w = WorkspaceClient()

    # 1. Upload the config YAML to the workspace
    import base64
    encoded = base64.b64encode(config_yaml_text.encode()).decode()

    # Ensure parent directory exists
    try:
        w.workspace.mkdirs(f"{ws_path}/config")
    except Exception:
        pass

    w.workspace.import_(
        path=ws_config_path,
        content=encoded,
        format="AUTO",
        overwrite=True,
    )
    print(f"✅  Uploaded config to {ws_config_path}")

    # 2. Upload the full source tree from the notebook's working directory
    #    (assumes this script is run from the repo root inside a Databricks repo)
    repo_root = Path(__file__).parent
    for src_file in repo_root.rglob("*"):
        if src_file.is_file() and ".git" not in src_file.parts:
            rel = src_file.relative_to(repo_root)
            dest = f"{ws_path}/{rel}"
            # Ensure parent dir
            try:
                w.workspace.mkdirs(str(Path(dest).parent))
            except Exception:
                pass
            with open(src_file, "rb") as fh:
                data = base64.b64encode(fh.read()).decode()
            w.workspace.import_(
                path=dest,
                content=data,
                format="AUTO",
                overwrite=True,
            )
    print(f"✅  Uploaded source tree to {ws_path}")

    # 3. Render and upload app.yaml
    app_yaml_content = render_app_yaml(cfg, ws_config_path)
    encoded_yaml = base64.b64encode(app_yaml_content.encode()).decode()
    w.workspace.import_(
        path=f"{ws_path}/app.yaml",
        content=encoded_yaml,
        format="AUTO",
        overwrite=True,
    )
    print(f"✅  Uploaded app.yaml")

    # 4. Trigger deployment via SDK
    print(f"🚀  Deploying app '{app_name}' …")
    deployment = w.apps.deploy(
        app_name=app_name,
        app_deployment=AppDeployment(source_code_path=ws_path),
    ).result()  # .result() waits for the long-running operation
    print(f"✅  Deployment complete: {deployment}")


# ── Notebook entrypoint (when run as a Databricks notebook cell) ──────────────

def _notebook_main() -> None:
    """Called when this script is imported/run inside a Databricks notebook."""
    config_text = dbutils.widgets.get("CONFIG_CONTENT")  # noqa: F821
    if not config_text.strip():
        raise ValueError(
            "CONFIG_CONTENT widget is empty. "
            "Paste your config/config.onprem_sql.yaml contents into the widget."
        )
    deploy_from_notebook(config_text)


# ── CLI entrypoint ────────────────────────────────────────────────────────────

def _cli_main() -> None:
    parser = argparse.ArgumentParser(description="Deploy SAP Sustainability App to Databricks")
    parser.add_argument("config", help="Path to config YAML (e.g. config/config.onprem_sql.yaml)")
    parser.add_argument("--profile", default="DEFAULT", help="Databricks CLI profile")
    args = parser.parse_args()
    deploy_cli(args.config, args.profile)


# ── Detect context and dispatch ───────────────────────────────────────────────

if __name__ == "__main__":
    # Running as a plain Python script → CLI mode
    _cli_main()
else:
    # Imported inside a Databricks notebook → check for the widget
    try:
        dbutils  # noqa: F821  — defined by Databricks notebook runtime
        WORKSPACE_DEPLOY = dbutils.widgets.get("WORKSPACE_DEPLOY")  # noqa: F821
        if WORKSPACE_DEPLOY.lower() in ("true", "1", "yes"):
            _notebook_main()
    except NameError:
        # Not in a notebook context; imported as a module — that's fine
        pass
