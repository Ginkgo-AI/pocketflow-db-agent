"""Example demonstrating PocketFlow integration with the Database Query Agent."""
import os
import sys
from typing import Dict, Any

# Import from local modules
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pocketflow import Flow
from nodes import (
    DatabaseQueryNode,
    SchemaAnalysisNode,
    QueryValidationNode,
    ResultFormatterNode,
    create_simple_query_flow,
    create_full_query_flow
)

def create_advanced_query_flow(database_url: str) -> Flow:
    """Create an advanced flow with multiple processing steps."""
    
    # Create nodes
    schema_node = SchemaAnalysisNode(
        database_url=database_url,
        config={"verbose": True},
        node_name="AnalyzeSchema"
    )
    
    query_node = DatabaseQueryNode(
        database_url=database_url,
        config={
            "verbose": True,
            "success_transition": "format_result",
            "error_transition": "query_error"
        },
        node_name="ExecuteQuery"
    )
    
    formatter_node = ResultFormatterNode(
        default_format="table",
        node_name="FormatResults"
    )
    
    # Connect nodes with transitions
    schema_node >> query_node
    query_node - "format_result" >> formatter_node
    
    return Flow(start=schema_node)

def run_simple_flow_example(database_url: str):
    """Demonstrate simple flow usage."""
    print("\n" + "="*50)
    print("SIMPLE FLOW EXAMPLE")
    print("="*50)
    
    # Create simple flow
    flow = create_simple_query_flow(database_url)
    
    # Test queries
    test_queries = [
        "How many customers are there?",
        "Show me all products under $50",
        "What cities do our customers live in?"
    ]
    
    for query in test_queries:
        print(f"\n🔍 Query: {query}")
        
        shared_data = {
            "natural_query": query,
            "query_options": {"format": "table"}
        }
        
        try:
            flow.run(shared_data)
            
            result = shared_data.get("query_result")
            if result and result.success:
                print(f"✅ Success! SQL: {result.sql}")
                print(f"📊 Rows returned: {result.row_count}")
            else:
                print(f"❌ Query failed: {result.error if result else 'No result'}")
                
        except Exception as e:
            print(f"💥 Flow error: {e}")

def run_advanced_flow_example(database_url: str):
    """Demonstrate advanced flow with multiple nodes."""
    print("\n" + "="*50)
    print("ADVANCED FLOW EXAMPLE")
    print("="*50)
    
    # Create advanced flow
    flow = create_advanced_query_flow(database_url)
    
    query = "Show me the top 3 customers by total order value"
    print(f"🔍 Query: {query}")
    
    shared_data = {
        "natural_query": query,
        "analysis_type": "summary",
        "format_type": "table",
        "print_result": True
    }
    
    try:
        flow.run(shared_data)
        
        # Check results
        if "schema_analysis" in shared_data:
            schema = shared_data["schema_analysis"]
            print(f"📋 Schema: {schema.get('table_count', 'unknown')} tables analyzed")
        
        if "query_result" in shared_data:
            result = shared_data["query_result"]
            print(f"📊 Query result: {result.success}")
            
            if "formatted_result" in shared_data:
                print("✨ Result successfully formatted")
        
    except Exception as e:
        print(f"💥 Advanced flow error: {e}")

def run_batch_processing_example(database_url: str):
    """Demonstrate batch processing multiple queries."""
    print("\n" + "="*50) 
    print("BATCH PROCESSING EXAMPLE")
    print("="*50)
    
    queries = [
        "Count total customers",
        "Count total products", 
        "Count total orders",
        "Show average order value",
        "List product categories"
    ]
    
    # Create flow for batch processing
    flow = create_simple_query_flow(database_url, config={"verbose": False})
    
    results = []
    
    for i, query in enumerate(queries, 1):
        print(f"Processing query {i}/{len(queries)}: {query}")
        
        shared_data = {
            "natural_query": query,
            "query_options": {"format": "json"}
        }
        
        try:
            flow.run(shared_data)
            result = shared_data.get("query_result")
            
            if result and result.success:
                results.append({
                    "query": query,
                    "sql": result.sql,
                    "row_count": result.row_count,
                    "execution_time": result.execution_time
                })
                print(f"  ✅ Success ({result.execution_time:.3f}s)")
            else:
                print(f"  ❌ Failed: {result.error if result else 'No result'}")
                
        except Exception as e:
            print(f"  💥 Error: {e}")
    
    # Summary
    print(f"\n📊 Batch Processing Summary:")
    print(f"   Successful queries: {len(results)}/{len(queries)}")
    
    if results:
        total_time = sum(r["execution_time"] for r in results)
        print(f"   Total execution time: {total_time:.3f}s")
        print(f"   Average time per query: {total_time/len(results):.3f}s")

def create_sample_database() -> str:
    """Create the same sample database as in main.py."""
    # Import the function from main.py to avoid duplication
    from main import create_sample_database
    return create_sample_database()

def main():
    """Run flow examples."""
    print("🔄 PocketFlow Database Query Agent - Flow Examples")
    print("=" * 60)
    
    # Set up environment
    if not os.getenv('OPENAI_API_KEY'):
        print("⚠️  Warning: OPENAI_API_KEY not set. Using mock client for demo.")
        os.environ['LLM_PROVIDER'] = 'mock'
    
    # Create sample database
    db_path = create_sample_database()
    db_url = f"sqlite:///{db_path}"
    
    try:
        # Run examples
        run_simple_flow_example(db_url)
        run_advanced_flow_example(db_url)
        run_batch_processing_example(db_url)
        
        print("\n🎉 All flow examples completed!")
        
    except Exception as e:
        print(f"💥 Example failed: {e}")
        return 1
        
    finally:
        # Cleanup
        if os.path.exists(db_path):
            os.remove(db_path)
            print(f"🧹 Cleaned up {db_path}")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())