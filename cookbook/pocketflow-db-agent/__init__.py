"""PocketFlow Database Query Agent - A flexible, extensible natural language to SQL agent."""

__version__ = "1.0.0"
__author__ = "PocketFlow Team"
__description__ = "A flexible, extensible PocketFlow agent that converts natural language queries into database queries"

# Main imports
from .core import DatabaseAgent, create_agent
from .config import AgentConfig, load_config
from .nodes import DatabaseQueryNode

# Core components
from .core import (
    QueryAnalyzer,
    QueryType,
    QueryIntent, 
    QueryComplexity,
    SchemaManager,
    QueryGenerator,
    QueryExecutor,
    QueryValidator,
    ResultFormatter
)

# Utilities
from .utils import (
    LLMClient,
    CacheManager,
    create_llm_client,
    create_cache_manager
)

__all__ = [
    # Main classes
    'DatabaseAgent',
    'create_agent',
    'AgentConfig',
    'load_config',
    'DatabaseQueryNode',
    
    # Core components
    'QueryAnalyzer',
    'QueryType',
    'QueryIntent', 
    'QueryComplexity',
    'SchemaManager',
    'QueryGenerator',
    'QueryExecutor',
    'QueryValidator',
    'ResultFormatter',
    
    # Utilities
    'LLMClient',
    'CacheManager',
    'create_llm_client',
    'create_cache_manager',
    
    # Version info
    '__version__',
    '__author__',
    '__description__'
]