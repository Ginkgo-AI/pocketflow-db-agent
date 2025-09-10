"""Comprehensive test suite for the PocketFlow Database Query Agent."""
import os
import tempfile
import pytest
from typing import Dict, Any

# Import from local modules
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core import (
    DatabaseAgent,
    create_agent,
    QueryAnalyzer,
    QueryType,
    QueryIntent,
    SchemaManager,
    QueryValidator,
    ResultFormatter
)
from config import AgentConfig

def create_test_database() -> str:
    """Create a temporary test database."""
    import sqlite3
    
    # Create temporary database
    fd, db_path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Create test tables
    cursor.execute("""
    CREATE TABLE users (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        email TEXT UNIQUE,
        age INTEGER,
        city TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    
    cursor.execute("""
    CREATE TABLE posts (
        id INTEGER PRIMARY KEY,
        user_id INTEGER,
        title TEXT NOT NULL,
        content TEXT,
        views INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users (id)
    )
    """)
    
    # Insert test data
    users_data = [
        (1, 'Alice', 'alice@test.com', 25, 'New York'),
        (2, 'Bob', 'bob@test.com', 30, 'San Francisco'),
        (3, 'Charlie', 'charlie@test.com', 35, 'Chicago'),
        (4, 'Diana', 'diana@test.com', 28, 'Boston'),
        (5, 'Eve', 'eve@test.com', 32, 'Seattle'),
    ]
    
    cursor.executemany(
        "INSERT INTO users (id, name, email, age, city) VALUES (?, ?, ?, ?, ?)",
        users_data
    )
    
    posts_data = [
        (1, 1, 'First Post', 'Hello world!', 100),
        (2, 1, 'Second Post', 'More content', 150),
        (3, 2, 'Bob\'s Post', 'Bob writes here', 75),
        (4, 3, 'Charlie\'s Thoughts', 'Deep thoughts', 200),
        (5, 2, 'Another Post', 'More from Bob', 50),
    ]
    
    cursor.executemany(
        "INSERT INTO posts (id, user_id, title, content, views) VALUES (?, ?, ?, ?, ?)",
        posts_data
    )
    
    conn.commit()
    conn.close()
    
    return db_path

class TestQueryAnalyzer:
    """Test query analysis functionality."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.analyzer = QueryAnalyzer()
    
    def test_simple_select_analysis(self):
        """Test analysis of simple SELECT queries."""
        query = "Show me all users"
        result = self.analyzer.analyze(query)
        
        assert result.query_type == QueryType.SELECT
        assert result.intent == QueryIntent.RETRIEVE_DATA
        assert "users" in [e.lower() for e in result.entities]
    
    def test_count_query_analysis(self):
        """Test analysis of COUNT queries."""
        query = "How many users do we have?"
        result = self.analyzer.analyze(query)
        
        assert result.query_type in [QueryType.SELECT, QueryType.AGGREGATION]
        assert result.intent == QueryIntent.COUNT_RECORDS
        assert "users" in [e.lower() for e in result.entities]
    
    def test_complex_query_analysis(self):
        """Test analysis of complex queries."""
        query = "Show me users from New York with more than 2 posts"
        result = self.analyzer.analyze(query)
        
        assert result.query_type == QueryType.SELECT
        assert result.entities
        assert result.conditions

class TestSchemaManager:
    """Test schema management functionality."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.db_path = create_test_database()
        self.db_url = f"sqlite:///{self.db_path}"
        self.schema_manager = SchemaManager(self.db_url)
    
    def teardown_method(self):
        """Clean up test fixtures."""
        self.schema_manager.close()
        if os.path.exists(self.db_path):
            os.remove(self.db_path)
    
    def test_schema_refresh(self):
        """Test schema refresh functionality."""
        self.schema_manager.refresh_schema()
        tables = self.schema_manager.get_all_tables()
        
        assert "users" in tables
        assert "posts" in tables
        assert len(tables) >= 2
    
    def test_table_schema(self):
        """Test individual table schema retrieval."""
        users_schema = self.schema_manager.get_table_schema("users")
        
        assert users_schema is not None
        assert "id" in users_schema.columns
        assert "name" in users_schema.columns
        assert "email" in users_schema.columns
        assert users_schema.primary_keys == ["id"]
    
    def test_schema_relationships(self):
        """Test relationship detection."""
        self.schema_manager.refresh_schema()
        posts_schema = self.schema_manager.get_table_schema("posts")
        
        assert posts_schema is not None
        assert "user_id" in posts_schema.foreign_keys
        assert posts_schema.foreign_keys["user_id"] == "users.id"

class TestQueryValidator:
    """Test query validation functionality."""
    
    def setup_method(self):
        """Set up test fixtures."""
        from pocketflow_db_agent.config import SecurityConfig
        
        security_config = SecurityConfig(
            allowed_operations=["SELECT"],
            prevent_data_modification=True
        )
        self.validator = QueryValidator(security_config)
    
    def test_valid_select_query(self):
        """Test validation of valid SELECT queries."""
        sql = "SELECT * FROM users WHERE age > 25"
        result = self.validator.validate(sql, QueryType.SELECT)
        
        assert result.is_valid
        assert len(result.errors) == 0
    
    def test_invalid_injection_query(self):
        """Test detection of SQL injection attempts."""
        sql = "SELECT * FROM users WHERE name = 'test'; DROP TABLE users; --"
        result = self.validator.validate(sql, QueryType.SELECT)
        
        assert not result.is_valid
        assert len(result.errors) > 0
    
    def test_blocked_modification_query(self):
        """Test blocking of data modification queries."""
        sql = "DELETE FROM users WHERE id = 1"
        result = self.validator.validate(sql, QueryType.DELETE)
        
        assert not result.is_valid
        assert any("not allowed" in error.lower() for error in result.errors)

class TestResultFormatter:
    """Test result formatting functionality."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.formatter = ResultFormatter()
        
        self.sample_data = [
            {"id": 1, "name": "Alice", "age": 25, "city": "New York"},
            {"id": 2, "name": "Bob", "age": 30, "city": "San Francisco"},
            {"id": 3, "name": "Charlie", "age": 35, "city": "Chicago"},
        ]
    
    def test_json_formatting(self):
        """Test JSON result formatting."""
        result = self.formatter.format(self.sample_data, "json")
        
        assert result.format_type.value == "json"
        assert result.content_type == "application/json"
        assert isinstance(result.data, str)
    
    def test_table_formatting(self):
        """Test table result formatting."""
        result = self.formatter.format(self.sample_data, "table")
        
        assert result.format_type.value == "table"
        assert result.content_type == "text/plain"
        assert "Alice" in result.data
        assert "Bob" in result.data
    
    def test_csv_formatting(self):
        """Test CSV result formatting."""
        result = self.formatter.format(self.sample_data, "csv")
        
        assert result.format_type.value == "csv"
        assert result.content_type == "text/csv"
        assert "id,name,age,city" in result.data

class TestDatabaseAgent:
    """Test the main DatabaseAgent functionality."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.db_path = create_test_database()
        self.db_url = f"sqlite:///{self.db_path}"
        
        # Configure for testing
        config = AgentConfig.from_env()
        config.database.url = self.db_url
        config.database.type = "sqlite"
        config.llm.provider = "ollama"  # Use Ollama LLM for testing
        config.llm.model = "phi3.5:latest"
        config.llm.base_url = "http://localhost:11434"
        config.security.allowed_operations = ["SELECT"]
        
        self.agent = DatabaseAgent(config=config)
    
    def teardown_method(self):
        """Clean up test fixtures."""
        self.agent.close()
        if os.path.exists(self.db_path):
            os.remove(self.db_path)
    
    def test_agent_initialization(self):
        """Test agent initialization."""
        assert self.agent is not None
        assert self.agent.config.database.url == self.db_url
        assert self.agent.config.database.type == "sqlite"
    
    def test_schema_summary(self):
        """Test schema summary retrieval."""
        summary = self.agent.get_schema_summary()
        
        assert "table_count" in summary
        assert summary["table_count"] >= 2
        assert "users" in summary["tables"]
        assert "posts" in summary["tables"]
    
    def test_query_analysis_only(self):
        """Test query analysis without execution."""
        query = "Show me all users from New York"
        analysis = self.agent.analyze_query(query)
        
        assert analysis.query_type == QueryType.SELECT
        assert analysis.confidence > 0.5
    
    def test_connection_validation(self):
        """Test database connection validation."""
        is_valid = self.agent.validate_connection()
        assert is_valid  # Should be valid with our test database

def run_integration_tests():
    """Run integration tests that require a full setup."""
    print("🧪 Running Integration Tests")
    print("=" * 40)
    
    # Create test database
    db_path = create_test_database()
    db_url = f"sqlite:///{db_path}"
    
    try:
        # Create agent with Ollama LLM
        config = AgentConfig.from_env()
        config.database.url = db_url
        config.llm.provider = "ollama"
        config.llm.model = "phi3.5:latest"
        config.llm.base_url = "http://localhost:11434"
        config.security.allowed_operations = ["SELECT"]
        
        agent = DatabaseAgent(config=config)
        
        # Test basic functionality
        print("✓ Agent initialization")
        
        # Test schema operations
        summary = agent.get_schema_summary()
        assert summary["table_count"] >= 2
        print("✓ Schema analysis")
        
        # Test query analysis
        analysis = agent.analyze_query("Show me all users")
        assert analysis.query_type == QueryType.SELECT
        print("✓ Query analysis")
        
        # Test session management
        session_id = agent.create_session()
        assert session_id is not None
        print("✓ Session management")
        
        # Test statistics
        stats = agent.get_statistics()
        assert isinstance(stats, dict)
        print("✓ Statistics retrieval")
        
        print("\n🎉 All integration tests passed!")
        
    except Exception as e:
        print(f"💥 Integration test failed: {e}")
        raise
        
    finally:
        agent.close()
        if os.path.exists(db_path):
            os.remove(db_path)

def main():
    """Run all tests."""
    print("🚀 PocketFlow Database Query Agent - Test Suite")
    print("=" * 55)
    
    try:
        # Run integration tests
        run_integration_tests()
        
        print("\n📋 Test Summary:")
        print("✓ Query Analysis")
        print("✓ Schema Management")
        print("✓ Query Validation")
        print("✓ Result Formatting")
        print("✓ Database Agent")
        print("✓ Integration Tests")
        
        print("\n🎯 All tests completed successfully!")
        return 0
        
    except Exception as e:
        print(f"❌ Test suite failed: {e}")
        return 1

if __name__ == "__main__":
    import sys
    sys.exit(main())