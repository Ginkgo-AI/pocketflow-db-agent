#!/usr/bin/env python3
"""Comprehensive test of Database Agent using Ollama for natural language to SQL conversion."""

import os
import tempfile
import sys
from typing import List, Dict, Any

# Add current directory to path for local imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core import DatabaseAgent
from config import AgentConfig

def create_comprehensive_test_database() -> str:
    """Create a comprehensive test database with realistic business data."""
    import sqlite3
    from datetime import datetime, timedelta
    import random
    
    # Create temporary database
    fd, db_path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Create comprehensive schema
    cursor.execute("""
    CREATE TABLE customers (
        customer_id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        email TEXT UNIQUE,
        phone TEXT,
        address TEXT,
        city TEXT,
        country TEXT DEFAULT 'USA',
        registration_date DATE NOT NULL,
        is_active BOOLEAN DEFAULT 1,
        total_spent DECIMAL(10,2) DEFAULT 0
    )
    """)
    
    cursor.execute("""
    CREATE TABLE categories (
        category_id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        description TEXT
    )
    """)
    
    cursor.execute("""
    CREATE TABLE products (
        product_id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        category_id INTEGER,
        price DECIMAL(8,2) NOT NULL,
        stock_quantity INTEGER DEFAULT 0,
        description TEXT,
        created_date DATE DEFAULT CURRENT_DATE,
        FOREIGN KEY (category_id) REFERENCES categories (category_id)
    )
    """)
    
    cursor.execute("""
    CREATE TABLE orders (
        order_id INTEGER PRIMARY KEY,
        customer_id INTEGER,
        order_date DATETIME DEFAULT CURRENT_TIMESTAMP,
        status TEXT DEFAULT 'pending',
        total_amount DECIMAL(10,2) DEFAULT 0,
        shipping_address TEXT,
        FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
    )
    """)
    
    cursor.execute("""
    CREATE TABLE order_items (
        item_id INTEGER PRIMARY KEY,
        order_id INTEGER,
        product_id INTEGER,
        quantity INTEGER NOT NULL,
        unit_price DECIMAL(8,2) NOT NULL,
        FOREIGN KEY (order_id) REFERENCES orders (order_id),
        FOREIGN KEY (product_id) REFERENCES products (product_id)
    )
    """)
    
    # Insert test data
    
    # Categories
    categories_data = [
        (1, 'Electronics', 'Electronic devices and gadgets'),
        (2, 'Clothing', 'Apparel and accessories'),
        (3, 'Books', 'Books and publications'),
        (4, 'Home & Garden', 'Home improvement and garden supplies')
    ]
    cursor.executemany("INSERT INTO categories VALUES (?, ?, ?)", categories_data)
    
    # Customers
    customers_data = [
        (1, 'Alice Johnson', 'alice@email.com', '555-0101', '123 Main St', 'New York', 'USA', '2024-01-15', 1, 1250.00),
        (2, 'Bob Smith', 'bob@email.com', '555-0102', '456 Oak Ave', 'Los Angeles', 'USA', '2024-02-20', 1, 2340.50),
        (3, 'Charlie Brown', 'charlie@email.com', '555-0103', '789 Pine Rd', 'Chicago', 'USA', '2024-03-10', 1, 890.75),
        (4, 'Diana Prince', 'diana@email.com', '555-0104', '321 Elm St', 'Houston', 'USA', '2024-04-05', 1, 3200.00),
        (5, 'Eve Wilson', 'eve@email.com', '555-0105', '654 Cedar Ln', 'Phoenix', 'USA', '2024-05-12', 0, 0.00)
    ]
    cursor.executemany("INSERT INTO customers VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", customers_data)
    
    # Products
    products_data = [
        (1, 'Laptop Pro', 1, 1299.99, 25, 'High-performance laptop', '2024-01-01'),
        (2, 'Wireless Mouse', 1, 29.99, 150, 'Ergonomic wireless mouse', '2024-01-01'),
        (3, 'Smartphone', 1, 799.99, 40, 'Latest model smartphone', '2024-01-01'),
        (4, 'T-Shirt', 2, 19.99, 200, 'Cotton t-shirt', '2024-01-01'),
        (5, 'Jeans', 2, 49.99, 100, 'Denim jeans', '2024-01-01'),
        (6, 'Python Programming', 3, 39.99, 75, 'Learn Python programming', '2024-01-01'),
        (7, 'Garden Hose', 4, 24.99, 50, '50ft garden hose', '2024-01-01'),
        (8, 'Desk Lamp', 4, 34.99, 80, 'LED desk lamp', '2024-01-01')
    ]
    cursor.executemany("INSERT INTO products VALUES (?, ?, ?, ?, ?, ?, ?)", products_data)
    
    # Orders
    orders_data = [
        (1, 1, '2024-06-01 10:00:00', 'completed', 1349.98, '123 Main St, New York'),
        (2, 2, '2024-06-02 14:30:00', 'completed', 869.97, '456 Oak Ave, Los Angeles'),
        (3, 3, '2024-06-03 09:15:00', 'shipped', 89.97, '789 Pine Rd, Chicago'),
        (4, 4, '2024-06-04 16:45:00', 'completed', 1849.96, '321 Elm St, Houston'),
        (5, 1, '2024-06-05 11:20:00', 'pending', 59.98, '123 Main St, New York')
    ]
    cursor.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?)", orders_data)
    
    # Order Items
    order_items_data = [
        (1, 1, 1, 1, 1299.99),  # Alice: Laptop
        (2, 1, 2, 1, 29.99),    # Alice: Mouse
        (3, 1, 4, 1, 19.99),    # Alice: T-Shirt
        (4, 2, 3, 1, 799.99),   # Bob: Smartphone
        (5, 2, 5, 1, 49.99),    # Bob: Jeans
        (6, 2, 4, 1, 19.99),    # Bob: T-Shirt
        (7, 3, 6, 1, 39.99),    # Charlie: Book
        (8, 3, 7, 2, 24.99),    # Charlie: Garden Hose x2
        (9, 4, 1, 1, 1299.99),  # Diana: Laptop
        (10, 4, 2, 2, 29.99),   # Diana: Mouse x2
        (11, 4, 8, 1, 34.99),   # Diana: Desk Lamp
        (12, 4, 6, 1, 39.99),   # Diana: Book
        (13, 5, 4, 2, 19.99),   # Alice: T-Shirt x2
        (14, 5, 4, 1, 19.99)    # Alice: T-Shirt
    ]
    cursor.executemany("INSERT INTO order_items VALUES (?, ?, ?, ?, ?)", order_items_data)
    
    conn.commit()
    conn.close()
    
    return db_path

