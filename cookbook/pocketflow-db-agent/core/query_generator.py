"""SQL query generation from natural language analysis."""
import re
import json
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
import logging

from .query_analyzer import QueryAnalysisResult, QueryType, QueryIntent, QueryComplexity
from .schema_manager import SchemaManager, TableSchema, ColumnSchema, ColumnType
from utils.llm_client import LLMClient

logger = logging.getLogger(__name__)

@dataclass
class QueryGenerationContext:
    """Context information for query generation."""
    analysis: QueryAnalysisResult
    schema_manager: SchemaManager
    relevant_tables: List[str]
    relevant_columns: Dict[str, List[str]]  # table -> columns
    suggested_joins: List[Tuple[str, str, str]]
    database_type: str = "sqlite"

@dataclass
class GeneratedQuery:
    """Generated SQL query with metadata."""
    sql: str
    explanation: str
    confidence: float
    tables_used: List[str]
    columns_used: Dict[str, List[str]]
    query_type: QueryType
    estimated_complexity: QueryComplexity
    warnings: List[str]
    metadata: Dict[str, Any]

class QueryGenerator:
    """Generates SQL queries from natural language analysis."""
    
    def __init__(self, llm_client: LLMClient, database_type: str = "sqlite"):
        """Initialize the query generator."""
        self.llm_client = llm_client
        self.database_type = database_type
        self.query_templates = self._load_query_templates()
        
    def generate_query(self, 
                      analysis: QueryAnalysisResult, 
                      schema_manager: SchemaManager,
                      options: Optional[Dict[str, Any]] = None) -> GeneratedQuery:
        """Generate SQL query from analysis results."""
        options = options or {}
        
        # Build generation context
        context = self._build_context(analysis, schema_manager)
        
        # Always use LLM for query generation to ensure schema accuracy
        # Template generation disabled due to schema context issues
        logger.debug("Generating query using LLM")
        return self._generate_with_llm(context, options)
    
    def _build_context(self, 
                      analysis: QueryAnalysisResult, 
                      schema_manager: SchemaManager) -> QueryGenerationContext:
        """Build context for query generation."""
        # Find relevant tables
        relevant_tables = self._find_relevant_tables(analysis, schema_manager)
        
        # Find relevant columns
        relevant_columns = self._find_relevant_columns(analysis, schema_manager, relevant_tables)
        
        # Suggest joins if multiple tables
        suggested_joins = []
        if len(relevant_tables) > 1:
            suggested_joins = schema_manager.suggest_joins(relevant_tables)
        
        return QueryGenerationContext(
            analysis=analysis,
            schema_manager=schema_manager,
            relevant_tables=relevant_tables,
            relevant_columns=relevant_columns,
            suggested_joins=suggested_joins,
            database_type=self.database_type
        )
    
    def _find_relevant_tables(self, 
                             analysis: QueryAnalysisResult, 
                             schema_manager: SchemaManager) -> List[str]:
        """Find tables relevant to the query."""
        relevant_tables = []
        all_tables = schema_manager.get_all_tables()
        
        # Direct entity matches
        for entity in analysis.entities:
            # Try exact matches first
            for table_name in all_tables:
                if entity.lower() == table_name.lower():
                    relevant_tables.append(table_name)
                    continue
            
            # Try partial matches
            for table_name in all_tables:
                if entity.lower() in table_name.lower() or table_name.lower() in entity.lower():
                    if table_name not in relevant_tables:
                        relevant_tables.append(table_name)
        
        # If no direct matches, try semantic matching
        if not relevant_tables:
            relevant_tables = self._semantic_table_matching(analysis, all_tables)
        
        # If still no matches, include all tables (let LLM decide)
        if not relevant_tables:
            logger.warning("No relevant tables found, including all tables")
            relevant_tables = list(all_tables.keys())[:5]  # Limit to first 5 tables
        
        return relevant_tables[:3]  # Limit to 3 tables for complexity
    
    def _find_relevant_columns(self, 
                              analysis: QueryAnalysisResult, 
                              schema_manager: SchemaManager, 
                              relevant_tables: List[str]) -> Dict[str, List[str]]:
        """Find relevant columns for each table."""
        relevant_columns = {}
        
        for table_name in relevant_tables:
            table_schema = schema_manager.get_table_schema(table_name)
            if not table_schema:
                continue
                
            columns = []
            
            # Add columns matching attributes in the query
            for attribute in analysis.attributes:
                matching_col = self._find_matching_column(attribute, table_schema)
                if matching_col and matching_col not in columns:
                    columns.append(matching_col)
            
            # Add columns based on query intent
            intent_columns = self._get_columns_for_intent(analysis.intent, table_schema)
            for col in intent_columns:
                if col not in columns:
                    columns.append(col)
            
            # Add primary key if not already included
            for pk in table_schema.primary_keys:
                if pk not in columns:
                    columns.append(pk)
            
            # Limit columns per table
            relevant_columns[table_name] = columns[:10]
        
        return relevant_columns
    
    def _find_matching_column(self, attribute: str, table_schema: TableSchema) -> Optional[str]:
        """Find column matching an attribute name."""
        attribute_lower = attribute.lower()
        
        # Exact match
        for col_name in table_schema.columns:
            if col_name.lower() == attribute_lower:
                return col_name
        
        # Partial match
        for col_name in table_schema.columns:
            if attribute_lower in col_name.lower() or col_name.lower() in attribute_lower:
                return col_name
        
        return None
    
    def _get_columns_for_intent(self, intent: QueryIntent, table_schema: TableSchema) -> List[str]:
        """Get columns suitable for the query intent."""
        columns = []
        
        if intent == QueryIntent.COUNT_RECORDS:
            # For counting, primary key is usually sufficient
            columns.extend(table_schema.primary_keys)
        
        elif intent == QueryIntent.SUMMARIZE:
            # For summarization, get numeric columns
            columns.extend(table_schema.get_numeric_columns())
        
        elif intent == QueryIntent.FIND_SPECIFIC:
            # For finding, get searchable columns
            columns.extend(table_schema.get_searchable_columns())
        
        elif intent == QueryIntent.TREND_ANALYSIS:
            # For trends, get date and numeric columns
            columns.extend(table_schema.get_date_columns())
            columns.extend(table_schema.get_numeric_columns())
        
        return columns[:5]  # Limit columns
    
    def _semantic_table_matching(self, analysis: QueryAnalysisResult, all_tables: Dict[str, TableSchema]) -> List[str]:
        """Perform semantic matching of entities to tables."""
        # Simple semantic mappings
        entity_mappings = {
            'user': ['users', 'user', 'customer', 'customers', 'client', 'clients'],
            'order': ['orders', 'order', 'purchase', 'purchases', 'sale', 'sales'],
            'product': ['products', 'product', 'item', 'items', 'goods'],
            'employee': ['employees', 'employee', 'staff', 'worker', 'workers'],
            'company': ['companies', 'company', 'organization', 'organizations']
        }
        
        relevant_tables = []
        
        for entity in analysis.entities:
            entity_lower = entity.lower()
            for semantic_type, table_variants in entity_mappings.items():
                if any(variant in entity_lower for variant in table_variants):
                    for table_name in all_tables:
                        if any(variant in table_name.lower() for variant in table_variants):
                            if table_name not in relevant_tables:
                                relevant_tables.append(table_name)
        
        return relevant_tables
    
    def _try_template_generation(self, context: QueryGenerationContext) -> Optional[GeneratedQuery]:
        """Try to generate query using templates for simple cases."""
        analysis = context.analysis
        
        # Simple SELECT template
        if (analysis.query_type == QueryType.SELECT and 
            len(context.relevant_tables) == 1 and 
            analysis.intent in [QueryIntent.RETRIEVE_DATA, QueryIntent.FIND_SPECIFIC]):
            
            return self._generate_simple_select(context)
        
        # Simple COUNT template
        if (analysis.query_type == QueryType.AGGREGATION and 
            analysis.intent == QueryIntent.COUNT_RECORDS and 
            len(context.relevant_tables) == 1):
            
            return self._generate_simple_count(context)
        
        return None
    
    def _generate_simple_select(self, context: QueryGenerationContext) -> GeneratedQuery:
        """Generate a simple SELECT query using templates."""
        table_name = context.relevant_tables[0]
        columns = context.relevant_columns.get(table_name, ['*'])
        
        # Build SELECT clause
        if '*' in columns:
            select_clause = '*'
        else:
            select_clause = ', '.join(columns[:5])  # Limit columns
        
        # Build WHERE clause from conditions
        where_clause = self._build_where_clause(context.analysis.conditions, table_name)
        
        # Build complete query
        sql = f"SELECT {select_clause} FROM {table_name}"
        if where_clause:
            sql += f" WHERE {where_clause}"
        
        # Add LIMIT for safety
        sql += " LIMIT 100"
        
        return GeneratedQuery(
            sql=sql,
            explanation=f"Simple SELECT query from {table_name}",
            confidence=0.8,
            tables_used=[table_name],
            columns_used={table_name: columns},
            query_type=QueryType.SELECT,
            estimated_complexity=QueryComplexity.SIMPLE,
            warnings=[],
            metadata={'generation_method': 'template'}
        )
    
    def _generate_simple_count(self, context: QueryGenerationContext) -> GeneratedQuery:
        """Generate a simple COUNT query using templates."""
        table_name = context.relevant_tables[0]
        
        # Build WHERE clause from conditions
        where_clause = self._build_where_clause(context.analysis.conditions, table_name)
        
        # Build complete query
        sql = f"SELECT COUNT(*) as record_count FROM {table_name}"
        if where_clause:
            sql += f" WHERE {where_clause}"
        
        return GeneratedQuery(
            sql=sql,
            explanation=f"Count records in {table_name}",
            confidence=0.9,
            tables_used=[table_name],
            columns_used={table_name: ['*']},
            query_type=QueryType.AGGREGATION,
            estimated_complexity=QueryComplexity.SIMPLE,
            warnings=[],
            metadata={'generation_method': 'template'}
        )
    
    def _build_where_clause(self, conditions: List[str], table_name: str) -> str:
        """Build WHERE clause from extracted conditions."""
        if not conditions:
            return ""
        
        # Simple condition mapping
        where_parts = []
        for condition in conditions[:3]:  # Limit conditions
            # This is a simplified version - in practice, you'd want more sophisticated parsing
            if condition.strip():
                where_parts.append(f"column_name LIKE '%{condition}%'")
        
        return " AND ".join(where_parts) if where_parts else ""
    
    def _generate_with_llm(self, 
                          context: QueryGenerationContext, 
                          options: Dict[str, Any]) -> GeneratedQuery:
        """Generate query using LLM."""
        # Build schema context
        schema_context = self._build_schema_context(context)
        
        # Build prompt
        prompt = self._build_llm_prompt(context, schema_context, options)
        
        # Get LLM response
        try:
            response = self.llm_client.generate_completion(prompt)
            return self._parse_llm_response(response, context)
        except Exception as e:
            logger.error(f"LLM query generation failed: {e}")
            raise RuntimeError(f"Failed to generate query with LLM: {e}")
    
    def _build_schema_context(self, context: QueryGenerationContext) -> str:
        """Build detailed schema context for LLM prompt."""
        schema_parts = []
        
        # Get all tables with their complete schema
        all_tables = context.schema_manager.get_all_tables()
        
        for table_name, table_schema in all_tables.items():
            table_desc = f"\nTable: {table_name} (rows: {table_schema.row_count or 'unknown'})"
            table_desc += "\nColumns:"
            
            # Show ALL columns for better context
            for col_name, col_schema in table_schema.columns.items():
                col_desc = f"  - {col_name} ({col_schema.type.value}"
                if not col_schema.nullable:
                    col_desc += ", NOT NULL"
                if col_schema.primary_key:
                    col_desc += ", PRIMARY KEY"
                if col_schema.foreign_key:
                    col_desc += f", REFERENCES {col_schema.foreign_key}"
                col_desc += ")"
                
                # Add sample values if available
                if col_schema.sample_values:
                    samples = ", ".join(str(v) for v in col_schema.sample_values[:3])
                    col_desc += f" [examples: {samples}]"
                
                table_desc += f"\n{col_desc}"
            
            schema_parts.append(table_desc)
        
        return "\n".join(schema_parts)
    
    def _build_llm_prompt(self, 
                         context: QueryGenerationContext, 
                         schema_context: str, 
                         options: Dict[str, Any]) -> str:
        """Build prompt for LLM query generation."""
        analysis = context.analysis
        
        prompt = f"""You are an expert SQL query generator. Generate a {self.database_type.upper()} query based on the following information.

Natural Language Query: "{analysis.original_query}"

Database Schema:
{schema_context}

Query Analysis:
- Type: {analysis.query_type.value}
- Intent: {analysis.intent.value}
- Complexity: {analysis.complexity.value}
- Entities: {', '.join(analysis.entities)}
- Attributes: {', '.join(analysis.attributes)}
- Conditions: {', '.join(analysis.conditions)}
- Aggregations: {', '.join(analysis.aggregations)}

"""

        if context.suggested_joins:
            prompt += f"""
Suggested Joins:
{chr(10).join([f"- {join[2]}" for join in context.suggested_joins[:3]])}
"""

        prompt += f"""
Requirements:
1. Generate a valid {self.database_type.upper()} query
2. Use only the provided tables and columns
3. Include appropriate WHERE clauses for any conditions
4. Add LIMIT clause for safety (max 1000 rows)
5. Ensure query is secure (no SQL injection risks)

Response Format:
Please respond with a JSON object containing:
- "sql": The SQL query
- "explanation": Brief explanation of the query
- "confidence": Confidence score (0.0-1.0)
- "warnings": Any warnings or limitations

Example:
{{"sql": "SELECT column1, column2 FROM table1 WHERE condition LIMIT 100", "explanation": "Retrieves specific columns with conditions", "confidence": 0.9, "warnings": []}}
"""

        return prompt
    
    def _parse_llm_response(self, response: str, context: QueryGenerationContext) -> GeneratedQuery:
        """Parse LLM response into GeneratedQuery."""
        try:
            # Try to extract JSON from response with better patterns
            # Look for JSON blocks wrapped in ```json or just plain JSON
            json_patterns = [
                r'```json\s*(\{.*?\})\s*```',  # JSON in code blocks
                r'```\s*(\{.*?\})\s*```',      # JSON in generic code blocks
                r'(\{[^{}]*"sql"[^{}]*\})',    # Simple JSON with sql field
                r'(\{.*\})'                    # Any JSON-like structure
            ]
            
            json_data = None
            for pattern in json_patterns:
                json_match = re.search(pattern, response, re.DOTALL)
                if json_match:
                    try:
                        json_data = json.loads(json_match.group(1))
                        break
                    except json.JSONDecodeError:
                        continue
            
            if not json_data:
                raise ValueError(f"No valid JSON found in LLM response. Response: {response[:200]}...")
            
            data = json_data
            
            # Validate required fields
            required_fields = ['sql', 'explanation', 'confidence']
            for field in required_fields:
                if field not in data:
                    raise ValueError(f"Missing required field: {field}")
            
            # Extract tables and columns used from SQL
            tables_used, columns_used = self._extract_tables_columns_from_sql(data['sql'])
            
            return GeneratedQuery(
                sql=data['sql'],
                explanation=data['explanation'],
                confidence=float(data['confidence']),
                tables_used=tables_used,
                columns_used=columns_used,
                query_type=context.analysis.query_type,
                estimated_complexity=context.analysis.complexity,
                warnings=data.get('warnings', []),
                metadata={'generation_method': 'llm', 'raw_response': response}
            )
            
        except Exception as e:
            logger.error(f"Failed to parse LLM response: {e}")
            # Fallback: try to extract SQL directly
            sql_match = re.search(r'(SELECT.*?(?:LIMIT \d+)?)', response, re.DOTALL | re.IGNORECASE)
            if sql_match:
                sql = sql_match.group(1).strip()
                tables_used, columns_used = self._extract_tables_columns_from_sql(sql)
                
                return GeneratedQuery(
                    sql=sql,
                    explanation="Generated from LLM response (partial parsing)",
                    confidence=0.6,
                    tables_used=tables_used,
                    columns_used=columns_used,
                    query_type=context.analysis.query_type,
                    estimated_complexity=context.analysis.complexity,
                    warnings=["Response parsing incomplete"],
                    metadata={'generation_method': 'llm_fallback', 'parse_error': str(e)}
                )
            
            raise RuntimeError(f"Failed to parse LLM response: {e}")
    
    def _extract_tables_columns_from_sql(self, sql: str) -> Tuple[List[str], Dict[str, List[str]]]:
        """Extract tables and columns used from SQL query."""
        tables_used = []
        columns_used = {}
        
        sql_upper = sql.upper()
        
        # Extract tables from FROM clause
        from_match = re.search(r'FROM\s+(\w+)', sql_upper)
        if from_match:
            tables_used.append(from_match.group(1).lower())
        
        # Extract tables from JOIN clauses
        join_matches = re.findall(r'JOIN\s+(\w+)', sql_upper)
        for match in join_matches:
            if match.lower() not in tables_used:
                tables_used.append(match.lower())
        
        # Extract columns (simplified - would need more sophisticated parsing for real use)
        select_match = re.search(r'SELECT\s+(.*?)\s+FROM', sql_upper, re.DOTALL)
        if select_match:
            columns_part = select_match.group(1)
            if '*' in columns_part:
                for table in tables_used:
                    columns_used[table] = ['*']
            else:
                # Simple column extraction
                columns = [col.strip() for col in columns_part.split(',')]
                if tables_used:
                    columns_used[tables_used[0]] = columns
        
        return tables_used, columns_used
    
    def _load_query_templates(self) -> Dict[str, str]:
        """Load query templates for common patterns."""
        return {
            'simple_select': "SELECT {columns} FROM {table} WHERE {conditions} LIMIT {limit}",
            'simple_count': "SELECT COUNT(*) FROM {table} WHERE {conditions}",
            'simple_sum': "SELECT SUM({column}) FROM {table} WHERE {conditions}",
            'simple_avg': "SELECT AVG({column}) FROM {table} WHERE {conditions}",
            'group_by': "SELECT {group_columns}, {agg_function}({agg_column}) FROM {table} WHERE {conditions} GROUP BY {group_columns}",
            'inner_join': "SELECT {columns} FROM {table1} INNER JOIN {table2} ON {join_condition} WHERE {conditions} LIMIT {limit}"
        }