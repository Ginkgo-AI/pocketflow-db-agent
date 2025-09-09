"""Configuration management for the Database Agent."""
import os
import yaml
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from pydantic import BaseModel, Field
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class DatabaseConfig(BaseModel):
    """Database connection configuration."""
    url: str = Field(..., description="Database connection URL")
    type: str = Field(..., description="Database type (sqlite, postgresql, mysql, etc.)")
    pool_size: int = Field(default=5, description="Connection pool size")
    max_overflow: int = Field(default=10, description="Maximum overflow connections")
    echo: bool = Field(default=False, description="Enable SQL query logging")
    
class LLMConfig(BaseModel):
    """LLM provider configuration."""
    provider: str = Field(default="openai", description="LLM provider (openai, anthropic, ollama)")
    model: str = Field(default="gpt-4", description="Model name")
    api_key: Optional[str] = Field(default=None, description="API key (not needed for Ollama)")
    temperature: float = Field(default=0.1, description="Model temperature")
    max_tokens: int = Field(default=4000, description="Maximum tokens")
    
    # Ollama-specific settings
    base_url: str = Field(default="http://localhost:11434", description="Ollama server URL")
    timeout: int = Field(default=60, description="Request timeout in seconds")
    
    # Provider-specific organization (for OpenAI)
    organization: Optional[str] = Field(default=None, description="Organization ID (OpenAI only)")
    
class SecurityConfig(BaseModel):
    """Security and validation configuration."""
    enable_query_validation: bool = Field(default=True, description="Enable query validation")
    allowed_operations: List[str] = Field(default=["SELECT"], description="Allowed SQL operations")
    max_result_rows: int = Field(default=10000, description="Maximum result rows")
    prevent_data_modification: bool = Field(default=True, description="Prevent INSERT/UPDATE/DELETE")
    allow_multiple_statements: bool = Field(default=False, description="Allow multiple SQL statements in one query")
    
class CacheConfig(BaseModel):
    """Caching configuration."""
    enabled: bool = Field(default=True, description="Enable caching")
    ttl: int = Field(default=3600, description="Cache TTL in seconds")
    redis_url: Optional[str] = Field(default=None, description="Redis URL for distributed cache")
    
class APIConfig(BaseModel):
    """API server configuration."""
    host: str = Field(default="0.0.0.0", description="API host")
    port: int = Field(default=8080, description="API port")
    workers: int = Field(default=4, description="Number of workers")
    debug: bool = Field(default=False, description="Debug mode")

@dataclass
class AgentConfig:
    """Main agent configuration."""
    database: DatabaseConfig
    llm: LLMConfig
    security: SecurityConfig = field(default_factory=SecurityConfig)
    cache: CacheConfig = field(default_factory=CacheConfig)
    api: APIConfig = field(default_factory=APIConfig)
    
    # Agent behavior
    max_retries: int = 3
    query_timeout: int = 30
    verbose: bool = False
    
    @classmethod
    def from_env(cls) -> 'AgentConfig':
        """Create configuration from environment variables."""
        return cls(
            database=DatabaseConfig(
                url=os.getenv("DATABASE_URL", "sqlite:///example.db"),
                type=os.getenv("DATABASE_TYPE", "sqlite"),
                pool_size=int(os.getenv("DATABASE_POOL_SIZE", "5")),
                max_overflow=int(os.getenv("DATABASE_MAX_OVERFLOW", "10")),
                echo=os.getenv("DATABASE_ECHO", "false").lower() == "true"
            ),
            llm=LLMConfig(
                provider=os.getenv("LLM_PROVIDER", "openai"),
                model=os.getenv("LLM_MODEL", "gpt-4"),
                api_key=os.getenv("OPENAI_API_KEY") or os.getenv("ANTHROPIC_API_KEY"),
                temperature=float(os.getenv("LLM_TEMPERATURE", "0.1")),
                max_tokens=int(os.getenv("LLM_MAX_TOKENS", "4000")),
                base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
                timeout=int(os.getenv("OLLAMA_TIMEOUT", "60")),
                organization=os.getenv("OPENAI_ORGANIZATION")
            ),
            security=SecurityConfig(
                enable_query_validation=os.getenv("ENABLE_QUERY_VALIDATION", "true").lower() == "true",
                allowed_operations=os.getenv("ALLOWED_OPERATIONS", "SELECT").split(","),
                max_result_rows=int(os.getenv("MAX_RESULT_ROWS", "10000")),
                prevent_data_modification=os.getenv("PREVENT_DATA_MODIFICATION", "true").lower() == "true"
            ),
            cache=CacheConfig(
                enabled=os.getenv("ENABLE_CACHING", "true").lower() == "true",
                ttl=int(os.getenv("CACHE_TTL", "3600")),
                redis_url=os.getenv("REDIS_URL")
            ),
            api=APIConfig(
                host=os.getenv("API_HOST", "0.0.0.0"),
                port=int(os.getenv("API_PORT", "8080")),
                workers=int(os.getenv("API_WORKERS", "4")),
                debug=os.getenv("API_DEBUG", "false").lower() == "true"
            ),
            max_retries=int(os.getenv("MAX_RETRIES", "3")),
            query_timeout=int(os.getenv("QUERY_TIMEOUT", "30")),
            verbose=os.getenv("VERBOSE", "false").lower() == "true"
        )
    
    @classmethod
    def from_file(cls, config_path: str) -> 'AgentConfig':
        """Create configuration from YAML file."""
        with open(config_path, 'r') as f:
            config_data = yaml.safe_load(f)
        
        return cls(
            database=DatabaseConfig(**config_data.get("database", {})),
            llm=LLMConfig(**config_data.get("llm", {})),
            security=SecurityConfig(**config_data.get("security", {})),
            cache=CacheConfig(**config_data.get("cache", {})),
            api=APIConfig(**config_data.get("api", {})),
            **{k: v for k, v in config_data.items() 
               if k not in ["database", "llm", "security", "cache", "api"]}
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary."""
        return {
            "database": self.database.model_dump(),
            "llm": self.llm.model_dump(),
            "security": self.security.model_dump(),
            "cache": self.cache.model_dump(),
            "api": self.api.model_dump(),
            "max_retries": self.max_retries,
            "query_timeout": self.query_timeout,
            "verbose": self.verbose
        }
    
    def save(self, config_path: str) -> None:
        """Save configuration to YAML file."""
        with open(config_path, 'w') as f:
            yaml.dump(self.to_dict(), f, default_flow_style=False, indent=2)

def load_config(config_path: Optional[str] = None) -> AgentConfig:
    """Load configuration from file or environment."""
    if config_path and os.path.exists(config_path):
        return AgentConfig.from_file(config_path)
    return AgentConfig.from_env()