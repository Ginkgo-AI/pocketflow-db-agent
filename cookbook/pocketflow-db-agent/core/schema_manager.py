"""Database schema management and analysis."""
import re
import json
from typing import Dict, List, Optional, Any, Set, Tuple
from dataclasses import dataclass, field
from enum import Enum
import sqlalchemy as sa
from sqlalchemy import create_engine, MetaData, Table, Column, inspect
from sqlalchemy.exc import SQLAlchemyError
import logging

logger = logging.getLogger(__name__)

class ColumnType(Enum):
    """Database column types."""
    INTEGER = "integer"
    STRING = "string"
    TEXT = "text"
    FLOAT = "float"
    BOOLEAN = "boolean"
    DATE = "date"
    DATETIME = "datetime"
    TIMESTAMP = "timestamp"
    JSON = "json"
    BINARY = "binary"
    UNKNOWN = "unknown"

@dataclass
class ColumnSchema:
    """Schema information for a database column."""
    name: str
    type: ColumnType
    nullable: bool = True
    primary_key: bool = False
    foreign_key: Optional[str] = None
    default: Optional[Any] = None
    max_length: Optional[int] = None
    precision: Optional[int] = None
    scale: Optional[int] = None
    description: Optional[str] = None
    sample_values: List[Any] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            'name': self.name,
            'type': self.type.value,
            'nullable': self.nullable,
            'primary_key': self.primary_key,
            'foreign_key': self.foreign_key,
            'default': self.default,
            'max_length': self.max_length,
            'precision': self.precision,
            'scale': self.scale,
            'description': self.description,
            'sample_values': self.sample_values[:5]  # Limit sample values
        }

@dataclass
class TableSchema:
    """Schema information for a database table."""
    name: str
    columns: Dict[str, ColumnSchema]
    primary_keys: List[str] = field(default_factory=list)
    foreign_keys: Dict[str, str] = field(default_factory=dict)  # column -> referenced_table.column
    indexes: List[str] = field(default_factory=list)
    row_count: Optional[int] = None
    description: Optional[str] = None
    relationships: Dict[str, List[str]] = field(default_factory=dict)  # related_table -> [join_columns]
    
    def get_column(self, name: str) -> Optional[ColumnSchema]:
        """Get column by name (case-insensitive)."""
        for col_name, col_schema in self.columns.items():
            if col_name.lower() == name.lower():
                return col_schema
        return None
    
    def get_searchable_columns(self) -> List[str]:
        """Get columns suitable for text search."""
        searchable = []
        for col_name, col_schema in self.columns.items():
            if col_schema.type in [ColumnType.STRING, ColumnType.TEXT]:
                searchable.append(col_name)
        return searchable
    
    def get_numeric_columns(self) -> List[str]:
        """Get numeric columns suitable for aggregation."""
        numeric = []
        for col_name, col_schema in self.columns.items():
            if col_schema.type in [ColumnType.INTEGER, ColumnType.FLOAT]:
                numeric.append(col_name)
        return numeric
    
    def get_date_columns(self) -> List[str]:
        """Get date/time columns."""
        date_cols = []
        for col_name, col_schema in self.columns.items():
            if col_schema.type in [ColumnType.DATE, ColumnType.DATETIME, ColumnType.TIMESTAMP]:
                date_cols.append(col_name)
        return date_cols
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            'name': self.name,
            'columns': {name: col.to_dict() for name, col in self.columns.items()},
            'primary_keys': self.primary_keys,
            'foreign_keys': self.foreign_keys,
            'indexes': self.indexes,
            'row_count': self.row_count,
            'description': self.description,
            'relationships': self.relationships
        }

