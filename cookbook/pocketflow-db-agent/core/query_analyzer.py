"""Query analysis and classification module."""
import re
from enum import Enum
from typing import Dict, Any, List, Optional, Set
from dataclasses import dataclass
from pydantic import BaseModel, Field

class QueryType(Enum):
    """Types of database queries."""
    SELECT = "select"
    INSERT = "insert"
    UPDATE = "update"
    DELETE = "delete"
    CREATE = "create"
    DROP = "drop"
    ALTER = "alter"
    ANALYTICS = "analytics"
    AGGREGATION = "aggregation"
    JOIN = "join"
    UNKNOWN = "unknown"

class QueryIntent(Enum):
    """Intent behind the query."""
    RETRIEVE_DATA = "retrieve_data"
    COUNT_RECORDS = "count_records"
    FIND_SPECIFIC = "find_specific"
    SUMMARIZE = "summarize"
    COMPARE = "compare"
    TREND_ANALYSIS = "trend_analysis"
    MODIFY_DATA = "modify_data"
    SCHEMA_OPERATION = "schema_operation"
    UNKNOWN = "unknown"

class QueryComplexity(Enum):
    """Complexity level of the query."""
    SIMPLE = "simple"          # Single table, basic conditions
    MODERATE = "moderate"      # Multiple tables, joins, some aggregation
    COMPLEX = "complex"        # Complex joins, subqueries, advanced functions
    ADVANCED = "advanced"      # Window functions, CTEs, complex analytics

@dataclass
class QueryAnalysisResult:
    """Result of query analysis."""
    original_query: str
    query_type: QueryType
    intent: QueryIntent
    complexity: QueryComplexity
    entities: List[str]  # Tables/entities mentioned
    attributes: List[str]  # Columns/attributes mentioned
    conditions: List[str]  # Conditions/filters mentioned
    aggregations: List[str]  # Aggregation functions needed
    joins: List[str]  # Join relationships
    time_references: List[str]  # Time-based references
    numeric_references: List[str]  # Numeric references
    confidence: float  # Confidence in analysis
    metadata: Dict[str, Any]  # Additional metadata

