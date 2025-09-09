"""Main example demonstrating the PocketFlow Database Query Agent."""
import os
import sys
from typing import Dict, Any, Optional

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()

# Add current directory to path for imports
sys.path.insert(0, '.')

from core.agent import DatabaseAgent, create_agent
from config import AgentConfig
from utils.rich_display import (
    rich_display, print_header, print_success, print_error,
    print_warning, print_table, print_section
)

def create_sample_database() -> str:
    """Create a sample SQLite database for demonstration."""
    import sqlite3
    from datetime import datetime, timedelta
    import random
    
    db_path = "sample_business.db"
    
    # Remove existing database
    if os.path.exists(db_path):
        os.remove(db_path)
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Create tables
    cursor.execute("""
    CREATE TABLE customers (
        customer_id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        city TEXT,
        country TEXT DEFAULT 'USA',
        registration_date DATE NOT NULL,
        is_active BOOLEAN DEFAULT 1
    )
    """)
    
    cursor.execute("""
    CREATE TABLE products (
        product_id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        category TEXT NOT NULL,
        price DECIMAL(10,2) NOT NULL,
        stock_quantity INTEGER DEFAULT 0,
        description TEXT,
        created_date DATE DEFAULT CURRENT_DATE
    )
    """)
    
    cursor.execute("""
    CREATE TABLE orders (
        order_id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_id INTEGER NOT NULL,
        order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        status TEXT CHECK(status IN ('pending', 'processing', 'shipped', 'delivered', 'cancelled')),
        total_amount DECIMAL(10,2),
        shipping_address TEXT,
        FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
    )
    """)
    
    cursor.execute("""
    CREATE TABLE order_items (
        order_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        quantity INTEGER NOT NULL CHECK (quantity > 0),
        unit_price DECIMAL(10,2) NOT NULL,
        FOREIGN KEY (order_id) REFERENCES orders (order_id),
        FOREIGN KEY (product_id) REFERENCES products (product_id)
    )
    """)
    
    # Insert sample data
    customers_data = [
        ('Alice Johnson', 'alice@email.com', 'New York', 'USA', '2023-01-15', 1),
        ('Bob Smith', 'bob@email.com', 'Los Angeles', 'USA', '2023-02-20', 1),
        ('Charlie Brown', 'charlie@email.com', 'Chicago', 'USA', '2023-03-10', 1),
        ('Diana Ross', 'diana@email.com', 'Houston', 'USA', '2023-04-05', 1),
        ('Eve Wilson', 'eve@email.com', 'Phoenix', 'USA', '2023-05-12', 0),
    ]
    
    cursor.executemany(
        "INSERT INTO customers (name, email, city, country, registration_date, is_active) VALUES (?, ?, ?, ?, ?, ?)",
        customers_data
    )
    
    products_data = [
        ('Laptop Pro', 'Electronics', 1299.99, 25, 'High-performance laptop'),
        ('Wireless Mouse', 'Electronics', 29.99, 150, 'Ergonomic wireless mouse'),
        ('Office Chair', 'Furniture', 249.99, 45, 'Comfortable office chair'),
        ('Coffee Maker', 'Appliances', 89.99, 30, 'Automatic drip coffee maker'),
        ('Desk Lamp', 'Furniture', 39.99, 60, 'LED desk lamp with adjustable arm'),
        ('Smartphone', 'Electronics', 799.99, 40, 'Latest model smartphone'),
        ('Water Bottle', 'Accessories', 19.99, 200, 'Stainless steel water bottle'),
        ('Notebook Set', 'Office', 15.99, 100, 'Set of 3 lined notebooks'),
    ]
    
    cursor.executemany(
        "INSERT INTO products (name, category, price, stock_quantity, description) VALUES (?, ?, ?, ?, ?)",
        products_data
    )
    
    # Generate orders
    order_statuses = ['pending', 'processing', 'shipped', 'delivered', 'cancelled']
    for i in range(20):
        customer_id = random.randint(1, 5)
        status = random.choice(order_statuses)
        order_date = datetime.now() - timedelta(days=random.randint(1, 90))
        
        cursor.execute(
            "INSERT INTO orders (customer_id, order_date, status, shipping_address) VALUES (?, ?, ?, ?)",
            (customer_id, order_date.isoformat(), status, f"{random.randint(100, 999)} Main St")
        )
        
        order_id = cursor.lastrowid
        
        # Add order items
        num_items = random.randint(1, 4)
        total_amount = 0
        
        for _ in range(num_items):
            product_id = random.randint(1, 8)
            quantity = random.randint(1, 3)
            
            # Get product price
            cursor.execute("SELECT price FROM products WHERE product_id = ?", (product_id,))
            unit_price = cursor.fetchone()[0]
            
            cursor.execute(
                "INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES (?, ?, ?, ?)",
                (order_id, product_id, quantity, unit_price)
            )
            
            total_amount += quantity * unit_price
        
        # Update order total
        cursor.execute("UPDATE orders SET total_amount = ? WHERE order_id = ?", (total_amount, order_id))
    
    conn.commit()
    conn.close()
    
    print(f"Sample database created: {db_path}")
    return db_path

