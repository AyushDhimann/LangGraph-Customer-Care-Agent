from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

import typer
from rich import print as rprint

from app.agent import LangieAgent
from app.config import ensure_api_key
from app.logger import render_logs


app = typer.Typer(add_completion=False)


@app.command()
def run(
    input_json: str = typer.Option(..., help="Path to input JSON file"),
    config_path: str = typer.Option("config/agent_config.yaml", help="Path to agent config YAML"),
    api_key: Optional[str] = typer.Option(None, help="GEMINI_API_KEY override"),
):
    if api_key:
        os.environ["GEMINI_API_KEY"] = api_key
    # API key is loaded from .env file via dotenv
    ensure_api_key()

    data = json.loads(Path(input_json).read_text(encoding="utf-8"))
    agent = LangieAgent(config_path=config_path)
    result = agent.run(data)

    render_logs(result.get("logs") or [])
    rprint("[bold green]Final Payload:[/]")
    rprint(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    app()


