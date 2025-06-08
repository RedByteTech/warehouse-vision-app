"""
Logging configuration for RedByteAi.

This module configures Python's standard logging module for the entire RedByteAi application,
providing comprehensive logging capabilities with configurable levels, formats, and outputs.
"""

import logging
import logging.handlers
import os
import sys
from typing import Optional
from pathlib import Path

# Default log format
DEFAULT_LOG_FORMAT = "%(asctime)s - %(levelname)s - [%(name)s:%(funcName)s:%(lineno)d] - %(message)s"
SIMPLE_LOG_FORMAT = "%(asctime)s - %(levelname)s - %(message)s"

# Color codes for console output
class LogColors:
    """ANSI color codes for colorized console logging."""
    DEBUG = '\033[36m'      # Cyan
    INFO = '\033[32m'       # Green
    WARNING = '\033[33m'    # Yellow
    ERROR = '\033[31m'      # Red
    CRITICAL = '\033[35m'   # Magenta
    RESET = '\033[0m'       # Reset

class ColoredFormatter(logging.Formatter):
    """Custom formatter that adds colors to console log output."""
    
    def __init__(self, fmt: Optional[str] = None):
        super().__init__()
        self.fmt = fmt or DEFAULT_LOG_FORMAT
        
        # Define format strings with colors for each level
        self.formats = {
            logging.DEBUG: LogColors.DEBUG + self.fmt + LogColors.RESET,
            logging.INFO: LogColors.INFO + self.fmt + LogColors.RESET,
            logging.WARNING: LogColors.WARNING + self.fmt + LogColors.RESET,
            logging.ERROR: LogColors.ERROR + self.fmt + LogColors.RESET,
            logging.CRITICAL: LogColors.CRITICAL + self.fmt + LogColors.RESET,
        }
    
    def format(self, record):
        # Get the format string for this log level
        log_fmt = self.formats.get(record.levelno, self.fmt)
        formatter = logging.Formatter(log_fmt)
        return formatter.format(record)

def setup_logging(
    log_level_str: str = 'INFO',
    log_file_path: Optional[str] = None,
    console_output: bool = True,
    colored_console: bool = True,
    max_log_file_size: int = 10 * 1024 * 1024,  # 10MB
    backup_count: int = 5,
    logger_name: Optional[str] = None
) -> logging.Logger:
    """
    Configure logging for the RedByteAi application.
    
    Args:
        log_level_str: Log level as string ('DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL')
        log_file_path: Path to log file. If None, no file logging is configured.
        console_output: Whether to output logs to console
        colored_console: Whether to use colored output for console logging
        max_log_file_size: Maximum size of log file before rotation (bytes)
        backup_count: Number of backup log files to keep
        logger_name: Name of the logger to configure. If None, configures root logger.
        
    Returns:
        Configured logger instance
    """
    
    # Convert log level string to logging constant
    log_level = getattr(logging, log_level_str.upper(), logging.INFO)
    
    # Get or create logger
    if logger_name:
        logger = logging.getLogger(logger_name)
    else:
        logger = logging.getLogger()
    
    # Clear any existing handlers to avoid duplicates
    logger.handlers.clear()
    
    # Set overall log level
    logger.setLevel(log_level)
    
    # Configure console handler
    if console_output:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(log_level)
        
        if colored_console and hasattr(sys.stdout, 'isatty') and sys.stdout.isatty():
            # Use colored formatter for interactive terminals
            console_formatter = ColoredFormatter(DEFAULT_LOG_FORMAT)
        else:
            # Use simple formatter for non-interactive or redirected output
            console_formatter = logging.Formatter(DEFAULT_LOG_FORMAT)
        
        console_handler.setFormatter(console_formatter)
        logger.addHandler(console_handler)
    
    # Configure file handler with rotation
    if log_file_path:
        # Ensure log directory exists
        log_path = Path(log_file_path)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Create rotating file handler
        file_handler = logging.handlers.RotatingFileHandler(
            log_file_path,
            maxBytes=max_log_file_size,
            backupCount=backup_count,
            encoding='utf-8'
        )
        file_handler.setLevel(log_level)
        
        # Use detailed format for file logging (no colors)
        file_formatter = logging.Formatter(DEFAULT_LOG_FORMAT)
        file_handler.setFormatter(file_formatter)
        
        logger.addHandler(file_handler)
    
    # Log the logging configuration
    logger.info(f"Logging configured - Level: {log_level_str}, Console: {console_output}, File: {log_file_path}")
    
    return logger

def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance for a specific module.
    
    Args:
        name: Name of the logger (typically __name__)
        
    Returns:
        Logger instance
    """
    return logging.getLogger(name)

def setup_redbyteai_logging(config_loader=None) -> logging.Logger:
    """
    Set up logging for RedByteAi using configuration from config_loader.

    Args:
        config_loader: Configuration loader instance. If None, uses default settings.

    Returns:
        Configured root logger
    """
    if config_loader:
        # Get settings from configuration
        logging_config = config_loader.get_logging_config()
        log_level = logging_config.get('level', 'INFO')
        log_file_path = None
        if logging_config.get('file_output', True):
            log_dir = logging_config.get('log_directory', 'logs')
            log_file_path = os.path.join(log_dir, "redbyte_ai.log")

        # Allow overriding path for testing
        if 'log_file' in logging_config:
            log_file_path = logging_config['log_file']

    else:
        # Use default settings
        log_level = 'INFO'
        log_file_path = 'logs/redbyte_ai.log'

    # Configure logging
    logger = setup_logging(
        log_level_str=log_level,
        log_file_path=log_file_path,
        console_output=True,
        colored_console=True
    )
    
    # Set specific log levels for noisy third-party libraries
    logging.getLogger('urllib3').setLevel(logging.WARNING)
    logging.getLogger('requests').setLevel(logging.WARNING)
    logging.getLogger('aiohttp').setLevel(logging.WARNING)
    
    return logger

def log_system_info(logger: logging.Logger):
    """
    Log system information at startup.
    
    Args:
        logger: Logger instance to use
    """
    import platform
    import sys
    
    logger.info("=" * 60)
    logger.info("RedByteAi System Starting")
    logger.info("=" * 60)
    logger.info(f"Python version: {sys.version}")
    logger.info(f"Platform: {platform.platform()}")
    logger.info(f"Architecture: {platform.architecture()}")
    logger.info(f"Processor: {platform.processor()}")
    logger.info(f"Working directory: {os.getcwd()}")
    logger.info("=" * 60)

def log_shutdown(logger: logging.Logger):
    """
    Log shutdown message.
    
    Args:
        logger: Logger instance to use
    """
    logger.info("=" * 60)
    logger.info("RedByteAi System Shutting Down")
    logger.info("=" * 60)

# Convenience function for module-level logging setup
def init_module_logger(module_name: str) -> logging.Logger:
    """
    Initialize a logger for a specific module.
    
    Args:
        module_name: Name of the module (typically __name__)
        
    Returns:
        Logger instance configured for the module
    """
    logger = logging.getLogger(module_name)
    
    # If no handlers are configured yet, set up basic logging
    if not logging.getLogger().handlers:
        setup_logging()
    
    return logger

# Context manager for temporary log level changes
class TemporaryLogLevel:
    """Context manager to temporarily change log level."""
    
    def __init__(self, logger: logging.Logger, level: str):
        self.logger = logger
        self.new_level = getattr(logging, level.upper())
        self.original_level = logger.level
    
    def __enter__(self):
        self.logger.setLevel(self.new_level)
        return self.logger
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.logger.setLevel(self.original_level) 