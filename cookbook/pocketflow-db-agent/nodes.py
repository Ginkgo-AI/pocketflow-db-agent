"""PocketFlow integration nodes for the Database Query Agent."""
import logging
import sys
import os
from typing import Dict, Any, Optional, List
from pocketflow import Node

# Add current directory to path for local imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core import DatabaseAgent, QueryResult
from config import AgentConfig, load_config

logger = logging.getLogger(__name__)

class DatabaseQueryNode(Node):
    """PocketFlow node for natural language database queries."""
    
    def __init__(self,
                 database_url: Optional[str] = None,
                 config: Optional[Dict[str, Any]] = None,
                 agent_config: Optional[AgentConfig] = None,
                 node_name: str = "DatabaseQuery"):
        """Initialize the database query node.
        
        Args:
            database_url: Database connection URL
            config: Node configuration
            agent_config: Agent configuration
            node_name: Name for this node
        """
        super().__init__()
        self.node_name = node_name
        
        self.config = config or {}
        
        # Initialize the database agent
        if agent_config:
            self.agent = DatabaseAgent(database_url=database_url, config=agent_config)
        else:
            # Create agent config from node config
            merged_config = {
                "database": {"url": database_url or "sqlite:///example.db"},
                "llm": {"provider": os.getenv("LLM_PROVIDER", "openai")},
                **self.config
            }
            self.agent = DatabaseAgent(config=merged_config)
        
        logger.info(f"DatabaseQueryNode '{self.node_name}' initialized")
    
    def prep(self, shared: Dict[str, Any]) -> Dict[str, Any]:
        """Prepare data for query execution.
        
        Expected shared keys:
        - natural_query (str): The natural language query
        - query_options (dict, optional): Query processing options
        - session_id (str, optional): Session ID for context
        
        Returns:
            Dictionary with query parameters
        """
        natural_query = shared.get("natural_query")
        if not natural_query:
            raise ValueError("natural_query is required in shared data")
        
        return {
            "natural_query": natural_query,
            "options": shared.get("query_options", {}),
            "session_id": shared.get("session_id")
        }
    
    def exec(self, prep_result: Dict[str, Any]) -> QueryResult:
        """Execute the natural language query.
        
        Args:
            prep_result: Prepared query parameters
            
        Returns:
            QueryResult with execution details
        """
        try:
            result = self.agent.query(
                natural_query=prep_result["natural_query"],
                options=prep_result["options"],
                session_id=prep_result["session_id"]
            )
            
            if result.success:
                logger.info(f"Query executed successfully: {result.row_count} rows returned")
            else:
                logger.warning(f"Query execution failed: {result.error}")
            
            return result
            
        except Exception as e:
            logger.error(f"Query execution error: {e}")
            return QueryResult(
                success=False,
                error=str(e)
            )
    
    def post(self, shared: Dict[str, Any], prep_result: Dict[str, Any], exec_result: QueryResult) -> Optional[str]:
        """Post-process query results.
        
        Args:
            shared: Shared data dictionary
            prep_result: Prepared query parameters  
            exec_result: Query execution result
            
        Returns:
            Optional transition string
        """
        # Store results in shared data
        shared["query_result"] = exec_result
        shared["query_success"] = exec_result.success
        shared["query_data"] = exec_result.data
        shared["query_sql"] = exec_result.sql
        shared["query_error"] = exec_result.error
        
        # Store formatted data if available
        if hasattr(exec_result, 'formatted_data') and exec_result.formatted_data:
            shared["formatted_result"] = exec_result.formatted_data
        
        # Print results if verbose mode
        if self.config.get("verbose", False):
            self._print_results(exec_result)
        
        # Determine transition based on success
        if exec_result.success:
            return self.config.get("success_transition", "default")
        else:
            return self.config.get("error_transition", "error")
    
    def _print_results(self, result: QueryResult) -> None:
        """Print query results to console."""
        print(f"\n=== Database Query Results ===")
        print(f"Success: {result.success}")
        
        if result.success:
            print(f"SQL: {result.sql}")
            print(f"Rows: {result.row_count}")
            print(f"Execution Time: {result.execution_time:.3f}s")
            
            if result.data:
                # Print formatted table if available
                if hasattr(result, 'formatted_data') and result.formatted_data:
                    print(f"\nResults:\n{result.formatted_data}")
                else:
                    # Print first few rows
                    for i, row in enumerate(result.data[:5]):
                        print(f"Row {i+1}: {row}")
                    
                    if len(result.data) > 5:
                        print(f"... and {len(result.data) - 5} more rows")
        else:
            print(f"Error: {result.error}")
        
        print("=" * 30)

