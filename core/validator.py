"""Query validation and security checks."""
import re
import logging
from typing import List, Dict, Any, Set, Optional
from dataclasses import dataclass
from enum import Enum

from .query_analyzer import QueryType
from config import SecurityConfig

logger = logging.getLogger(__name__)

class ValidationSeverity(Enum):
    """Severity levels for validation issues."""
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"

@dataclass
class ValidationResult:
    """Result of query validation."""
    is_valid: bool
    errors: List[str]
    warnings: List[str]
    info: List[str]
    blocked_patterns: List[str]
    security_score: float  # 0.0 (dangerous) to 1.0 (safe)

class QueryValidator:
    """Validates SQL queries for security and correctness."""
    
    # SQL injection patterns
    INJECTION_PATTERNS = [
        r";\s*(DROP|DELETE|INSERT|UPDATE|ALTER|CREATE)\s+",
        r"UNION\s+SELECT",
        r"--\s*[^\r\n]*",
        r"/\*.*?\*/",
        r"'\s*OR\s*'",
        r"'\s*AND\s*'",
        r"1\s*=\s*1",
        r"1\s*OR\s*1",
        r"'\s*;\s*--",
        r"xp_cmdshell",
        r"sp_executesql",
        r"EXEC\s*\(",
        r"EXECUTE\s*\(",
    ]
    
    # Dangerous functions and keywords
    DANGEROUS_FUNCTIONS = [
        "xp_cmdshell", "sp_executesql", "openrowset", "opendatasource",
        "sp_oacreate", "sp_oamethod", "sp_oageterrorinfo", "sp_oastop",
        "system", "shell", "cmd", "exec", "eval", "load_file", "into outfile"
    ]
    
    # Administrative operations
    ADMIN_OPERATIONS = [
        "DROP", "CREATE", "ALTER", "TRUNCATE", "GRANT", "REVOKE",
        "BACKUP", "RESTORE", "SHUTDOWN", "KILL"
    ]
    
    # Data modification operations
    MODIFICATION_OPERATIONS = [
        "INSERT", "UPDATE", "DELETE", "REPLACE", "MERGE"
    ]
    
    def __init__(self, security_config: Optional[SecurityConfig] = None):
        """Initialize the query validator."""
        self.security_config = security_config or SecurityConfig()
        self.blocked_patterns = self._compile_patterns()
        
    def validate(self, 
                sql: str, 
                query_type: QueryType = QueryType.UNKNOWN) -> ValidationResult:
        """Validate a SQL query comprehensively.
        
        Args:
            sql: SQL query to validate
            query_type: Expected query type
            
        Returns:
            ValidationResult with validation details
        """
        sql_clean = sql.strip()
        errors = []
        warnings = []
        info = []
        blocked_patterns = []
        
        # Basic validation
        if not sql_clean:
            errors.append("Query cannot be empty")
            return ValidationResult(
                is_valid=False,
                errors=errors,
                warnings=warnings,
                info=info,
                blocked_patterns=blocked_patterns,
                security_score=0.0
            )
        
        # Security validation
        security_issues = self._validate_security(sql_clean)
        errors.extend(security_issues.get('errors', []))
        warnings.extend(security_issues.get('warnings', []))
        blocked_patterns.extend(security_issues.get('blocked_patterns', []))
        
        # Operation validation
        operation_issues = self._validate_operations(sql_clean, query_type)
        errors.extend(operation_issues.get('errors', []))
        warnings.extend(operation_issues.get('warnings', []))
        
        # Syntax validation
        syntax_issues = self._validate_syntax(sql_clean)
        warnings.extend(syntax_issues.get('warnings', []))
        
        # Performance validation
        performance_issues = self._validate_performance(sql_clean)
        warnings.extend(performance_issues.get('warnings', []))
        info.extend(performance_issues.get('info', []))
        
        # Calculate security score
        security_score = self._calculate_security_score(sql_clean, errors, warnings)
        
        is_valid = len(errors) == 0 and security_score >= 0.5
        
        return ValidationResult(
            is_valid=is_valid,
            errors=errors,
            warnings=warnings,
            info=info,
            blocked_patterns=blocked_patterns,
            security_score=security_score
        )
    
    def validate_raw_sql(self, sql: str) -> ValidationResult:
        """Validate raw SQL without type checking."""
        return self.validate(sql, QueryType.UNKNOWN)
    
    def _validate_security(self, sql: str) -> Dict[str, List[str]]:
        """Validate query for security issues."""
        errors = []
        warnings = []
        blocked_patterns = []
        
        sql_upper = sql.upper()
        
        # Check for SQL injection patterns
        for pattern in self.INJECTION_PATTERNS:
            if re.search(pattern, sql, re.IGNORECASE):
                errors.append(f"Potential SQL injection detected: {pattern}")
                blocked_patterns.append(pattern)
        
        # Check for dangerous functions
        for func in self.DANGEROUS_FUNCTIONS:
            if func.upper() in sql_upper:
                errors.append(f"Dangerous function not allowed: {func}")
                blocked_patterns.append(func)
        
        # Check for multiple statements (unless explicitly allowed)
        if not self.security_config.allow_multiple_statements:
            if sql.count(';') > 1 or (sql.count(';') == 1 and not sql.rstrip().endswith(';')):
                errors.append("Multiple statements not allowed")
        
        # Check for comments (potential for hiding malicious code)
        if re.search(r'--', sql) or re.search(r'/\*.*?\*/', sql, re.DOTALL):
            warnings.append("Comments detected in query")
        
        return {
            'errors': errors,
            'warnings': warnings,
            'blocked_patterns': blocked_patterns
        }
    
    def _validate_operations(self, sql: str, query_type: QueryType) -> Dict[str, List[str]]:
        """Validate allowed operations."""
        errors = []
        warnings = []
        
        sql_upper = sql.upper()
        allowed_ops = [op.upper() for op in self.security_config.allowed_operations]
        
        # Check administrative operations
        for op in self.ADMIN_OPERATIONS:
            if op in sql_upper and op not in allowed_ops:
                errors.append(f"Administrative operation not allowed: {op}")
        
        # Check data modification operations
        if self.security_config.prevent_data_modification:
            for op in self.MODIFICATION_OPERATIONS:
                if op in sql_upper:
                    errors.append(f"Data modification not allowed: {op}")
        
        # Validate against allowed operations
        detected_ops = []
        for op in self.ADMIN_OPERATIONS + self.MODIFICATION_OPERATIONS + ['SELECT']:
            if re.search(rf'\b{op}\b', sql_upper):
                detected_ops.append(op)
        
        for op in detected_ops:
            if op not in allowed_ops:
                errors.append(f"Operation not in allowed list: {op}")
        
        # Query type consistency check
        if query_type != QueryType.UNKNOWN:
            expected_keywords = self._get_expected_keywords(query_type)
            if not any(keyword in sql_upper for keyword in expected_keywords):
                warnings.append(f"Query doesn't match expected type: {query_type.value}")
        
        return {'errors': errors, 'warnings': warnings}
    
    def _validate_syntax(self, sql: str) -> Dict[str, List[str]]:
        """Basic syntax validation."""
        warnings = []
        
        # Check for basic syntax issues
        if sql.count('(') != sql.count(')'):
            warnings.append("Mismatched parentheses")
        
        if sql.count("'") % 2 != 0:
            warnings.append("Mismatched quotes")
        
        # Check for common typos
        sql_upper = sql.upper()
        if 'SELCT' in sql_upper:
            warnings.append("Possible typo: SELCT instead of SELECT")
        if 'FORM' in sql_upper and 'FROM' not in sql_upper:
            warnings.append("Possible typo: FORM instead of FROM")
        
        return {'warnings': warnings}
    
    def _validate_performance(self, sql: str) -> Dict[str, List[str]]:
        """Validate for performance issues."""
        warnings = []
        info = []
        
        sql_upper = sql.upper()
        
        # Check for SELECT * in production
        if 'SELECT *' in sql_upper:
            warnings.append("SELECT * can impact performance, consider specifying columns")
        
        # Check for missing LIMIT
        if 'SELECT' in sql_upper and 'LIMIT' not in sql_upper and 'TOP' not in sql_upper:
            info.append("Consider adding LIMIT clause for large result sets")
        
        # Check for potentially expensive operations
        if 'ORDER BY' in sql_upper and 'LIMIT' not in sql_upper:
            warnings.append("ORDER BY without LIMIT can be expensive on large datasets")
        
        if re.search(r'LIKE\s+[\'"]%.*%[\'"]', sql, re.IGNORECASE):
            warnings.append("Leading wildcard in LIKE can prevent index usage")
        
        # Check for Cartesian products
        if 'JOIN' not in sql_upper and sql_upper.count('FROM') == 1:
            comma_count = sql.count(',')
            if comma_count > 0:
                warnings.append("Multiple tables without explicit JOIN may create Cartesian product")
        
        return {'warnings': warnings, 'info': info}
    
    def _calculate_security_score(self, 
                                 sql: str, 
                                 errors: List[str], 
                                 warnings: List[str]) -> float:
        """Calculate security score from 0.0 to 1.0."""
        score = 1.0
        
        # Deduct for errors (major security issues)
        score -= len(errors) * 0.3
        
        # Deduct for warnings (minor issues)
        score -= len(warnings) * 0.1
        
        # Bonus for read-only queries
        sql_upper = sql.upper()
        if sql_upper.strip().startswith('SELECT') and 'INSERT' not in sql_upper and 'UPDATE' not in sql_upper and 'DELETE' not in sql_upper:
            score += 0.2
        
        # Bonus for parameterized queries (if we can detect them)
        if ':' in sql or '?' in sql or '$' in sql:
            score += 0.1
        
        return max(0.0, min(1.0, score))
    
    def _get_expected_keywords(self, query_type: QueryType) -> List[str]:
        """Get expected keywords for query type."""
        keyword_map = {
            QueryType.SELECT: ['SELECT'],
            QueryType.INSERT: ['INSERT'],
            QueryType.UPDATE: ['UPDATE'],
            QueryType.DELETE: ['DELETE'],
            QueryType.CREATE: ['CREATE'],
            QueryType.DROP: ['DROP'],
            QueryType.ALTER: ['ALTER'],
            QueryType.AGGREGATION: ['SELECT', 'COUNT', 'SUM', 'AVG', 'MAX', 'MIN', 'GROUP BY'],
            QueryType.ANALYTICS: ['SELECT', 'WITH', 'WINDOW', 'OVER']
        }
        return keyword_map.get(query_type, [])
    
    def _compile_patterns(self) -> List[re.Pattern]:
        """Compile regex patterns for efficiency."""
        patterns = []
        for pattern_str in self.INJECTION_PATTERNS:
            try:
                patterns.append(re.compile(pattern_str, re.IGNORECASE))
            except re.error as e:
                logger.warning(f"Invalid regex pattern {pattern_str}: {e}")
        return patterns