class QueryAnalyzer:
    """Analyzes natural language queries to understand intent and structure."""
    
    # Keyword patterns for different query types
    SELECT_PATTERNS = [
        r'\b(?:show|list|get|find|select|display|view|what|which|how many)\b',
        r'\b(?:all|every|total|count|sum|average|avg|max|min)\b'
    ]
    
    INSERT_PATTERNS = [
        r'\b(?:add|insert|create|new|register)\b',
        r'\b(?:record|entry|row)\b'
    ]
    
    UPDATE_PATTERNS = [
        r'\b(?:update|modify|change|edit|set)\b',
        r'\b(?:to|with|as)\b'
    ]
    
    DELETE_PATTERNS = [
        r'\b(?:delete|remove|drop)\b',
        r'\b(?:record|entry|row)\b'
    ]
    
    # Intent patterns
    COUNT_PATTERNS = [
        r'\b(?:how many|count|number of|total)\b',
        r'\b(?:records|rows|entries|items)\b'
    ]
    
    FIND_PATTERNS = [
        r'\b(?:find|search|look for|get|where)\b',
        r'\b(?:specific|particular|exact)\b'
    ]
    
    SUMMARY_PATTERNS = [
        r'\b(?:sum|total|average|avg|mean|max|min)\b',
        r'\b(?:by|per|group|category)\b'
    ]
    
    COMPARISON_PATTERNS = [
        r'\b(?:compare|versus|vs|difference|between)\b',
        r'\b(?:higher|lower|greater|less|more|fewer)\b'
    ]
    
    # Time-related patterns
    TIME_PATTERNS = [
        r'\b(?:today|yesterday|tomorrow|now|current)\b',
        r'\b(?:this|last|next)\s+(?:year|month|week|day|hour)\b',
        r'\b(?:in|during|since|before|after|between)\s+\d{4}\b',
        r'\b(?:january|february|march|april|may|june|july|august|september|october|november|december)\b',
        r'\b\d{1,2}[-/]\d{1,2}[-/]\d{2,4}\b'
    ]
    
    # Numeric patterns
    NUMERIC_PATTERNS = [
        r'\b\d+(?:\.\d+)?\b',
        r'\b(?:first|second|third|top|bottom)\s+\d+\b',
        r'\b(?:greater|less|more|fewer)\s+than\s+\d+\b'
    ]
    
    def __init__(self):
        """Initialize the query analyzer."""
        self.entity_cache = {}
        self.attribute_cache = {}
        
    def analyze(self, query: str, schema_context: Optional[Dict] = None) -> QueryAnalysisResult:
        """Analyze a natural language query."""
        query_lower = query.lower().strip()
        
        # Determine query type
        query_type = self._classify_query_type(query_lower)
        
        # Determine intent
        intent = self._determine_intent(query_lower, query_type)
        
        # Determine complexity
        complexity = self._assess_complexity(query_lower)
        
        # Extract entities and attributes
        entities = self._extract_entities(query_lower, schema_context)
        attributes = self._extract_attributes(query_lower, schema_context)
        
        # Extract conditions and filters
        conditions = self._extract_conditions(query_lower)
        
        # Extract aggregations
        aggregations = self._extract_aggregations(query_lower)
        
        # Extract joins
        joins = self._extract_joins(query_lower)
        
        # Extract time references
        time_references = self._extract_time_references(query_lower)
        
        # Extract numeric references
        numeric_references = self._extract_numeric_references(query_lower)
        
        # Calculate confidence
        confidence = self._calculate_confidence(query_type, intent, entities, attributes)
        
        # Additional metadata
        metadata = {
            'word_count': len(query.split()),
            'has_aggregation': len(aggregations) > 0,
            'has_joins': len(joins) > 0,
            'has_time_filter': len(time_references) > 0,
            'has_numeric_filter': len(numeric_references) > 0
        }
        
        return QueryAnalysisResult(
            original_query=query,
            query_type=query_type,
            intent=intent,
            complexity=complexity,
            entities=entities,
            attributes=attributes,
            conditions=conditions,
            aggregations=aggregations,
            joins=joins,
            time_references=time_references,
            numeric_references=numeric_references,
            confidence=confidence,
            metadata=metadata
        )
    
    def _classify_query_type(self, query: str) -> QueryType:
        """Classify the type of query."""
        # Check for each query type
        for pattern in self.SELECT_PATTERNS:
            if re.search(pattern, query, re.IGNORECASE):
                return QueryType.SELECT
                
        for pattern in self.INSERT_PATTERNS:
            if re.search(pattern, query, re.IGNORECASE):
                return QueryType.INSERT
                
        for pattern in self.UPDATE_PATTERNS:
            if re.search(pattern, query, re.IGNORECASE):
                return QueryType.UPDATE
                
        for pattern in self.DELETE_PATTERNS:
            if re.search(pattern, query, re.IGNORECASE):
                return QueryType.DELETE
        
        # Check for aggregation patterns
        if re.search(r'\b(?:sum|count|avg|average|max|min|total)\b', query):
            return QueryType.AGGREGATION
            
        # Check for analytics patterns
        if re.search(r'\b(?:trend|analysis|report|dashboard|metric)\b', query):
            return QueryType.ANALYTICS
            
        return QueryType.UNKNOWN
    
    def _determine_intent(self, query: str, query_type: QueryType) -> QueryIntent:
        """Determine the intent behind the query."""
        # Count intent
        for pattern in self.COUNT_PATTERNS:
            if re.search(pattern, query, re.IGNORECASE):
                return QueryIntent.COUNT_RECORDS
        
        # Find specific intent
        for pattern in self.FIND_PATTERNS:
            if re.search(pattern, query, re.IGNORECASE):
                return QueryIntent.FIND_SPECIFIC
        
        # Summary intent
        for pattern in self.SUMMARY_PATTERNS:
            if re.search(pattern, query, re.IGNORECASE):
                return QueryIntent.SUMMARIZE
        
        # Comparison intent
        for pattern in self.COMPARISON_PATTERNS:
            if re.search(pattern, query, re.IGNORECASE):
                return QueryIntent.COMPARE
        
        # Trend analysis intent
        if re.search(r'\b(?:trend|over time|growth|decline|change)\b', query):
            return QueryIntent.TREND_ANALYSIS
        
        # Based on query type
        if query_type in [QueryType.INSERT, QueryType.UPDATE, QueryType.DELETE]:
            return QueryIntent.MODIFY_DATA
        elif query_type in [QueryType.CREATE, QueryType.DROP, QueryType.ALTER]:
            return QueryIntent.SCHEMA_OPERATION
        elif query_type == QueryType.SELECT:
            return QueryIntent.RETRIEVE_DATA
            
        return QueryIntent.UNKNOWN
    
    def _assess_complexity(self, query: str) -> QueryComplexity:
        """Assess the complexity of the query."""
        complexity_score = 0
        
        # Check for complexity indicators
        if re.search(r'\b(?:join|inner|left|right|outer)\b', query):
            complexity_score += 2
        if re.search(r'\b(?:group by|order by|having)\b', query):
            complexity_score += 1
        if re.search(r'\b(?:subquery|nested|exists|in)\b', query):
            complexity_score += 3
        if re.search(r'\b(?:window|partition|row_number|rank)\b', query):
            complexity_score += 4
        if re.search(r'\b(?:with|cte|recursive)\b', query):
            complexity_score += 4
        
        # Count number of conditions
        condition_count = len(re.findall(r'\b(?:where|and|or)\b', query))
        complexity_score += condition_count
        
        # Determine complexity level
        if complexity_score >= 8:
            return QueryComplexity.ADVANCED
        elif complexity_score >= 5:
            return QueryComplexity.COMPLEX
        elif complexity_score >= 2:
            return QueryComplexity.MODERATE
        else:
            return QueryComplexity.SIMPLE
    
    def _extract_entities(self, query: str, schema_context: Optional[Dict] = None) -> List[str]:
        """Extract table/entity names from the query."""
        entities = []
        
        if schema_context and 'tables' in schema_context:
            # Match against known tables
            for table_name in schema_context['tables']:
                if re.search(rf'\b{re.escape(table_name.lower())}\b', query):
                    entities.append(table_name)
                    
        # Common entity patterns
        entity_patterns = [
            r'\b(?:user|customer|client|person|people)s?\b',
            r'\b(?:order|purchase|transaction|sale)s?\b',
            r'\b(?:product|item|good)s?\b',
            r'\b(?:employee|staff|worker)s?\b',
            r'\b(?:company|organization|business)s?\b',
            r'\b(?:invoice|bill|payment)s?\b',
            r'\b(?:category|type|kind)s?\b',
            r'\b(?:address|location|place)s?\b'
        ]
        
        for pattern in entity_patterns:
            matches = re.findall(pattern, query)
            entities.extend([match.strip('s') for match in matches])
        
        return list(set(entities))
    
    def _extract_attributes(self, query: str, schema_context: Optional[Dict] = None) -> List[str]:
        """Extract column/attribute names from the query."""
        attributes = []
        
        if schema_context and 'columns' in schema_context:
            # Match against known columns
            for column_name in schema_context['columns']:
                if re.search(rf'\b{re.escape(column_name.lower())}\b', query):
                    attributes.append(column_name)
        
        # Common attribute patterns
        attribute_patterns = [
            r'\b(?:name|title|label)\b',
            r'\b(?:id|identifier|key)\b',
            r'\b(?:email|address|phone|contact)\b',
            r'\b(?:date|time|timestamp|created|updated)\b',
            r'\b(?:price|cost|amount|value|total)\b',
            r'\b(?:status|state|condition)\b',
            r'\b(?:quantity|count|number|size)\b',
            r'\b(?:description|details|info)\b'
        ]
        
        for pattern in attribute_patterns:
            matches = re.findall(pattern, query)
            attributes.extend(matches)
        
        return list(set(attributes))
    
    def _extract_conditions(self, query: str) -> List[str]:
        """Extract conditions and filters from the query."""
        conditions = []
        
        # Pattern for conditions
        condition_patterns = [
            r'(?:where|with|having)\s+(.+?)(?:\s+(?:and|or|group|order|limit)|$)',
            r'(?:equals?|is|are|=)\s+(.+?)(?:\s|$)',
            r'(?:greater|more|higher|above)\s+than\s+(.+?)(?:\s|$)',
            r'(?:less|lower|below|fewer)\s+than\s+(.+?)(?:\s|$)',
            r'(?:between)\s+(.+?)\s+and\s+(.+?)(?:\s|$)',
            r'(?:in|within)\s+(.+?)(?:\s|$)',
            r'(?:like|contains|includes)\s+(.+?)(?:\s|$)'
        ]
        
        for pattern in condition_patterns:
            matches = re.findall(pattern, query, re.IGNORECASE)
            for match in matches:
                if isinstance(match, tuple):
                    conditions.extend([m.strip() for m in match if m.strip()])
                else:
                    conditions.append(match.strip())
        
        return conditions
    
    def _extract_aggregations(self, query: str) -> List[str]:
        """Extract aggregation functions from the query."""
        aggregations = []
        
        agg_patterns = [
            r'\b(count|sum|avg|average|max|min|total)\b',
            r'\b(group by|grouped by)\b'
        ]
        
        for pattern in agg_patterns:
            matches = re.findall(pattern, query, re.IGNORECASE)
            aggregations.extend(matches)
        
        return list(set([agg.lower() for agg in aggregations]))
    
    def _extract_joins(self, query: str) -> List[str]:
        """Extract join information from the query."""
        joins = []
        
        join_patterns = [
            r'\b(?:join|with|combined with|together with)\s+(.+?)(?:\s+on|\s+where|\s|$)',
            r'\b(?:from|between)\s+(.+?)\s+(?:and|with)\s+(.+?)(?:\s|$)',
            r'(.+?)\s+(?:and|with)\s+(.+?)\s+(?:data|information|records)'
        ]
        
        for pattern in join_patterns:
            matches = re.findall(pattern, query, re.IGNORECASE)
            for match in matches:
                if isinstance(match, tuple):
                    joins.extend([m.strip() for m in match if m.strip()])
                else:
                    joins.append(match.strip())
        
        return joins
    
    def _extract_time_references(self, query: str) -> List[str]:
        """Extract time-related references from the query."""
        time_refs = []
        
        for pattern in self.TIME_PATTERNS:
            matches = re.findall(pattern, query, re.IGNORECASE)
            time_refs.extend(matches)
        
        return list(set(time_refs))
    
    def _extract_numeric_references(self, query: str) -> List[str]:
        """Extract numeric references from the query."""
        numeric_refs = []
        
        for pattern in self.NUMERIC_PATTERNS:
            matches = re.findall(pattern, query, re.IGNORECASE)
            numeric_refs.extend(matches)
        
        return list(set(numeric_refs))
    
    def _calculate_confidence(self, query_type: QueryType, intent: QueryIntent, 
                            entities: List[str], attributes: List[str]) -> float:
        """Calculate confidence in the analysis."""
        confidence = 0.5  # Base confidence
        
        # Boost confidence based on successful classifications
        if query_type != QueryType.UNKNOWN:
            confidence += 0.2
        if intent != QueryIntent.UNKNOWN:
            confidence += 0.2
        if entities:
            confidence += 0.1
        if attributes:
            confidence += 0.1
            
        return min(confidence, 1.0)