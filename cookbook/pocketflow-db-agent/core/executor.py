"""Query execution and result management."""
import time
import logging
from typing import List, Dict, Any, Optional, Union
from dataclasses import dataclass, field
from datetime import datetime
import sqlalchemy as sa
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from .query_analyzer import QueryType

logger = logging.getLogger(__name__)

@dataclass
class QueryResult:
    """Result of query execution."""
    success: bool
    data: Optional[List[Dict[str, Any]]] = None
    columns: Optional[List[str]] = None
    row_count: int = 0
    sql: Optional[str] = None
    error: Optional[str] = None
    execution_time: float = 0.0
    processing_time: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    # Additional fields populated by agent
    analysis: Optional[Any] = None
    generated_query: Optional[Any] = None
    validation_warnings: List[str] = field(default_factory=list)
    formatted_data: Optional[Any] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert result to dictionary."""
        return {
            'success': self.success,
            'data': self.data,
            'columns': self.columns,
            'row_count': self.row_count,
            'sql': self.sql,
            'error': self.error,
            'execution_time': self.execution_time,
            'processing_time': self.processing_time,
            'metadata': self.metadata,
            'validation_warnings': self.validation_warnings
        }

class QueryExecutor:
    """Executes SQL queries against the database."""
    
    def __init__(self, 
                 database_url: str,
                 pool_size: int = 5,
                 max_overflow: int = 10,
                 timeout: int = 30,
                 echo: bool = False):
        """Initialize the query executor.
        
        Args:
            database_url: Database connection URL
            pool_size: Connection pool size
            max_overflow: Maximum overflow connections
            timeout: Query timeout in seconds
            echo: Enable SQL query logging
        """
        self.database_url = database_url
        self.timeout = timeout
        self._engine = None
        self._pool_size = pool_size
        self._max_overflow = max_overflow
        self._echo = echo
        
    @property
    def engine(self):
        """Get SQLAlchemy engine, creating if necessary."""
        if self._engine is None:
            self._engine = create_engine(
                self.database_url,
                pool_size=self._pool_size,
                max_overflow=self._max_overflow,
                echo=self._echo,
                pool_pre_ping=True,  # Validate connections
                pool_recycle=3600    # Recycle connections after 1 hour
            )
        return self._engine
    
    def execute(self, 
               sql: str, 
               query_type: QueryType = QueryType.SELECT,
               parameters: Optional[Dict[str, Any]] = None) -> QueryResult:
        """Execute a SQL query with type awareness.
        
        Args:
            sql: SQL query to execute
            query_type: Type of query for optimization
            parameters: Query parameters
            
        Returns:
            QueryResult with execution details
        """
        start_time = time.time()
        
        try:
            logger.debug(f"Executing {query_type.value} query: {sql[:100]}...")
            
            with self.engine.connect() as conn:
                # Execute query
                result = conn.execute(text(sql), parameters or {})
                execution_time = time.time() - start_time
                
                # Handle different query types
                if query_type in [QueryType.SELECT, QueryType.ANALYTICS, QueryType.AGGREGATION]:
                    return self._handle_select_result(result, sql, execution_time)
                else:
                    return self._handle_modification_result(result, sql, execution_time)
                    
        except SQLAlchemyError as e:
            execution_time = time.time() - start_time
            logger.error(f"SQL execution failed: {e}")
            
            return QueryResult(
                success=False,
                sql=sql,
                error=str(e),
                execution_time=execution_time,
                metadata={
                    'query_type': query_type.value,
                    'error_type': type(e).__name__
                }
            )
        except Exception as e:
            execution_time = time.time() - start_time
            logger.error(f"Query execution failed: {e}")
            
            return QueryResult(
                success=False,
                sql=sql,
                error=str(e),
                execution_time=execution_time,
                metadata={'error_type': type(e).__name__}
            )
    
    def execute_raw(self, sql: str) -> QueryResult:
        """Execute raw SQL without type checking."""
        return self.execute(sql, QueryType.UNKNOWN)
    
    def execute_batch(self, queries: List[str]) -> List[QueryResult]:
        """Execute multiple queries in sequence."""
        results = []
        
        for query in queries:
            result = self.execute(query)
            results.append(result)
            
            # Stop on first error if not in transaction
            if not result.success:
                logger.warning(f"Batch execution stopped at query: {query[:50]}...")
                break
        
        return results
    
    def test_connection(self) -> bool:
        """Test database connection."""
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception as e:
            logger.error(f"Connection test failed: {e}")
            return False
    
    def get_connection_info(self) -> Dict[str, Any]:
        """Get connection information."""
        try:
            with self.engine.connect() as conn:
                # Get database info
                db_name = conn.execute(text("SELECT DATABASE()")).scalar()
                
                return {
                    'database_url': self.database_url.split('@')[1] if '@' in self.database_url else self.database_url,
                    'database_name': db_name,
                    'engine_info': str(self.engine),
                    'pool_size': self._pool_size,
                    'max_overflow': self._max_overflow
                }
        except Exception as e:
            logger.warning(f"Could not get connection info: {e}")
            return {'error': str(e)}
    
    def _handle_select_result(self, 
                             result, 
                             sql: str, 
                             execution_time: float) -> QueryResult:
        """Handle SELECT query results."""
        try:
            # Fetch all rows
            rows = result.fetchall()
            columns = list(result.keys()) if result.keys() else []
            
            # Convert to list of dictionaries
            data = []
            for row in rows:
                row_dict = {}
                for i, value in enumerate(row):
                    column_name = columns[i] if i < len(columns) else f'column_{i}'
                    # Handle different data types
                    if hasattr(value, 'isoformat'):  # datetime objects
                        row_dict[column_name] = value.isoformat()
                    else:
                        row_dict[column_name] = value
                data.append(row_dict)
            
            logger.info(f"Query executed successfully: {len(data)} rows returned in {execution_time:.3f}s")
            
            return QueryResult(
                success=True,
                data=data,
                columns=columns,
                row_count=len(data),
                sql=sql,
                execution_time=execution_time,
                metadata={
                    'query_type': 'SELECT',
                    'has_data': len(data) > 0,
                    'column_count': len(columns)
                }
            )
            
        except Exception as e:
            logger.error(f"Failed to process SELECT result: {e}")
            return QueryResult(
                success=False,
                sql=sql,
                error=f"Failed to process result: {str(e)}",
                execution_time=execution_time
            )
    
    def _handle_modification_result(self, 
                                   result, 
                                   sql: str, 
                                   execution_time: float) -> QueryResult:
        """Handle INSERT/UPDATE/DELETE query results."""
        try:
            row_count = result.rowcount
            
            logger.info(f"Modification query executed: {row_count} rows affected in {execution_time:.3f}s")
            
            return QueryResult(
                success=True,
                data=[{'rows_affected': row_count}],
                columns=['rows_affected'],
                row_count=row_count,
                sql=sql,
                execution_time=execution_time,
                metadata={
                    'query_type': 'MODIFICATION',
                    'rows_affected': row_count
                }
            )
            
        except Exception as e:
            logger.error(f"Failed to process modification result: {e}")
            return QueryResult(
                success=False,
                sql=sql,
                error=f"Failed to process result: {str(e)}",
                execution_time=execution_time
            )
    
    def close(self) -> None:
        """Close database connections."""
        if self._engine:
            self._engine.dispose()
            self._engine = None
            logger.debug("Database connections closed")

class AsyncQueryExecutor(QueryExecutor):
    """Async version of query executor for high-performance scenarios."""
    
    def __init__(self, *args, **kwargs):
        """Initialize async executor."""
        super().__init__(*args, **kwargs)
        self._async_engine = None
    
    @property
    def async_engine(self):
        """Get async SQLAlchemy engine."""
        if self._async_engine is None:
            try:
                from sqlalchemy.ext.asyncio import create_async_engine
                # Convert sync URL to async URL
                async_url = self.database_url.replace('postgresql://', 'postgresql+asyncpg://')
                async_url = async_url.replace('mysql://', 'mysql+aiomysql://')
                
                self._async_engine = create_async_engine(
                    async_url,
                    pool_size=self._pool_size,
                    max_overflow=self._max_overflow,
                    echo=self._echo
                )
            except ImportError:
                raise ImportError("Async database drivers not installed")
                
        return self._async_engine
    
    async def execute_async(self, 
                           sql: str,
                           query_type: QueryType = QueryType.SELECT) -> QueryResult:
        """Execute query asynchronously."""
        try:
            from sqlalchemy.ext.asyncio import AsyncSession
            from sqlalchemy import text
            
            start_time = time.time()
            
            async with AsyncSession(self.async_engine) as session:
                result = await session.execute(text(sql))
                execution_time = time.time() - start_time
                
                if query_type in [QueryType.SELECT, QueryType.ANALYTICS, QueryType.AGGREGATION]:
                    rows = result.fetchall()
                    columns = list(result.keys())
                    data = [dict(zip(columns, row)) for row in rows]
                    
                    return QueryResult(
                        success=True,
                        data=data,
                        columns=columns,
                        row_count=len(data),
                        sql=sql,
                        execution_time=execution_time
                    )
                else:
                    return QueryResult(
                        success=True,
                        data=[{'rows_affected': result.rowcount}],
                        row_count=result.rowcount,
                        sql=sql,
                        execution_time=execution_time
                    )
                    
        except Exception as e:
            return QueryResult(
                success=False,
                sql=sql,
                error=str(e),
                execution_time=time.time() - start_time
            )