def run_examples(agent: DatabaseAgent):
    """Run example queries to demonstrate the agent."""
    
    examples = [
        "How many customers do we have?",
        "Show me all products in the Electronics category",
        "What are the top 5 customers by total order amount?",
        "List all pending orders with customer details",
        "What's the average order value for each city?",
        "Show me products that are low on stock (less than 50 units)",
        "How many orders were placed in the last 30 days?",
        "What are our most popular product categories by sales volume?",
    ]
    
    print_section("RUNNING EXAMPLE QUERIES")
    
    for i, query in enumerate(examples, 1):
        rich_display.print_example_header(i, query)
        
        try:
            result = agent.query(query, options={
                'format': 'table',
                'include_metadata': True
            })
            
            if result.success:
                # Build metadata for display
                metadata = {
                    'execution_time': result.execution_time,
                    'row_count': result.row_count
                }
                
                print_success("Success!", result.sql, metadata)
                
                # Display the actual data in a rich table
                if result.data:
                    print_table(result.data, f"Results ({result.row_count} rows)")
                else:
                    rich_display.console.print("[dim]No data returned[/dim]")
                
                # Show warnings if any
                if result.validation_warnings:
                    print_warning("Query executed with warnings", result.validation_warnings)
                    
            else:
                print_error("Query failed", result.error)
                
        except Exception as e:
            print_error("Unexpected error", str(e))
        
        rich_display.print_separator()

def interactive_mode(agent: DatabaseAgent):
    """Run interactive query mode."""
    print_section("INTERACTIVE MODE")
    
    rich_display.console.print("[bold cyan]Enter natural language queries (type 'quit' to exit, 'help' for commands)[/bold cyan]")
    rich_display.console.print("[dim]Available commands: help, schema, stats, quit/exit[/dim]\n")
    
    session_id = agent.create_session()
    
    while True:
        try:
            query = rich_display.prompt_input("Query").strip()
            
            if query.lower() in ['quit', 'exit']:
                break
            elif query.lower() == 'help':
                help_text = """[bold cyan]Available commands:[/bold cyan]
  [green]help[/green]     - Show this help message
  [green]schema[/green]   - Show database schema summary
  [green]stats[/green]    - Show agent statistics
  [green]quit/exit[/green] - Exit interactive mode"""
                rich_display.console.print(help_text)
                continue
            elif query.lower() == 'schema':
                schema = agent.get_schema_summary()
                rich_display.print_schema_summary(schema)
                continue
            elif query.lower() == 'stats':
                stats = agent.get_statistics()
                rich_display.print_statistics(stats)
                continue
            elif not query:
                continue
            
            # Process the query
            result = agent.query(query, options={'format': 'table'}, session_id=session_id)
            
            if result.success:
                metadata = {
                    'execution_time': result.execution_time,
                    'row_count': result.row_count
                }
                print_success("Query executed successfully", result.sql, metadata)
                
                if result.data:
                    print_table(result.data)
                else:
                    rich_display.console.print("[dim]No data returned[/dim]")
            else:
                print_error("Query failed", result.error)
                
        except KeyboardInterrupt:
            rich_display.console.print("\n[bold yellow]👋 Goodbye![/bold yellow]")
            break
        except Exception as e:
            print_error("Unexpected error", str(e))

def main():
    """Main function demonstrating the Database Query Agent."""
    print_header("PocketFlow Database Query Agent", "Enhanced CLI Demo")
    
    # Set up environment - check if we have a valid LLM provider configured
    llm_provider = os.getenv('LLM_PROVIDER', 'openai').lower()
    
    if llm_provider == 'openai' and not os.getenv('OPENAI_API_KEY'):
        rich_display.console.print("[bold yellow]⚠️  Warning:[/bold yellow] OPENAI_API_KEY not set. Using mock client for demo.")
        os.environ['LLM_PROVIDER'] = 'mock'
    elif llm_provider == 'anthropic' and not os.getenv('ANTHROPIC_API_KEY'):
        rich_display.console.print("[bold yellow]⚠️  Warning:[/bold yellow] ANTHROPIC_API_KEY not set. Using mock client for demo.")
        os.environ['LLM_PROVIDER'] = 'mock'
    elif llm_provider == 'ollama':
        rich_display.console.print("[bold green]🦙 Using Ollama for local LLM processing[/bold green]")
    
    # Create sample database
    with rich_display.show_progress("Creating sample database...") as progress:
        task = progress.add_task("Setting up data...", total=1)
        db_path = create_sample_database()
        progress.update(task, completed=1)
    
    db_url = f"sqlite:///{db_path}"
    
    # Create agent with configuration
    rich_display.console.print("\n[bold blue]📊 Initializing Database Agent...[/bold blue]")
    
    try:
        # Create agent configuration
        config = AgentConfig.from_env()
        config.database.url = db_url
        config.database.type = "sqlite"
        config.security.allowed_operations = ["SELECT"]  # Read-only for demo
        config.cache.enabled = True
        config.verbose = True
        
        # Initialize agent
        agent = DatabaseAgent(config=config)
        
        # Validate setup
        if agent.validate_connection():
            rich_display.console.print("[bold green]✅ Agent initialized successfully![/bold green]")
            
            # Show schema summary
            schema = agent.get_schema_summary()
            rich_display.print_schema_summary(schema)
            
            # Run examples
            if len(sys.argv) > 1 and sys.argv[1] == "--interactive":
                interactive_mode(agent)
            else:
                run_examples(agent)
                
                # Offer interactive mode
                if rich_display.prompt_confirm("Would you like to try interactive mode?"):
                    interactive_mode(agent)
            
        else:
            print_error("Failed to validate agent setup")
            
    except Exception as e:
        print_error("Failed to initialize agent", str(e))
        return 1
    
    finally:
        # Cleanup
        if 'agent' in locals():
            agent.close()
        
        # Optionally remove sample database
        if rich_display.prompt_confirm("Remove sample database?") and os.path.exists(db_path):
            os.remove(db_path)
            rich_display.console.print(f"[dim]🗑️  Removed {db_path}[/dim]")
    
    rich_display.console.print("\n[bold blue]👋 Thank you for trying PocketFlow Database Query Agent![/bold blue]")
    return 0

if __name__ == "__main__":
    sys.exit(main())