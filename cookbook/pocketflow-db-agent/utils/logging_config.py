"""Logging configuration for the Database Query Agent."""
import logging
import sys
from typing import Optional

def setup_logging(level: str = "INFO", 
                 log_file: Optional[str] = None,
                 format_string: Optional[str] = None) -> None:
    """Set up logging configuration for the agent.
    
    Args:
        level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Optional log file path
        format_string: Optional custom format string
    """
    
    # Default format
    if format_string is None:
        format_string = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    
    # Configure logging
    logging_config = {
        'level': getattr(logging, level.upper()),
        'format': format_string,
        'datefmt': '%Y-%m-%d %H:%M:%S',
    }
    
    # Add handlers
    handlers = [logging.StreamHandler(sys.stdout)]
    
    if log_file:
        handlers.append(logging.FileHandler(log_file))
    
    logging_config['handlers'] = handlers
    
    # Apply configuration
    logging.basicConfig(**logging_config)
    
    # Set specific logger levels
    logging.getLogger('sqlalchemy.engine').setLevel(logging.WARNING)
    logging.getLogger('urllib3').setLevel(logging.WARNING)
    logging.getLogger('requests').setLevel(logging.WARNING)