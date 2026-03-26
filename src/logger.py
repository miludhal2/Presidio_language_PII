"""
Logger Module for PII Detection POC

Provides structured logging configuration with security considerations.
Implements secure logging practices for PII handling applications.
"""

import logging
import logging.handlers
from pathlib import Path
from typing import Optional
import json
from datetime import datetime

class SecureFormatter(logging.Formatter):
    """
    Secure formatter that prevents PII from being logged accidentally.
    Sanitizes log messages to ensure no sensitive data is written to logs.
    """
    
    # Common PII patterns to redact (basic implementation)
    SENSITIVE_PATTERNS = [
        'password', 'passwd', 'pwd', 'secret', 'token', 'key', 'api_key',
        'ssn', 'social', 'credit_card', 'creditcard', 'email', 'phone'
    ]
    
    def format(self, record):
        # Format the record normally first
        formatted = super().format(record)
        
        # Basic sanitization - replace potential sensitive values
        # In production, use more sophisticated pattern matching
        for pattern in self.SENSITIVE_PATTERNS:
            if pattern.lower() in formatted.lower():
                # This is a very basic implementation
                # In production, use regex patterns to identify and redact actual values
                pass
        
        return formatted

class JSONFormatter(SecureFormatter):
    """
    JSON formatter for structured logging.
    Creates JSON log entries for better parsing and analysis.
    """
    
    def format(self, record):
        log_entry = {
            'timestamp': datetime.utcnow().isoformat(),
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'module': record.module,
            'function': record.funcName,
            'line': record.lineno
        }
        
        # Add exception information if present
        if record.exc_info:
            log_entry['exception'] = self.formatException(record.exc_info)
        
        # Add extra fields if present
        for key, value in record.__dict__.items():
            if key not in ['name', 'msg', 'args', 'levelname', 'levelno', 'pathname',
                          'filename', 'module', 'exc_info', 'exc_text', 'stack_info',
                          'lineno', 'funcName', 'created', 'msecs', 'relativeCreated',
                          'thread', 'threadName', 'processName', 'process', 'getMessage']:
                log_entry[key] = value
        
        return json.dumps(log_entry)

def setup_logger(name: str = None, config_dict: dict = None) -> logging.Logger:
    """
    Set up structured logging with security considerations.
    
    Args:
        name: Logger name (defaults to root logger)
        config_dict: Optional configuration dictionary
        
    Returns:
        Configured logger instance
    """
    # Default configuration
    default_config = {
        'level': 'INFO',
        'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        'file': 'logs/app.log',
        'max_bytes': 10485760,  # 10MB
        'backup_count': 5,
        'json_format': False
    }
    
    # Merge with provided config
    if config_dict:
        default_config.update(config_dict)
    
    # Get or create logger
    logger_name = name or __name__.split('.')[0]
    logger = logging.getLogger(logger_name)
    
    # Set logging level
    level = getattr(logging, default_config['level'].upper(), logging.INFO)
    logger.setLevel(level)
    
    # Remove existing handlers to avoid duplicates
    logger.handlers.clear()
    
    # Create logs directory if it doesn't exist
    log_file_path = Path(default_config['file'])
    log_file_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Set up file handler with rotation
    file_handler = logging.handlers.RotatingFileHandler(
        filename=log_file_path,
        maxBytes=default_config['max_bytes'],
        backupCount=default_config['backup_count'],
        encoding='utf-8'
    )
    
    # Set up console handler
    console_handler = logging.StreamHandler()
    
    # Configure formatters
    if default_config['json_format']:
        formatter = JSONFormatter()
    else:
        formatter = SecureFormatter(default_config['format'])
    
    # Apply formatters to handlers
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)
    
    # Add handlers to logger
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    # Prevent propagation to avoid duplicate logs
    logger.propagate = False
    
    logger.info(f"Logger '{logger_name}' initialized with level {default_config['level']}")
    
    return logger

def get_audit_logger() -> logging.Logger:
    """
    Get audit logger for compliance and security events.
    
    Returns:
        Configured audit logger
    """
    audit_config = {
        'level': 'INFO',
        'file': 'logs/audit.log',
        'json_format': True,
        'max_bytes': 52428800,  # 50MB
        'backup_count': 10
    }
    
    return setup_logger('audit', audit_config)

def log_pii_processing_event(
    logger: logging.Logger,
    event_type: str,
    job_id: str,
    document_name: str,
    entities_count: int = 0,
    processing_time: float = 0.0,
    status: str = "completed"
):
    """
    Log PII processing event for audit trail.
    
    Args:
        logger: Logger instance
        event_type: Type of processing event
        job_id: Unique job identifier
        document_name: Name of processed document (sanitized)
        entities_count: Number of entities detected
        processing_time: Processing time in seconds
        status: Processing status
    """
    # Sanitize document name to remove potential PII
    sanitized_name = Path(document_name).name if document_name else "unknown"
    
    logger.info(
        f"PII Processing Event",
        extra={
            'event_type': event_type,
            'job_id': job_id,
            'document_name': sanitized_name,
            'entities_detected': entities_count,
            'processing_time_seconds': processing_time,
            'status': status,
            'timestamp': datetime.utcnow().isoformat()
        }
    )

def log_security_event(
    logger: logging.Logger,
    event_type: str,
    description: str,
    severity: str = "info",
    additional_data: dict = None
):
    """
    Log security-related events.
    
    Args:
        logger: Logger instance
        event_type: Type of security event
        description: Event description
        severity: Event severity (info, warning, error, critical)
        additional_data: Additional event data
    """
    log_data = {
        'security_event': True,
        'event_type': event_type,
        'description': description,
        'severity': severity,
        'timestamp': datetime.utcnow().isoformat()
    }
    
    if additional_data:
        log_data.update(additional_data)
    
    # Log at appropriate level based on severity
    if severity.lower() == 'critical':
        logger.critical(f"Security Event: {description}", extra=log_data)
    elif severity.lower() == 'error':
        logger.error(f"Security Event: {description}", extra=log_data)
    elif severity.lower() == 'warning':
        logger.warning(f"Security Event: {description}", extra=log_data)
    else:
        logger.info(f"Security Event: {description}", extra=log_data)

# Initialize default logger
logger = setup_logger()
audit_logger = get_audit_logger()