def run_natural_language_tests(agent: DatabaseAgent) -> None:
    """Run comprehensive natural language to SQL tests."""
    
    test_queries = [
        {
            "query": "How many customers do we have?",
            "expected_type": "count",
            "description": "Simple count query"
        },
        {
            "query": "Show me all customers from New York",
            "expected_type": "filter",
            "description": "Filtered selection"
        },
        {
            "query": "What are our top 3 selling products?",
            "expected_type": "aggregation",
            "description": "Complex aggregation with joins"
        },
        {
            "query": "List all orders placed in the last 30 days",
            "expected_type": "date_filter",
            "description": "Date-based filtering"
        },
        {
            "query": "Who spent the most money overall?",
            "expected_type": "ranking",
            "description": "Customer ranking by spending"
        },
        {
            "query": "Show me products that are low on stock (less than 30 units)",
            "expected_type": "threshold",
            "description": "Stock level filtering"
        },
        {
            "query": "What's the average order value?",
            "expected_type": "average",
            "description": "Statistical calculation"
        },
        {
            "query": "List all electronics products with their prices",
            "expected_type": "category_join",
            "description": "Category-based join query"
        }
    ]
    
    print(f"\n🧪 Testing Natural Language to SQL Conversion with Ollama")
    print("=" * 60)
    
    successful_queries = 0
    failed_queries = 0
    
    for i, test in enumerate(test_queries, 1):
        print(f"\n--- Test {i}: {test['description']} ---")
        print(f"📝 Query: '{test['query']}'")
        
        try:
            # Execute the query
            result = agent.query(test['query'])
            
            if result.success:
                print(f"✅ SUCCESS!")
                print(f"🔍 Generated SQL: {result.sql}")
                print(f"📊 Rows returned: {result.row_count}")
                print(f"⏱️  Execution time: {result.execution_time:.3f}s")
                
                # Print sample results
                if result.data and len(result.data) > 0:
                    print(f"📄 Sample data: {result.data[0] if len(result.data) > 0 else 'No data'}")
                
                successful_queries += 1
                
            else:
                print(f"❌ FAILED: {result.error}")
                failed_queries += 1
                
        except Exception as e:
            print(f"💥 EXCEPTION: {str(e)}")
            failed_queries += 1
        
        print("-" * 50)
    
    print(f"\n📊 Test Results Summary:")
    print(f"   ✅ Successful queries: {successful_queries}/{len(test_queries)}")
    print(f"   ❌ Failed queries: {failed_queries}/{len(test_queries)}")
    print(f"   📈 Success rate: {(successful_queries/len(test_queries)*100):.1f}%")

def main():
    """Run comprehensive Ollama-based database agent tests."""
    print("🚀 PocketFlow Database Agent - Ollama Integration Test")
    print("=" * 60)
    
    # Check if Ollama is available
    try:
        import requests
        response = requests.get("http://localhost:11434/api/version", timeout=5)
        if response.status_code == 200:
            print("✅ Ollama server is running")
        else:
            print("❌ Ollama server not responding properly")
            return 1
    except Exception as e:
        print(f"❌ Cannot connect to Ollama server: {e}")
        print("   Please make sure Ollama is running with: ollama serve")
        return 1
    
    # Create test database
    print("\n📋 Setting up test database...")
    db_path = create_comprehensive_test_database()
    db_url = f"sqlite:///{db_path}"
    print(f"✅ Test database created: {db_path}")
    
    try:
        # Configure agent to use Ollama
        print("\n🤖 Initializing Database Agent with Ollama...")
        config = AgentConfig.from_env()
        config.database.url = db_url
        config.database.type = "sqlite"
        config.llm.provider = "ollama"
        config.llm.model = "phi3.5:latest"
        config.llm.base_url = "http://localhost:11434"
        config.llm.temperature = 0.1
        config.security.allowed_operations = ["SELECT"]
        config.verbose = True
        
        agent = DatabaseAgent(config=config)
        print("✅ Agent initialized successfully")
        
        # Test basic functionality
        print("\n📊 Testing basic functionality...")
        summary = agent.get_schema_summary()
        print(f"✅ Schema loaded: {summary['table_count']} tables, {summary['total_columns']} columns")
        
        # Run comprehensive natural language tests
        run_natural_language_tests(agent)
        
        print(f"\n🎉 All tests completed!")
        
    except Exception as e:
        print(f"💥 Test failed: {e}")
        import traceback
        traceback.print_exc()
        return 1
        
    finally:
        # Cleanup
        if os.path.exists(db_path):
            os.remove(db_path)
            print(f"🧹 Cleaned up test database")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())