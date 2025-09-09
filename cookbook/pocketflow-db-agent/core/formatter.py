"""Result formatting and visualization utilities."""
import json
import csv
import io
import logging
from typing import List, Dict, Any, Optional, Union
from dataclasses import dataclass
from enum import Enum
from datetime import datetime, date

logger = logging.getLogger(__name__)

class FormatType(Enum):
    """Available output formats."""
    JSON = "json"
    CSV = "csv"
    TABLE = "table"
    HTML = "html"
    MARKDOWN = "markdown"
    CHART = "chart"
    RAW = "raw"

@dataclass
class FormattedResult:
    """Formatted query result."""
    data: Any
    format_type: FormatType
    metadata: Dict[str, Any]
    content_type: str

class ResultFormatter:
    """Formats query results into various output formats."""
    
    def __init__(self):
        """Initialize the result formatter."""
        self.formatters = {
            FormatType.JSON: self._format_json,
            FormatType.CSV: self._format_csv,
            FormatType.TABLE: self._format_table,
            FormatType.HTML: self._format_html,
            FormatType.MARKDOWN: self._format_markdown,
            FormatType.CHART: self._format_chart,
            FormatType.RAW: self._format_raw
        }
    
    def format(self, 
               data: List[Dict[str, Any]], 
               format_type: Union[str, FormatType] = FormatType.TABLE,
               metadata: Optional[Dict[str, Any]] = None,
               options: Optional[Dict[str, Any]] = None) -> FormattedResult:
        """Format query results.
        
        Args:
            data: Query result data
            format_type: Output format
            metadata: Additional metadata
            options: Formatting options
            
        Returns:
            FormattedResult with formatted data
        """
        if isinstance(format_type, str):
            try:
                format_type = FormatType(format_type.lower())
            except ValueError:
                logger.warning(f"Unknown format type: {format_type}, using TABLE")
                format_type = FormatType.TABLE
        
        metadata = metadata or {}
        options = options or {}
        
        formatter = self.formatters.get(format_type, self._format_table)
        
        try:
            formatted_data = formatter(data, metadata, options)
            content_type = self._get_content_type(format_type)
            
            return FormattedResult(
                data=formatted_data,
                format_type=format_type,
                metadata=metadata,
                content_type=content_type
            )
        except Exception as e:
            logger.error(f"Formatting failed: {e}")
            # Fallback to raw format
            return FormattedResult(
                data=str(data),
                format_type=FormatType.RAW,
                metadata=metadata,
                content_type="text/plain"
            )
    
    def _format_json(self, 
                    data: List[Dict[str, Any]], 
                    metadata: Dict[str, Any],
                    options: Dict[str, Any]) -> str:
        """Format as JSON."""
        result = {
            "data": self._serialize_data(data),
            "metadata": metadata,
            "row_count": len(data) if data else 0
        }
        
        indent = options.get("indent", 2)
        return json.dumps(result, indent=indent, ensure_ascii=False)
    
    def _format_csv(self, 
                   data: List[Dict[str, Any]], 
                   metadata: Dict[str, Any],
                   options: Dict[str, Any]) -> str:
        """Format as CSV."""
        if not data:
            return ""
        
        output = io.StringIO()
        writer = csv.DictWriter(
            output, 
            fieldnames=data[0].keys(),
            quoting=csv.QUOTE_MINIMAL
        )
        
        # Write header
        writer.writeheader()
        
        # Write data rows
        for row in data:
            # Convert non-string values to strings
            csv_row = {}
            for key, value in row.items():
                if value is None:
                    csv_row[key] = ""
                elif isinstance(value, (datetime, date)):
                    csv_row[key] = value.isoformat()
                else:
                    csv_row[key] = str(value)
            writer.writerow(csv_row)
        
        return output.getvalue()
    
    def _format_table(self, 
                     data: List[Dict[str, Any]], 
                     metadata: Dict[str, Any],
                     options: Dict[str, Any]) -> str:
        """Format as ASCII table."""
        if not data:
            return "No data returned"
        
        try:
            from tabulate import tabulate
            
            # Convert data for tabulate
            table_data = []
            for row in data:
                table_row = []
                for value in row.values():
                    if value is None:
                        table_row.append("")
                    elif isinstance(value, (datetime, date)):
                        table_row.append(value.isoformat())
                    else:
                        table_row.append(str(value))
                table_data.append(table_row)
            
            headers = list(data[0].keys())
            table_format = options.get("table_format", "grid")
            
            table = tabulate(
                table_data, 
                headers=headers, 
                tablefmt=table_format,
                numalign="right",
                stralign="left"
            )
            
            # Add metadata if requested
            if options.get("include_metadata", False):
                meta_info = f"\nRows: {len(data)} | Columns: {len(headers)}"
                if "execution_time" in metadata:
                    meta_info += f" | Time: {metadata['execution_time']:.3f}s"
                table += meta_info
            
            return table
            
        except ImportError:
            # Fallback to simple table format
            return self._format_simple_table(data)
    
    def _format_simple_table(self, data: List[Dict[str, Any]]) -> str:
        """Simple table format without tabulate dependency."""
        if not data:
            return "No data returned"
        
        headers = list(data[0].keys())
        
        # Calculate column widths
        col_widths = {}
        for header in headers:
            col_widths[header] = len(header)
        
        for row in data:
            for header in headers:
                value_str = str(row.get(header, ""))
                col_widths[header] = max(col_widths[header], len(value_str))
        
        # Build table
        lines = []
        
        # Header row
        header_row = " | ".join(header.ljust(col_widths[header]) for header in headers)
        lines.append(header_row)
        
        # Separator
        separator = "-+-".join("-" * col_widths[header] for header in headers)
        lines.append(separator)
        
        # Data rows
        for row in data:
            data_row = " | ".join(
                str(row.get(header, "")).ljust(col_widths[header]) 
                for header in headers
            )
            lines.append(data_row)
        
        return "\n".join(lines)
    
    def _format_html(self, 
                    data: List[Dict[str, Any]], 
                    metadata: Dict[str, Any],
                    options: Dict[str, Any]) -> str:
        """Format as HTML table."""
        if not data:
            return "<p>No data returned</p>"
        
        html_parts = ['<table class="query-results">']
        
        # Table header
        headers = list(data[0].keys())
        html_parts.append("  <thead>")
        html_parts.append("    <tr>")
        for header in headers:
            html_parts.append(f"      <th>{self._escape_html(header)}</th>")
        html_parts.append("    </tr>")
        html_parts.append("  </thead>")
        
        # Table body
        html_parts.append("  <tbody>")
        for row in data:
            html_parts.append("    <tr>")
            for header in headers:
                value = row.get(header, "")
                if value is None:
                    value = ""
                elif isinstance(value, (datetime, date)):
                    value = value.isoformat()
                else:
                    value = str(value)
                html_parts.append(f"      <td>{self._escape_html(value)}</td>")
            html_parts.append("    </tr>")
        html_parts.append("  </tbody>")
        html_parts.append("</table>")
        
        # Add CSS if requested
        if options.get("include_css", False):
            css = """
<style>
.query-results {
    border-collapse: collapse;
    width: 100%;
    margin: 1em 0;
}
.query-results th, .query-results td {
    border: 1px solid #ddd;
    padding: 8px;
    text-align: left;
}
.query-results th {
    background-color: #f2f2f2;
    font-weight: bold;
}
.query-results tr:nth-child(even) {
    background-color: #f9f9f9;
}
</style>
"""
            html_parts.insert(0, css)
        
        return "\n".join(html_parts)
    
    def _format_markdown(self, 
                        data: List[Dict[str, Any]], 
                        metadata: Dict[str, Any],
                        options: Dict[str, Any]) -> str:
        """Format as Markdown table."""
        if not data:
            return "*No data returned*"
        
        headers = list(data[0].keys())
        
        # Header row
        header_row = "| " + " | ".join(headers) + " |"
        
        # Separator row
        separator_row = "| " + " | ".join("---" for _ in headers) + " |"
        
        # Data rows
        data_rows = []
        for row in data:
            values = []
            for header in headers:
                value = row.get(header, "")
                if value is None:
                    value = ""
                elif isinstance(value, (datetime, date)):
                    value = value.isoformat()
                else:
                    value = str(value).replace("|", "\\|")  # Escape pipes
                values.append(value)
            data_rows.append("| " + " | ".join(values) + " |")
        
        lines = [header_row, separator_row] + data_rows
        
        # Add metadata if requested
        if options.get("include_metadata", False):
            lines.insert(0, f"**Query Results** ({len(data)} rows)")
            lines.append("")
            if "execution_time" in metadata:
                lines.append(f"*Execution time: {metadata['execution_time']:.3f}s*")
        
        return "\n".join(lines)
    
    def _format_chart(self, 
                     data: List[Dict[str, Any]], 
                     metadata: Dict[str, Any],
                     options: Dict[str, Any]) -> Dict[str, Any]:
        """Format as chart data (for visualization)."""
        if not data:
            return {"error": "No data for chart"}
        
        chart_type = options.get("chart_type", "bar")
        
        # Find numeric columns for y-axis
        numeric_columns = []
        string_columns = []
        
        if data:
            for key, value in data[0].items():
                if isinstance(value, (int, float)):
                    numeric_columns.append(key)
                else:
                    string_columns.append(key)
        
        # Determine x and y axes
        x_axis = options.get("x_axis", string_columns[0] if string_columns else list(data[0].keys())[0])
        y_axis = options.get("y_axis", numeric_columns[0] if numeric_columns else list(data[0].keys())[1] if len(data[0]) > 1 else list(data[0].keys())[0])
        
        # Extract chart data
        chart_data = {
            "type": chart_type,
            "data": {
                "labels": [str(row.get(x_axis, "")) for row in data],
                "datasets": [{
                    "label": y_axis,
                    "data": [row.get(y_axis, 0) for row in data]
                }]
            },
            "options": {
                "responsive": True,
                "scales": {
                    "x": {"title": {"display": True, "text": x_axis}},
                    "y": {"title": {"display": True, "text": y_axis}}
                }
            }
        }
        
        return chart_data
    
    def _format_raw(self, 
                   data: List[Dict[str, Any]], 
                   metadata: Dict[str, Any],
                   options: Dict[str, Any]) -> str:
        """Format as raw string representation."""
        return str(data)
    
    def _serialize_data(self, data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Serialize data for JSON output."""
        serialized = []
        for row in data:
            serialized_row = {}
            for key, value in row.items():
                if isinstance(value, (datetime, date)):
                    serialized_row[key] = value.isoformat()
                elif isinstance(value, bytes):
                    serialized_row[key] = value.decode('utf-8', errors='replace')
                else:
                    serialized_row[key] = value
            serialized.append(serialized_row)
        return serialized
    
    def _escape_html(self, text: str) -> str:
        """Escape HTML special characters."""
        return (str(text)
                .replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace('"', "&quot;")
                .replace("'", "&#x27;"))
    
    def _get_content_type(self, format_type: FormatType) -> str:
        """Get MIME content type for format."""
        content_types = {
            FormatType.JSON: "application/json",
            FormatType.CSV: "text/csv",
            FormatType.TABLE: "text/plain",
            FormatType.HTML: "text/html",
            FormatType.MARKDOWN: "text/markdown",
            FormatType.CHART: "application/json",
            FormatType.RAW: "text/plain"
        }
        return content_types.get(format_type, "text/plain")

class ChartGenerator:
    """Generate chart configurations for data visualization."""
    
    def __init__(self):
        """Initialize chart generator."""
        self.chart_types = {
            'bar': self._create_bar_chart,
            'line': self._create_line_chart,
            'pie': self._create_pie_chart,
            'scatter': self._create_scatter_chart
        }
    
    def generate(self, 
                data: List[Dict[str, Any]], 
                chart_type: str = 'bar',
                options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Generate chart configuration."""
        options = options or {}
        
        if chart_type not in self.chart_types:
            chart_type = 'bar'
        
        generator = self.chart_types[chart_type]
        return generator(data, options)
    
    def _create_bar_chart(self, data: List[Dict[str, Any]], options: Dict[str, Any]) -> Dict[str, Any]:
        """Create bar chart configuration."""
        return {
            "type": "bar",
            "data": self._extract_chart_data(data, options),
            "options": {
                "responsive": True,
                "plugins": {
                    "title": {
                        "display": True,
                        "text": options.get("title", "Bar Chart")
                    }
                }
            }
        }
    
    def _create_line_chart(self, data: List[Dict[str, Any]], options: Dict[str, Any]) -> Dict[str, Any]:
        """Create line chart configuration."""
        return {
            "type": "line",
            "data": self._extract_chart_data(data, options),
            "options": {
                "responsive": True,
                "plugins": {
                    "title": {
                        "display": True,
                        "text": options.get("title", "Line Chart")
                    }
                }
            }
        }
    
    def _create_pie_chart(self, data: List[Dict[str, Any]], options: Dict[str, Any]) -> Dict[str, Any]:
        """Create pie chart configuration."""
        chart_data = self._extract_chart_data(data, options)
        
        return {
            "type": "pie",
            "data": {
                "labels": chart_data["labels"],
                "datasets": [{
                    "data": chart_data["datasets"][0]["data"],
                    "backgroundColor": self._generate_colors(len(chart_data["labels"]))
                }]
            },
            "options": {
                "responsive": True,
                "plugins": {
                    "title": {
                        "display": True,
                        "text": options.get("title", "Pie Chart")
                    }
                }
            }
        }
    
    def _create_scatter_chart(self, data: List[Dict[str, Any]], options: Dict[str, Any]) -> Dict[str, Any]:
        """Create scatter chart configuration."""
        return {
            "type": "scatter",
            "data": self._extract_scatter_data(data, options),
            "options": {
                "responsive": True,
                "plugins": {
                    "title": {
                        "display": True,
                        "text": options.get("title", "Scatter Chart")
                    }
                }
            }
        }
    
    def _extract_chart_data(self, data: List[Dict[str, Any]], options: Dict[str, Any]) -> Dict[str, Any]:
        """Extract data for standard charts."""
        if not data:
            return {"labels": [], "datasets": []}
        
        keys = list(data[0].keys())
        x_key = options.get("x_axis", keys[0])
        y_key = options.get("y_axis", keys[1] if len(keys) > 1 else keys[0])
        
        return {
            "labels": [str(row.get(x_key, "")) for row in data],
            "datasets": [{
                "label": y_key,
                "data": [row.get(y_key, 0) for row in data]
            }]
        }
    
    def _extract_scatter_data(self, data: List[Dict[str, Any]], options: Dict[str, Any]) -> Dict[str, Any]:
        """Extract data for scatter plots."""
        if not data:
            return {"datasets": []}
        
        keys = list(data[0].keys())
        x_key = options.get("x_axis", keys[0])
        y_key = options.get("y_axis", keys[1] if len(keys) > 1 else keys[0])
        
        scatter_data = []
        for row in data:
            scatter_data.append({
                "x": row.get(x_key, 0),
                "y": row.get(y_key, 0)
            })
        
        return {
            "datasets": [{
                "label": f"{x_key} vs {y_key}",
                "data": scatter_data
            }]
        }
    
    def _generate_colors(self, count: int) -> List[str]:
        """Generate colors for charts."""
        colors = [
            "#FF6384", "#36A2EB", "#FFCE56", "#4BC0C0", 
            "#9966FF", "#FF9F40", "#FF6384", "#C9CBCF"
        ]
        return colors[:count] + colors * (count // len(colors))