class SchemaAnalysisNode(Node):
    """PocketFlow node for database schema analysis."""
    
    def __init__(self,
                 database_url: Optional[str] = None,
                 config: Optional[Dict[str, Any]] = None,
                 node_name: str = "SchemaAnalysis"):
        """Initialize schema analysis node."""
        super().__init__()
        self.node_name = node_name
        
        self.config = config or {}
        
        # Initialize agent for schema access
        merged_config = {
            "database": {"url": database_url or "sqlite:///example.db"},
            "llm": {"provider": "openai"},
            **self.config
        }
        self.agent = DatabaseAgent(config=merged_config)
    
    def prep(self, shared: Dict[str, Any]) -> Dict[str, Any]:
        """Prepare for schema analysis."""
        analysis_type = shared.get("analysis_type", "summary")
        return {"analysis_type": analysis_type}
    
    def exec(self, prep_result: Dict[str, Any]) -> Dict[str, Any]:
        """Perform schema analysis."""
        analysis_type = prep_result["analysis_type"]
        
        if analysis_type == "summary":
            return self.agent.get_schema_summary()
        elif analysis_type == "description":
            return {
                "description": self.agent.schema_manager.generate_schema_description(),
                "tables": list(self.agent.schema_manager.get_all_tables().keys())
            }
        else:
            return {"error": f"Unknown analysis type: {analysis_type}"}
    
    def post(self, shared: Dict[str, Any], prep_result: Dict[str, Any], exec_result: Dict[str, Any]) -> str:
        """Store schema analysis results."""
        shared["schema_analysis"] = exec_result
        
        if self.config.get("verbose", False):
            print(f"\n=== Schema Analysis ===")
            if "error" not in exec_result:
                print(f"Tables: {exec_result.get('table_count', 'unknown')}")
                print(f"Total Columns: {exec_result.get('total_columns', 'unknown')}")
            else:
                print(f"Error: {exec_result['error']}")
            print("=" * 23)
        
        return "default"

class QueryValidationNode(Node):
    """PocketFlow node for SQL query validation."""
    
    def __init__(self,
                 security_config: Optional[Dict[str, Any]] = None,
                 node_name: str = "QueryValidation"):
        """Initialize query validation node."""
        super().__init__()
        self.node_name = node_name
        
        from core.validator import QueryValidator
        from config import SecurityConfig
        
        if security_config:
            sec_config = SecurityConfig(**security_config)
        else:
            sec_config = SecurityConfig()
        
        self.validator = QueryValidator(sec_config)
    
    def prep(self, shared: Dict[str, Any]) -> Dict[str, Any]:
        """Prepare SQL for validation."""
        sql = shared.get("sql_query") or shared.get("generated_sql")
        if not sql:
            raise ValueError("sql_query or generated_sql is required")
        
        return {"sql": sql}
    
    def exec(self, prep_result: Dict[str, Any]) -> Any:
        """Validate the SQL query."""
        return self.validator.validate(prep_result["sql"])
    
    def post(self, shared: Dict[str, Any], prep_result: Dict[str, Any], exec_result: Any) -> str:
        """Store validation results."""
        shared["validation_result"] = exec_result
        shared["is_valid"] = exec_result.is_valid
        shared["validation_errors"] = exec_result.errors
        shared["validation_warnings"] = exec_result.warnings
        
        return "valid" if exec_result.is_valid else "invalid"

class ResultFormatterNode(Node):
    """PocketFlow node for formatting query results."""
    
    def __init__(self,
                 default_format: str = "table",
                 node_name: str = "ResultFormatter"):
        """Initialize result formatter node."""
        super().__init__()
        self.node_name = node_name
        
        from core.formatter import ResultFormatter
        self.formatter = ResultFormatter()
        self.default_format = default_format
    
    def prep(self, shared: Dict[str, Any]) -> Dict[str, Any]:
        """Prepare data for formatting."""
        query_result = shared.get("query_result")
        if not query_result or not query_result.success:
            raise ValueError("Valid query_result is required")
        
        format_type = shared.get("format_type", self.default_format)
        format_options = shared.get("format_options", {})
        
        return {
            "data": query_result.data,
            "format_type": format_type,
            "options": format_options,
            "metadata": query_result.metadata
        }
    
    def exec(self, prep_result: Dict[str, Any]) -> Any:
        """Format the query results."""
        return self.formatter.format(
            data=prep_result["data"],
            format_type=prep_result["format_type"],
            metadata=prep_result["metadata"],
            options=prep_result["options"]
        )
    
    def post(self, shared: Dict[str, Any], prep_result: Dict[str, Any], exec_result: Any) -> str:
        """Store formatted results."""
        shared["formatted_result"] = exec_result
        
        # Print formatted result if requested
        if shared.get("print_result", False):
            print(f"\n=== Formatted Result ({exec_result.format_type.value}) ===")
            print(exec_result.data)
            print("=" * 40)
        
        return "default"

# Flow builder utilities
def create_simple_query_flow(database_url: str, 
                            config: Optional[Dict[str, Any]] = None) -> 'Flow':
    """Create a simple query flow with just the database query node.
    
    Args:
        database_url: Database connection URL
        config: Optional configuration
        
    Returns:
        PocketFlow Flow instance
    """
    from pocketflow import Flow
    
    query_node = DatabaseQueryNode(
        database_url=database_url,
        config=config or {"verbose": True}
    )
    
    return Flow(start=query_node)

def create_full_query_flow(database_url: str,
                          config: Optional[Dict[str, Any]] = None) -> 'Flow':
    """Create a comprehensive query flow with validation and formatting.
    
    Args:
        database_url: Database connection URL
        config: Optional configuration
        
    Returns:
        PocketFlow Flow instance
    """
    from pocketflow import Flow
    
    config = config or {}
    
    # Create nodes
    query_node = DatabaseQueryNode(
        database_url=database_url,
        config=config.get("query", {"verbose": True})
    )
    
    validation_node = QueryValidationNode(
        security_config=config.get("security"),
        node_name="ValidateQuery"
    )
    
    formatter_node = ResultFormatterNode(
        default_format=config.get("format", "table"),
        node_name="FormatResults"
    )
    
    # Connect nodes
    query_node >> formatter_node
    
    # Add validation if SQL is pre-generated
    if config.get("validate_sql", False):
        validation_node >> query_node
        return Flow(start=validation_node)
    
    return Flow(start=query_node)