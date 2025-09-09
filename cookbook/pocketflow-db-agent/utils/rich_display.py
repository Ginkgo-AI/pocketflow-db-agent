"""Rich CLI display utilities for better formatting."""
import sys
from typing import Dict, Any, List, Optional
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.syntax import Syntax
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn
from rich.prompt import Confirm
from rich.text import Text
from rich.layout import Layout
from rich.live import Live
from rich.align import Align
from rich.rule import Rule
from datetime import datetime
import json

console = Console()

class RichDisplay:
    """Enhanced display utilities using Rich library."""
    
    def __init__(self):
        """Initialize the Rich display."""
        self.console = console
    
    def print_header(self, title: str, subtitle: str = "") -> None:
        """Print a styled header."""
        header_text = Text(title, style="bold blue")
        if subtitle:
            header_text.append(f"\n{subtitle}", style="dim")
        
        panel = Panel(
            Align.center(header_text),
            style="blue",
            padding=(1, 2)
        )
        self.console.print(panel)
    
    def print_section(self, title: str) -> None:
        """Print a section separator."""
        self.console.print(Rule(f"[bold cyan]{title}[/bold cyan]"))
    
    def print_success(self, message: str, sql: str = "", metadata: Dict[str, Any] = None) -> None:
        """Print a success message with SQL and metadata."""
        # Success message
        self.console.print(f"[bold green]✅ {message}[/bold green]")
        
        # SQL query with syntax highlighting
        if sql:
            sql_panel = Panel(
                Syntax(sql, "sql", theme="monokai", line_numbers=False),
                title="[bold]Generated SQL[/bold]",
                title_align="left",
                border_style="green"
            )
            self.console.print(sql_panel)
        
        # Metadata
        if metadata:
            meta_text = []
            for key, value in metadata.items():
                if key == "execution_time":
                    meta_text.append(f"⏱️  {value:.3f}s")
                elif key == "row_count":
                    meta_text.append(f"📊 {value} rows")
                elif key == "column_count":
                    meta_text.append(f"📋 {value} columns")
            
            if meta_text:
                self.console.print(f"[dim]{' | '.join(meta_text)}[/dim]")
    
    def print_error(self, message: str, error: str = "") -> None:
        """Print an error message."""
        self.console.print(f"[bold red]❌ {message}[/bold red]")
        if error:
            error_panel = Panel(
                Text(error, style="red"),
                title="[bold red]Error Details[/bold red]",
                title_align="left",
                border_style="red"
            )
            self.console.print(error_panel)
    
    def print_warning(self, message: str, warnings: List[str] = None) -> None:
        """Print warning messages."""
        if warnings:
            warning_text = "\n".join(f"• {w}" for w in warnings)
            self.console.print(f"[bold yellow]⚠️  Warnings:[/bold yellow]")
            self.console.print(f"[yellow]{warning_text}[/yellow]")
    
    def print_table(self, data: List[Dict[str, Any]], title: str = "Results") -> None:
        """Print a formatted table."""
        if not data:
            self.console.print("[dim]No data returned[/dim]")
            return
        
        # Create Rich table
        table = Table(title=title, show_header=True, header_style="bold magenta")
        
        # Add columns
        headers = list(data[0].keys())
        for header in headers:
            table.add_column(header, style="cyan", no_wrap=False)
        
        # Add rows (limit to first 20 for readability)
        display_data = data[:20]
        for row in display_data:
            row_values = []
            for header in headers:
                value = row.get(header, "")
                if value is None:
                    value = "[dim]NULL[/dim]"
                elif isinstance(value, (datetime)):
                    value = value.isoformat()
                else:
                    value = str(value)
                row_values.append(value)
            table.add_row(*row_values)
        
        # Show truncation message if needed
        if len(data) > 20:
            table.caption = f"Showing first 20 of {len(data)} rows"
            table.caption_style = "dim"
        
        self.console.print(table)
    
    def print_json(self, data: Any, title: str = "JSON Output") -> None:
        """Print formatted JSON."""
        json_str = json.dumps(data, indent=2, ensure_ascii=False)
        syntax = Syntax(json_str, "json", theme="monokai")
        panel = Panel(syntax, title=title, border_style="blue")
        self.console.print(panel)
    
    def print_schema_summary(self, schema: Dict[str, Any]) -> None:
        """Print database schema summary."""
        # Main stats
        stats_table = Table(title="Database Schema", show_header=False)
        stats_table.add_column("Metric", style="bold cyan")
        stats_table.add_column("Value", style="green")
        
        stats_table.add_row("Tables", str(schema.get('table_count', 0)))
        stats_table.add_row("Total Columns", str(schema.get('total_columns', 0)))
        
        self.console.print(stats_table)
        
        # Table details
        if 'tables' in schema:
            tables_table = Table(title="Table Details", show_header=True)
            tables_table.add_column("Table", style="bold yellow")
            tables_table.add_column("Columns", style="cyan", justify="center")
            tables_table.add_column("Rows", style="green", justify="center")
            
            for table_name, info in schema['tables'].items():
                row_count = info.get('row_count', 'Unknown')
                tables_table.add_row(
                    table_name,
                    str(info.get('columns', 0)),
                    str(row_count) if row_count != 'unknown' else '[dim]Unknown[/dim]'
                )
            
            self.console.print(tables_table)
    
    def print_statistics(self, stats: Dict[str, Any]) -> None:
        """Print agent statistics."""
        stats_table = Table(title="Agent Statistics", show_header=False)
        stats_table.add_column("Metric", style="bold cyan")
        stats_table.add_column("Value", style="green")
        
        for key, value in stats.items():
            # Format key to be more readable
            display_key = key.replace('_', ' ').title()
            stats_table.add_row(display_key, str(value))
        
        self.console.print(stats_table)
    
    def prompt_confirm(self, message: str, default: bool = False) -> bool:
        """Rich confirmation prompt."""
        return Confirm.ask(f"[bold yellow]🤔 {message}[/bold yellow]", default=default)
    
    def prompt_input(self, message: str) -> str:
        """Rich input prompt."""
        return self.console.input(f"[bold cyan]🔍 {message}[/bold cyan] ")
    
    def print_example_header(self, number: int, query: str) -> None:
        """Print example query header."""
        header = f"Example {number}: {query}"
        self.console.print(f"\n[bold magenta]--- {header} ---[/bold magenta]")
    
    def print_separator(self, char: str = "-", length: int = 50) -> None:
        """Print a separator line."""
        self.console.print(f"[dim]{char * length}[/dim]")
    
    def show_progress(self, description: str = "Processing..."):
        """Create a progress context manager."""
        return Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TimeElapsedColumn(),
            console=self.console
        )

# Global instance for easy access
rich_display = RichDisplay()

# Convenience functions
def print_header(title: str, subtitle: str = "") -> None:
    """Print a styled header."""
    rich_display.print_header(title, subtitle)

def print_success(message: str, sql: str = "", metadata: Dict[str, Any] = None) -> None:
    """Print a success message."""
    rich_display.print_success(message, sql, metadata)

def print_error(message: str, error: str = "") -> None:
    """Print an error message."""
    rich_display.print_error(message, error)

def print_warning(message: str, warnings: List[str] = None) -> None:
    """Print warning messages."""
    rich_display.print_warning(message, warnings)

def print_table(data: List[Dict[str, Any]], title: str = "Results") -> None:
    """Print a formatted table."""
    rich_display.print_table(data, title)

def print_section(title: str) -> None:
    """Print a section separator."""
    rich_display.print_section(title)