class SchemaManager:
    """Manages database schema information and provides context for query generation."""
    
    def __init__(self, database_url: str, cache_enabled: bool = True):
        """Initialize schema manager."""
        self.database_url = database_url
        self.cache_enabled = cache_enabled
        self._engine = None
        self._metadata = None
        self._schema_cache: Dict[str, TableSchema] = {}
        self._last_refresh = None
        
    @property
    def engine(self):
        """Get SQLAlchemy engine, creating if necessary."""
        if self._engine is None:
            self._engine = create_engine(self.database_url, echo=False)
        return self._engine
    
    @property
    def metadata(self):
        """Get SQLAlchemy metadata, creating if necessary."""
        if self._metadata is None:
            self._metadata = MetaData()
        return self._metadata
    
    def refresh_schema(self, force: bool = False) -> None:
        """Refresh schema information from database."""
        if not force and self.cache_enabled and self._schema_cache:
            logger.debug("Using cached schema information")
            return
            
        logger.info("Refreshing database schema information")
        try:
            # Clear existing cache
            self._schema_cache.clear()
            
            # Reflect database schema
            self.metadata.reflect(bind=self.engine)
            
            # Load schema for each table
            for table_name in self.metadata.tables:
                self._load_table_schema(table_name)
                
            # Analyze relationships between tables
            self._analyze_relationships()
            
            logger.info(f"Loaded schema for {len(self._schema_cache)} tables")
            
        except SQLAlchemyError as e:
            logger.error(f"Failed to refresh schema: {e}")
            raise
    
    def get_table_schema(self, table_name: str) -> Optional[TableSchema]:
        """Get schema for a specific table."""
        if not self._schema_cache:
            self.refresh_schema()
            
        # Case-insensitive lookup
        for cached_name, schema in self._schema_cache.items():
            if cached_name.lower() == table_name.lower():
                return schema
        return None
    
    def get_all_tables(self) -> Dict[str, TableSchema]:
        """Get all table schemas."""
        if not self._schema_cache:
            self.refresh_schema()
        return self._schema_cache.copy()
    
    def find_tables_by_pattern(self, pattern: str) -> List[str]:
        """Find tables matching a pattern (regex or simple text)."""
        if not self._schema_cache:
            self.refresh_schema()
            
        matching_tables = []
        pattern_lower = pattern.lower()
        
        for table_name in self._schema_cache:
            # Simple substring match
            if pattern_lower in table_name.lower():
                matching_tables.append(table_name)
            # Try regex match
            try:
                if re.search(pattern, table_name, re.IGNORECASE):
                    matching_tables.append(table_name)
            except re.error:
                pass  # Invalid regex, skip
                
        return matching_tables
    
    def find_columns_by_pattern(self, pattern: str) -> Dict[str, List[str]]:
        """Find columns matching a pattern across all tables."""
        if not self._schema_cache:
            self.refresh_schema()
            
        matching_columns = {}
        pattern_lower = pattern.lower()
        
        for table_name, table_schema in self._schema_cache.items():
            matches = []
            for column_name in table_schema.columns:
                if pattern_lower in column_name.lower():
                    matches.append(column_name)
                # Try regex match
                try:
                    if re.search(pattern, column_name, re.IGNORECASE):
                        matches.append(column_name)
                except re.error:
                    pass
            
            if matches:
                matching_columns[table_name] = matches
                
        return matching_columns
    
    def get_related_tables(self, table_name: str) -> Dict[str, List[str]]:
        """Get tables related to the specified table through foreign keys."""
        table_schema = self.get_table_schema(table_name)
        if not table_schema:
            return {}
        return table_schema.relationships.copy()
    
    def suggest_joins(self, tables: List[str]) -> List[Tuple[str, str, str]]:
        """Suggest possible joins between tables."""
        if not self._schema_cache:
            self.refresh_schema()
            
        suggestions = []
        
        for i, table1 in enumerate(tables):
            schema1 = self.get_table_schema(table1)
            if not schema1:
                continue
                
            for j, table2 in enumerate(tables[i+1:], i+1):
                schema2 = self.get_table_schema(table2)
                if not schema2:
                    continue
                
                # Check foreign key relationships
                for fk_col, fk_ref in schema1.foreign_keys.items():
                    if fk_ref.startswith(table2.lower()):
                        ref_col = fk_ref.split('.')[1] if '.' in fk_ref else fk_col
                        suggestions.append((table1, table2, f"{table1}.{fk_col} = {table2}.{ref_col}"))
                
                for fk_col, fk_ref in schema2.foreign_keys.items():
                    if fk_ref.startswith(table1.lower()):
                        ref_col = fk_ref.split('.')[1] if '.' in fk_ref else fk_col
                        suggestions.append((table2, table1, f"{table2}.{fk_col} = {table1}.{ref_col}"))
                
                # Check for common column names (potential joins)
                for col1 in schema1.columns:
                    for col2 in schema2.columns:
                        if col1.lower() == col2.lower() and col1 != col2:
                            suggestions.append((table1, table2, f"{table1}.{col1} = {table2}.{col2}"))
        
        return suggestions
    
    def get_schema_summary(self) -> Dict[str, Any]:
        """Get a summary of the database schema."""
        if not self._schema_cache:
            self.refresh_schema()
            
        summary = {
            'table_count': len(self._schema_cache),
            'tables': {},
            'total_columns': 0,
            'column_types': {},
            'relationships': 0
        }
        
        for table_name, table_schema in self._schema_cache.items():
            table_info = {
                'columns': len(table_schema.columns),
                'primary_keys': len(table_schema.primary_keys),
                'foreign_keys': len(table_schema.foreign_keys),
                'relationships': len(table_schema.relationships),
                'row_count': table_schema.row_count
            }
            summary['tables'][table_name] = table_info
            summary['total_columns'] += len(table_schema.columns)
            summary['relationships'] += len(table_schema.relationships)
            
            # Count column types
            for column in table_schema.columns.values():
                col_type = column.type.value
                summary['column_types'][col_type] = summary['column_types'].get(col_type, 0) + 1
        
        return summary
    
    def generate_schema_description(self, max_tables: int = 10) -> str:
        """Generate a human-readable description of the schema."""
        if not self._schema_cache:
            self.refresh_schema()
            
        description_parts = []
        table_count = 0
        
        for table_name, table_schema in self._schema_cache.items():
            if table_count >= max_tables:
                remaining = len(self._schema_cache) - table_count
                description_parts.append(f"... and {remaining} more tables")
                break
                
            table_desc = f"\nTable: {table_name}"
            if table_schema.description:
                table_desc += f" - {table_schema.description}"
            
            # Add column information
            columns_desc = []
            for col_name, col_schema in table_schema.columns.items():
                col_desc = f"  - {col_name} ({col_schema.type.value}"
                if not col_schema.nullable:
                    col_desc += ", NOT NULL"
                if col_schema.primary_key:
                    col_desc += ", PRIMARY KEY"
                if col_schema.foreign_key:
                    col_desc += f", FK -> {col_schema.foreign_key}"
                col_desc += ")"
                if col_schema.description:
                    col_desc += f" - {col_schema.description}"
                columns_desc.append(col_desc)
            
            table_desc += "\n" + "\n".join(columns_desc[:10])  # Limit columns shown
            if len(table_schema.columns) > 10:
                table_desc += f"\n  ... and {len(table_schema.columns) - 10} more columns"
            
            description_parts.append(table_desc)
            table_count += 1
        
        return "\n".join(description_parts)
    
    def _load_table_schema(self, table_name: str) -> None:
        """Load schema information for a specific table."""
        try:
            # Get table from metadata
            table = self.metadata.tables[table_name]
            
            # Create column schemas
            columns = {}
            primary_keys = []
            foreign_keys = {}
            
            for column in table.columns:
                col_type = self._map_column_type(column.type)
                
                col_schema = ColumnSchema(
                    name=column.name,
                    type=col_type,
                    nullable=column.nullable,
                    primary_key=column.primary_key,
                    default=column.default.arg if column.default else None,
                    max_length=getattr(column.type, 'length', None),
                    precision=getattr(column.type, 'precision', None),
                    scale=getattr(column.type, 'scale', None)
                )
                
                columns[column.name] = col_schema
                
                if column.primary_key:
                    primary_keys.append(column.name)
                
                # Check for foreign keys
                for fk in column.foreign_keys:
                    foreign_keys[column.name] = f"{fk.column.table.name}.{fk.column.name}"
                    col_schema.foreign_key = foreign_keys[column.name]
            
            # Get table row count (if possible)
            row_count = self._get_row_count(table_name)
            
            # Create table schema
            table_schema = TableSchema(
                name=table_name,
                columns=columns,
                primary_keys=primary_keys,
                foreign_keys=foreign_keys,
                row_count=row_count
            )
            
            # Get sample values for important columns
            self._populate_sample_values(table_schema)
            
            self._schema_cache[table_name] = table_schema
            
        except Exception as e:
            logger.warning(f"Failed to load schema for table {table_name}: {e}")
    
    def _map_column_type(self, sqlalchemy_type) -> ColumnType:
        """Map SQLAlchemy type to our ColumnType enum."""
        type_name = str(sqlalchemy_type).lower()
        
        if 'int' in type_name:
            return ColumnType.INTEGER
        elif 'float' in type_name or 'decimal' in type_name or 'numeric' in type_name:
            return ColumnType.FLOAT
        elif 'bool' in type_name:
            return ColumnType.BOOLEAN
        elif 'date' in type_name and 'time' in type_name:
            return ColumnType.DATETIME
        elif 'timestamp' in type_name:
            return ColumnType.TIMESTAMP
        elif 'date' in type_name:
            return ColumnType.DATE
        elif 'text' in type_name or 'clob' in type_name:
            return ColumnType.TEXT
        elif 'json' in type_name:
            return ColumnType.JSON
        elif 'char' in type_name or 'varchar' in type_name:
            return ColumnType.STRING
        elif 'blob' in type_name or 'binary' in type_name:
            return ColumnType.BINARY
        else:
            return ColumnType.UNKNOWN
    
    def _get_row_count(self, table_name: str) -> Optional[int]:
        """Get approximate row count for a table."""
        try:
            with self.engine.connect() as conn:
                result = conn.execute(sa.text(f"SELECT COUNT(*) FROM {table_name}"))
                return result.scalar()
        except Exception as e:
            logger.debug(f"Could not get row count for {table_name}: {e}")
            return None
    
    def _populate_sample_values(self, table_schema: TableSchema, max_samples: int = 5) -> None:
        """Populate sample values for table columns."""
        try:
            # Get sample rows
            query = sa.text(f"SELECT * FROM {table_schema.name} LIMIT {max_samples}")
            with self.engine.connect() as conn:
                result = conn.execute(query)
                rows = result.fetchall()
                
                for row in rows:
                    for col_name, value in zip(result.keys(), row):
                        if col_name in table_schema.columns and value is not None:
                            col_schema = table_schema.columns[col_name]
                            if value not in col_schema.sample_values:
                                col_schema.sample_values.append(value)
                            
        except Exception as e:
            logger.debug(f"Could not get sample values for {table_schema.name}: {e}")
    
    def _analyze_relationships(self) -> None:
        """Analyze and populate relationship information between tables."""
        for table_name, table_schema in self._schema_cache.items():
            relationships = {}
            
            # Analyze foreign key relationships
            for fk_col, fk_ref in table_schema.foreign_keys.items():
                ref_table = fk_ref.split('.')[0]
                if ref_table not in relationships:
                    relationships[ref_table] = []
                relationships[ref_table].append(fk_col)
            
            # Look for reverse relationships (tables that reference this one)
            for other_table_name, other_schema in self._schema_cache.items():
                if other_table_name == table_name:
                    continue
                    
                for fk_col, fk_ref in other_schema.foreign_keys.items():
                    if fk_ref.startswith(table_name.lower()):
                        if other_table_name not in relationships:
                            relationships[other_table_name] = []
                        relationships[other_table_name].append(f"{other_table_name}.{fk_col}")
            
            table_schema.relationships = relationships
    
    def close(self) -> None:
        """Close database connections."""
        if self._engine:
            self._engine.dispose()
            self._engine = None