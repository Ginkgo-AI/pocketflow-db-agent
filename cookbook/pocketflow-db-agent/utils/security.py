"""Security utilities and query validation."""
import re
import logging
from typing import List, Dict, Any, Optional, Set
from dataclasses import dataclass
from config import SecurityConfig

logger = logging.getLogger(__name__)

# Import from validator for backward compatibility
from core.validator import (
    QueryValidator,
    ValidationResult, 
    ValidationSeverity,
    QuerySanitizer,
    SECURITY_PRESETS,
    get_security_preset
)

__all__ = [
    'QueryValidator',
    'ValidationResult', 
    'ValidationSeverity',
    'QuerySanitizer',
    'SECURITY_PRESETS',
    'get_security_preset',
    'SecurityConfig'
]