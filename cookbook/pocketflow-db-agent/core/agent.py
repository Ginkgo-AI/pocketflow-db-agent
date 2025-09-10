"""Main Database Agent implementation."""
import time
import logging
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass
from datetime import datetime

from .query_analyzer import QueryAnalyzer, QueryAnalysisResult
from .schema_manager import SchemaManager
from .query_generator import QueryGenerator, GeneratedQuery
from .executor import QueryExecutor, QueryResult
from .validator import QueryValidator
from .formatter import ResultFormatter
from config import AgentConfig, load_config
from utils.llm_client import LLMClient, create_llm_client
from utils.cache_manager import CacheManager

logger = logging.getLogger(__name__)

@dataclass
class QuerySession:
    """Represents a query session with history and context."""
    session_id: str
    queries: List[Dict[str, Any]]
    created_at: datetime
    last_activity: datetime
    context: Dict[str, Any]

class DatabaseAgent:
    """Main Database Query Agent that orchestrates all components."""
    
    def __init__(self, 
                 database_url: Optional[str] = None,
                 config: Optional[Union[AgentConfig, str, Dict[str, Any]]] = None,
                 llm_client: Optional[LLMClient] = None,
                 cache_manager: Optional[CacheManager] = None):
        """Initialize the Database Agent.
        
        Args:
            database_url: Database connection URL
            config: Configuration object, file path, or dict
            llm_client: LLM client instance
            cache_manager: Cache manager instance
        """
        # Load configuration
        if isinstance(config, str):
            self.config = load_config(config)
        elif isinstance(config, dict):
            # Handle nested dict properly by creating config objects with defaults
            from config import DatabaseConfig, LLMConfig, SecurityConfig, CacheConfig, APIConfig
            
            # Database config with defaults
            db_config = config.get('database', {})
            if 'url' in db_config and 'type' not in db_config:
                # Infer type from URL
                url = db_config['url']
                if url.startswith('sqlite'):
                    db_config['type'] = 'sqlite'
                elif url.startswith('postgresql'):
                    db_config['type'] = 'postgresql'
                elif url.startswith('mysql'):
                    db_config['type'] = 'mysql'
                else:
                    db_config['type'] = 'sqlite'  # default fallback
            
            database_config = DatabaseConfig(**db_config) if db_config else DatabaseConfig(url="sqlite:///example.db", type="sqlite")
            llm_config = LLMConfig(**config.get('llm', {}))
            security_config = SecurityConfig(**config.get('security', {}))
            cache_config = CacheConfig(**config.get('cache', {}))
            api_config = APIConfig(**config.get('api', {}))
            
            self.config = AgentConfig(
                database=database_config,
                llm=llm_config,
                security=security_config,
                cache=cache_config,
                api=api_config,
                max_retries=config.get('max_retries', 3),
                query_timeout=config.get('query_timeout', 30),
                verbose=config.get('verbose', False)
            )
        elif isinstance(config, AgentConfig):
            self.config = config
        else:
            self.config = load_config()
        
        # Override database URL if provided
        if database_url:
            self.config.database.url = database_url
        
        # Initialize components
        self.schema_manager = SchemaManager(
            database_url=self.config.database.url,
            cache_enabled=self.config.cache.enabled
        )
        
        self.query_analyzer = QueryAnalyzer()
        
        self.llm_client = llm_client or create_llm_client(
            provider=self.config.llm.provider,
            api_key=self.config.llm.api_key,
            model=self.config.llm.model,
            temperature=self.config.llm.temperature,
            max_tokens=self.config.llm.max_tokens,
            base_url=self.config.llm.base_url,
            timeout=self.config.llm.timeout,
            organization=self.config.llm.organization
        )
        
        self.query_generator = QueryGenerator(
            llm_client=self.llm_client,
            database_type=self.config.database.type
        )
        
        self.query_executor = QueryExecutor(
            database_url=self.config.database.url,
            timeout=self.config.query_timeout
        )
        
        self.query_validator = QueryValidator(
            security_config=self.config.security
        )
        
        self.result_formatter = ResultFormatter()
        
        self.cache_manager = cache_manager
        
        # Initialize session management
        self.sessions: Dict[str, QuerySession] = {}
        
        # Validate setup
        self._validate_setup()
        
        logger.info(f"Database Agent initialized for {self.config.database.type} database")
    
    def query(self, 
             natural_query: str,
             options: Optional[Dict[str, Any]] = None,
             session_id: Optional[str] = None) -> QueryResult:
        """Process a natural language query and return results.
        
        Args:
            natural_query: The natural language query
            options: Query processing options
            session_id: Optional session ID for context
            
        Returns:
            QueryResult with data, SQL, and metadata
        """
        options = options or {}
        start_time = time.time()
        
        try:
            logger.info(f"Processing query: '{natural_query}'")
            
            # Check cache if enabled
            if self.config.cache.enabled and self.cache_manager:
                cached_result = self._get_cached_result(natural_query, options)
                if cached_result:
                    logger.debug("Returning cached result")
                    return cached_result
            
            # Step 1: Analyze the query
            analysis = self.query_analyzer.analyze(
                natural_query,
                schema_context=self._get_schema_context()
            )
            
            logger.debug(f"Query analysis: type={analysis.query_type.value}, "
                        f"intent={analysis.intent.value}, confidence={analysis.confidence}")
            
            # Step 2: Generate SQL query
            generated_query = self.query_generator.generate_query(
                analysis=analysis,
                schema_manager=self.schema_manager,
                options=options
            )
            
            logger.debug(f"Generated SQL: {generated_query.sql}")
            
            # Step 3: Validate the query
            validation_result = self.query_validator.validate(
                sql=generated_query.sql,
                query_type=analysis.query_type
            )
            
            if not validation_result.is_valid:
                logger.warning(f"Query validation failed: {validation_result.errors}")
                return QueryResult(
                    success=False,
                    error=f"Query validation failed: {', '.join(validation_result.errors)}",
                    sql=generated_query.sql,
                    analysis=analysis,
                    generated_query=generated_query
                )
            
            # Step 4: Execute the query
            execution_result = self.query_executor.execute(
                sql=generated_query.sql,
                query_type=analysis.query_type
            )
            
            # Step 5: Format the results
            if execution_result.success:
                formatted_data = self.result_formatter.format(
                    data=execution_result.data,
                    format_type=options.get('format', 'table'),
                    metadata=execution_result.metadata
                )
                execution_result.formatted_data = formatted_data
            
            # Update execution result with additional context
            execution_result.analysis = analysis
            execution_result.generated_query = generated_query
            execution_result.validation_warnings = validation_result.warnings
            execution_result.processing_time = time.time() - start_time
            
            # Cache successful results
            if (execution_result.success and 
                self.config.cache.enabled and 
                self.cache_manager and 
                options.get('cache', True)):
                self._cache_result(natural_query, options, execution_result)
            
            # Update session if provided
            if session_id:
                self._update_session(session_id, natural_query, execution_result)
            
            logger.info(f"Query processed successfully in {execution_result.processing_time:.2f}s")
            return execution_result
            
        except Exception as e:
            logger.error(f"Query processing failed: {e}")
            return QueryResult(
                success=False,
                error=str(e),
                processing_time=time.time() - start_time
            )
    
    def analyze_query(self, natural_query: str) -> QueryAnalysisResult:
        """Analyze a query without executing it."""
        return self.query_analyzer.analyze(
            natural_query,
            schema_context=self._get_schema_context()
        )
    
    def generate_sql(self, 
                    natural_query: str,
                    options: Optional[Dict[str, Any]] = None) -> GeneratedQuery:
        """Generate SQL without executing it."""
        analysis = self.analyze_query(natural_query)
        return self.query_generator.generate_query(
            analysis=analysis,
            schema_manager=self.schema_manager,
            options=options or {}
        )
    
    def execute_sql(self, sql: str) -> QueryResult:
        """Execute a raw SQL query."""
        # Basic validation
        validation_result = self.query_validator.validate_raw_sql(sql)
        if not validation_result.is_valid:
            return QueryResult(
                success=False,
                error=f"SQL validation failed: {', '.join(validation_result.errors)}",
                sql=sql
            )
        
        return self.query_executor.execute_raw(sql)
    
    def get_schema_summary(self) -> Dict[str, Any]:
        """Get a summary of the database schema."""
        return self.schema_manager.get_schema_summary()
    
    def refresh_schema(self) -> None:
        """Refresh the database schema cache."""
        self.schema_manager.refresh_schema(force=True)
        logger.info("Database schema refreshed")
    
    def validate_connection(self) -> bool:
        """Validate database and LLM connections."""
        try:
            # Test database connection
            self.schema_manager.refresh_schema()
            
            # Test LLM connection
            if hasattr(self.llm_client, 'validate_api_key'):
                if not self.llm_client.validate_api_key():
                    logger.error("LLM API key validation failed")
                    return False
            
            return True
            
        except Exception as e:
            logger.error(f"Connection validation failed: {e}")
            return False
    
    def create_session(self, session_id: Optional[str] = None) -> str:
        """Create a new query session."""
        if not session_id:
            session_id = f"session_{int(time.time())}"
        
        session = QuerySession(
            session_id=session_id,
            queries=[],
            created_at=datetime.now(),
            last_activity=datetime.now(),
            context={}
        )
        
        self.sessions[session_id] = session
        logger.debug(f"Created session: {session_id}")
        return session_id
    
    def get_session_history(self, session_id: str) -> Optional[List[Dict[str, Any]]]:
        """Get query history for a session."""
        session = self.sessions.get(session_id)
        return session.queries if session else None
    
    def clear_session(self, session_id: str) -> bool:
        """Clear a query session."""
        if session_id in self.sessions:
            del self.sessions[session_id]
            logger.debug(f"Cleared session: {session_id}")
            return True
        return False
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get agent usage statistics."""
        total_queries = sum(len(session.queries) for session in self.sessions.values())
        
        return {
            'total_sessions': len(self.sessions),
            'total_queries': total_queries,
            'cache_enabled': self.config.cache.enabled,
            'database_type': self.config.database.type,
            'llm_provider': self.config.llm.provider,
            'schema_tables': len(self.schema_manager.get_all_tables())
        }
    
    def _validate_setup(self) -> None:
        """Validate agent setup and configuration."""
        try:
            # Test database connection
            self.schema_manager.refresh_schema()
            
            # Test LLM client
            if hasattr(self.llm_client, 'validate_api_key'):
                self.llm_client.validate_api_key()
                
            logger.debug("Agent setup validation successful")
            
        except Exception as e:
            logger.warning(f"Agent setup validation failed: {e}")
    
    def _get_schema_context(self) -> Dict[str, Any]:
        """Get schema context for query analysis."""
        all_tables = self.schema_manager.get_all_tables()
        return {
            'tables': list(all_tables.keys()),
            'columns': [col for table in all_tables.values() 
                       for col in table.columns.keys()]
        }
    
    def _get_cached_result(self, 
                          query: str, 
                          options: Dict[str, Any]) -> Optional[QueryResult]:
        """Get cached result if available."""
        if not self.cache_manager:
            return None
            
        cache_key = self._generate_cache_key(query, options)
        return self.cache_manager.get(cache_key)
    
    def _cache_result(self, 
                     query: str, 
                     options: Dict[str, Any], 
                     result: QueryResult) -> None:
        """Cache a query result."""
        if not self.cache_manager:
            return
            
        cache_key = self._generate_cache_key(query, options)
        self.cache_manager.set(
            key=cache_key,
            value=result,
            ttl=self.config.cache.ttl
        )
    
    def _generate_cache_key(self, query: str, options: Dict[str, Any]) -> str:
        """Generate cache key for query and options."""
        import hashlib
        content = f"{query}:{sorted(options.items())}"
        return f"dbagent:{hashlib.md5(content.encode()).hexdigest()}"
    
    def _update_session(self, 
                       session_id: str, 
                       query: str, 
                       result: QueryResult) -> None:
        """Update session with query and result."""
        if session_id not in self.sessions:
            self.create_session(session_id)
        
        session = self.sessions[session_id]
        session.queries.append({
            'timestamp': datetime.now().isoformat(),
            'query': query,
            'success': result.success,
            'sql': result.sql,
            'processing_time': result.processing_time,
            'row_count': len(result.data) if result.data else 0
        })
        session.last_activity = datetime.now()
    
    def close(self) -> None:
        """Clean up resources."""
        try:
            self.schema_manager.close()
            self.query_executor.close()
            if self.cache_manager:
                self.cache_manager.close()
            logger.info("Database Agent closed successfully")
        except Exception as e:
            logger.error(f"Error closing Database Agent: {e}")
    
    def __enter__(self):
        """Context manager entry."""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()

# Convenience function for quick usage
def create_agent(database_url: str, 
                llm_provider: str = "openai",
                **kwargs) -> DatabaseAgent:
    """Create a Database Agent with minimal configuration."""
    config = AgentConfig.from_env()
    config.database.url = database_url
    config.llm.provider = llm_provider
    
    # Override any config values from kwargs
    for key, value in kwargs.items():
        if hasattr(config, key):
            setattr(config, key, value)
    
    return DatabaseAgent(config=config)