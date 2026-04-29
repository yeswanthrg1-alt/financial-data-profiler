import click
import json
from pathlib import Path
from datetime import datetime
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import track
from rich import box

from .profiler import profile_csv, profile_parquet, profile_sql
from .drift import detect_drift, format_drift_report
from .reconciler import reconcile_dataframes, format_reconciliation_report

console = Console()


@click.group()
def cli():
    """Financial Data Profiler — profile, detect drift, and reconcile datasets."""
    pass


@cli.command()
@click.argument("source", type=click.Path(exists=True))
@click.option("--output", "-o", type=click.Choice(["table", "markdown", "json"]), default="table", show_default=True)
@click.option("--save", type=click.Path(), help="Save report to file")
def profile(source, output, save):
    """Profile a CSV or Parquet file.

    Examples:\n
      python -m profiler.cli profile data/transactions.csv\n
      python -m profiler.cli profile data/accounts.parquet --output markdown --save report.md
    """
    path = Path(source)
    console.print(Panel(f"[bold cyan]Profiling[/bold cyan] {path.name}", expand=False))

    if path.suffix == ".csv":
        result = profile_csv(source)
    elif path.suffix in (".parquet", ".pq"):
        result = profile_parquet(source)
    else:
        console.print(f"[red]Unsupported file type: {path.suffix}[/red]")
        raise click.Abort()

    console.print(f"[green]{result.row_count:,} rows × {result.column_count} columns[/green]  "
                  f"| Schema hash: [dim]{result.schema_hash}[/dim]  "
                  f"| [red]{result.anomaly_count} anomalies[/red]")

    if output == "table":
        t = Table(title=f"Column Profile — {path.name}", box=box.ROUNDED, show_lines=True)
        t.add_column("Column", style="cyan", no_wrap=True)
        t.add_column("Type", style="dim")
        t.add_column("Nulls", justify="right")
        t.add_column("Unique", justify="right")
        t.add_column("Min", justify="right")
        t.add_column("Max", justify="right")
        t.add_column("Mean", justify="right")
        t.add_column("Anomalies", style="yellow")

        for col in result.columns:
            t.add_row(
                col.name,
                col.dtype,
                f"{col.null_rate:.0%}",
                f"{col.cardinality_rate:.0%}",
                str(col.min_val)[:20] if col.min_val is not None else "—",
                str(col.max_val)[:20] if col.max_val is not None else "—",
                f"{col.mean:.2f}" if col.mean is not None else "—",
                "; ".join(col.anomalies) if col.anomalies else "—",
            )
        console.print(t)

    elif output == "markdown":
        lines = [
            f"# Profile Report — `{path.name}`",
            f"**Rows:** {result.row_count:,}  |  **Columns:** {result.column_count}  |  "
            f"**Schema Hash:** `{result.schema_hash}`  |  **Anomalies:** {result.anomaly_count}\n",
            "| Column | Type | Null% | Unique% | Min | Max | Mean | Anomalies |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for col in result.columns:
            lines.append(
                f"| `{col.name}` | {col.dtype} | {col.null_rate:.0%} | {col.cardinality_rate:.0%} "
                f"| {str(col.min_val)[:15] if col.min_val is not None else '—'} "
                f"| {str(col.max_val)[:15] if col.max_val is not None else '—'} "
                f"| {f'{col.mean:.2f}' if col.mean is not None else '—'} "
                f"| {'; '.join(col.anomalies) or '—'} |"
            )
        report = "\n".join(lines)
        console.print(report)
        if save:
            Path(save).write_text(report)
            console.print(f"[green]Saved to {save}[/green]")

    elif output == "json":
        out = json.dumps({
            "source": result.source,
            "row_count": result.row_count,
            "column_count": result.column_count,
            "schema_hash": result.schema_hash,
            "profiled_at": result.profiled_at,
            "anomaly_count": result.anomaly_count,
            "columns": [vars(c) for c in result.columns],
        }, default=str, indent=2)
        console.print(out)
        if save:
            Path(save).write_text(out)


@cli.command()
@click.argument("baseline", type=click.Path(exists=True))
@click.argument("current", type=click.Path(exists=True))
@click.option("--save", type=click.Path())
def drift(baseline, current, save):
    """Detect schema and distribution drift between two datasets.

    Examples:\n
      python -m profiler.cli drift data/baseline.csv data/current.csv\n
      python -m profiler.cli drift snapshot.csv live.csv --save drift_report.md
    """
    console.print(Panel("[bold cyan]Drift Detection[/bold cyan]", expand=False))

    b = profile_csv(baseline)
    c = profile_csv(current)
    report = detect_drift(b, c)
    output = format_drift_report(report, baseline, current)

    console.print(output)
    if save:
        Path(save).write_text(output)
        console.print(f"[green]Saved to {save}[/green]")


if __name__ == "__main__":
    cli()
