from __future__ import annotations

from datetime import datetime
from typing import List

from rich.console import Console
from rich.table import Table


console = Console()


def log_stage(stage: str, ability: str, server: str, message: str) -> None:
    console.print(f"[bold cyan]{stage}[/] -> [green]{ability}[/] via [magenta]{server}[/]: {message}")


def render_logs(logs: List[str]) -> None:
    if not logs:
        return
    table = Table(title="Agent Logs")
    table.add_column("#")
    table.add_column("Message")
    for idx, msg in enumerate(logs, 1):
        table.add_row(str(idx), msg)
    console.print(table)