class QuerySanitizer:
    """Sanitizes queries to remove or escape dangerous content."""
    
    def __init__(self):
        """Initialize the sanitizer."""
        self.validator = QueryValidator()
    
    def sanitize(self, sql: str) -> str:
        """Sanitize a SQL query."""
        # Remove comments
        sql = re.sub(r'--[^\r\n]*', '', sql)
        sql = re.sub(r'/\*.*?\*/', '', sql, flags=re.DOTALL)
        
        # Normalize whitespace
        sql = ' '.join(sql.split())
        
        # Add semicolon if missing
        if not sql.rstrip().endswith(';'):
            sql += ';'
        
        return sql
    
    def escape_identifier(self, identifier: str) -> str:
        """Escape a SQL identifier (table/column name)."""
        # Remove any existing quotes and escape
        clean_identifier = identifier.replace('"', '').replace("'", "").replace("`", "")
        
        # Use appropriate quoting for the database type
        return f'"{clean_identifier}"'  # ANSI SQL standard
    
    def escape_string_literal(self, value: str) -> str:
        """Escape a string literal."""
        # Escape single quotes by doubling them
        escaped = value.replace("'", "''")
        return f"'{escaped}'"

# Security configuration presets
SECURITY_PRESETS = {
    'strict': SecurityConfig(
        enable_query_validation=True,
        allowed_operations=['SELECT'],
        max_result_rows=1000,
        prevent_data_modification=True,
        allow_multiple_statements=False
    ),
    
    'moderate': SecurityConfig(
        enable_query_validation=True,
        allowed_operations=['SELECT', 'INSERT', 'UPDATE'],
        max_result_rows=10000,
        prevent_data_modification=False,
        allow_multiple_statements=False
    ),
    
    'permissive': SecurityConfig(
        enable_query_validation=True,
        allowed_operations=['SELECT', 'INSERT', 'UPDATE', 'DELETE'],
        max_result_rows=50000,
        prevent_data_modification=False,
        allow_multiple_statements=True
    )
}

def get_security_preset(preset_name: str) -> SecurityConfig:
    """Get a predefined security configuration."""
    if preset_name not in SECURITY_PRESETS:
        raise ValueError(f"Unknown security preset: {preset_name}")
    return SECURITY_PRESETS[preset_name]