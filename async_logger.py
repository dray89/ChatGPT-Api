"""
Generic Async Logger Template
==============================
Professional-grade asynchronous logging system with queue-based architecture.

Features:
- Singleton pattern for centralized logging
- Queue-based async file logging (non-blocking)
- JSON and text formatting options
- Automatic log rotation
- Cross-platform support
- System information tracking
- Customizable event types

Author: Professional Templates
License: MIT
"""

__all__ = [
    'AsyncLogger',
    'SystemManager',
    'JSONFormatter'
]

import logging
import logging.handlers
import sys
import os
import json
import platform
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any, Union
from enum import Enum
import time
import re
import queue
from logging.handlers import QueueHandler, QueueListener
import traceback
import inspect


class SystemManager:
    """Configuration for the generic async logger."""

    def __init__(
        self,
        app_name: str,
        log_directory: Optional[str | bytes | os.PathLike] = None,
        include_system_info: bool = True
    ):
        """
        Initializes the logging configuration.

        Args:
            app_name (str): The name of the application, used in log filenames and messages.
            log_directory (Optional[str | bytes | os.PathLike]): The directory to store log files. Defaults to platform-specific.
            include_system_info (bool): If True, system information is logged on startup.
        """
        self.app_name = app_name
        self.include_system_info = include_system_info
        self.log_directory = log_directory or self.get_default_log_directory()
        self.system_info = self._get_system_info()

        # Ensure log directory exists
        Path(self.log_directory).mkdir(parents=True, exist_ok=True)

    def get_default_log_directory(self) -> str:
        """
        Determines the default cross-platform directory for logs.

        Returns:
            str: The path to the default log directory.
        """
        system = platform.system()

        if system == "Windows":
            base_dir = os.environ.get("LOCALAPPDATA", str(Path.home()))
            return str(Path(base_dir) / self.app_name / "logs")
        elif system == "Darwin":  # macOS
            return str(Path.home() / "Library" / "Logs" / self.app_name)
        else:  # Linux and others
            return str(Path.home() / ".local" / "share" / self.app_name / "logs")

    def _get_system_info(self) -> Optional[Dict[str, Any]]:
        """
        Collects system information for debugging.

        Returns:
            Optional[Dict[str, Any]]: A dictionary of system properties, or None if disabled.
        """
        if self.include_system_info:
            return {
                "platform": platform.system(),
                "platform_version": platform.version(),
                "python_version": platform.python_version(),
                "architecture": platform.machine(),
                "processor": platform.processor(),
                "log_directory": self.log_directory
            }
        return None


class JSONFormatter(logging.Formatter):
    """JSON formatter for structured logging."""

    def format(self, record: logging.LogRecord) -> str:
        """
        Formats a log record into a JSON string.

        Args:
            record (logging.LogRecord): The log record to format.

        Returns:
            str: The JSON-formatted log entry.
        """
        log_entry = {
            "timestamp": datetime.fromtimestamp(record.created).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno
        }

        # Add exception info if present
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)

        # Add extra fields if present
        for key, value in record.__dict__.items():
            if key not in ['name', 'msg', 'args', 'created', 'filename', 'funcName',
                          'levelname', 'levelno', 'lineno', 'module', 'msecs',
                          'message', 'pathname', 'process', 'processName',
                          'relativeCreated', 'thread', 'threadName', 'exc_info',
                          'exc_text', 'stack_info'] and not key.startswith('_'):
                log_entry[key] = value

        return json.dumps(log_entry, default=str)


class AsyncLogger:
    """
    A singleton that provides a centralized, asynchronous logging service.

    This class configures the Python logger for the entire application,
    ensuring that all log messages are handled consistently. It uses a
    queue-based approach to prevent logging from blocking the main thread.

    Thread Safety:
        This logger is fully thread-safe. File logging uses a queue-based
        architecture with a dedicated background thread via QueueListener.
        Multiple threads can safely call logging methods concurrently.
        Console logging is synchronous but thread-safe via Python's GIL.
    """
    _instance = None
    _configured = False

    def __new__(cls, app_name: str, 
                     enable_console: bool = False, 
                     enable_file: bool = True, 
                     log_level: int = logging.INFO, 
                     log_directory: Optional[Union[str, bytes, os.PathLike]] = None, 
                     max_file_size_mb: int = 5, 
                     backup_count: int = 5, 
                     enable_json_format: bool = False, 
                     include_system_info: bool = True):
        """
        Ensures that only one instance of the logger is created.

        Args:
            app_name (str): The name of the application for logging.
            **kwargs: Additional configuration parameters.

        Returns:
            AsyncLogger: The singleton instance of the logger.
        """
        if cls._instance is None:
            cls._instance = super(AsyncLogger, cls).__new__(cls)
        return cls._instance

    def __init__(self, app_name: str,
                     enable_console: bool = True,
                     enable_file: bool = True,
                     log_level: int = logging.INFO,
                     log_directory: Optional[Union[str, bytes, os.PathLike]] = None,
                     max_file_size_mb: int = 5,
                     backup_count: int = 5,
                     enable_json_format: bool = False,
                     include_system_info: bool = True):
        """Initializes the singleton logger instance, running only once."""
        if not self._configured:
            self.app_name = app_name
            self.enable_console = enable_console
            self.enable_file = enable_file
            self.log_level = log_level
            self.enable_json_format = enable_json_format
            self.max_file_size_mb = max_file_size_mb
            self.backup_count = backup_count
            self.system_manager = SystemManager(app_name=app_name, log_directory=log_directory, include_system_info=include_system_info)
            self.logger = self._setup_logger()
            self._log_system_info()
            self._configured = True
            self.formatter = JSONFormatter()

    def _setup_logger(self) -> logging.Logger:
        """
        Sets up the logger with console and file handlers.

        Returns:
            logging.Logger: The configured logger instance.
        """
        logger = logging.getLogger(self.app_name)
        if logger.hasHandlers():
            logger.handlers.clear()

        try:
            # Console: Direct to main thread (synchronous)
            if self.enable_console:
                console_handler = self._get_console_handler()
                logger.addHandler(console_handler)

            # File: Through queue/background thread (asynchronous)
            if self.enable_file:
                self.log_queue = queue.Queue()
                queue_handler = QueueHandler(self.log_queue)
                logger.addHandler(queue_handler)

                file_handler = self._get_file_handler()
                self.queue_listener = QueueListener(
                    self.log_queue,
                    file_handler,
                    respect_handler_level=True
                )
                
                self.queue_listener.start()

        except Exception as e:
            # Fallback to basic console logging
            fallback_handler = logging.StreamHandler()
            logger.addHandler(fallback_handler)
            logger.error(
                f"Logger setup failed, using fallback console logging. "
                f"Check log directory permissions: {self.system_manager.log_directory}. "
                f"Error: {e}"
            )

        logger.setLevel(self.log_level)
        return logger

    def _get_console_handler(self) -> logging.StreamHandler:
        """
        Creates a console handler with the appropriate formatter.

        Returns:
            logging.StreamHandler: The configured console log handler.
        """
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(self.log_level)

        formatter = self._get_formatter()
        console_handler.setFormatter(formatter)
        return console_handler

    def _get_formatter(self) -> logging.Formatter:
        """
        Gets the appropriate formatter based on configuration.

        Returns:
            logging.Formatter: The formatter instance.
        """
        if self.enable_json_format:
            return self.formatter
        else:
            return logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )

    def _get_file_handler(self) -> logging.handlers.RotatingFileHandler:
        """
        Creates a rotating file handler with the appropriate formatter.

        Returns:
            logging.handlers.RotatingFileHandler: The configured file log handler.
        """
        log_filename = f"{self.app_name}.log"
        log_filepath = str(Path(self.system_manager.log_directory) / log_filename)

        file_handler = logging.handlers.RotatingFileHandler(
            log_filepath,
            maxBytes=self.max_file_size_mb * 1024 * 1024,
            backupCount=self.backup_count,
            encoding='utf-8'
        )
        file_handler.setLevel(self.log_level)

        formatter = self._get_formatter()
        file_handler.setFormatter(formatter)
        return file_handler

    def _log_system_info(self) -> None:
        """Logs system information if enabled in the configuration."""
        if self.system_manager.include_system_info:
            self.logger.info(
                f"System Information: {json.dumps(self.system_manager.system_info, indent=2)}"
            )

    # Core logging methods
    def debug(self, message: str, **kwargs) -> None:
        """
        Logs a debug message with context.

        Args:
            message (str): The message to log.
            **kwargs: Additional context to include with the log record.
        """
        self._log_with_context(logging.DEBUG, message, **kwargs)

    def info(self, message: str, **kwargs) -> None:
        """
        Logs an info message with context.

        Args:
            message (str): The message to log.
            **kwargs: Additional context to include with the log record.
        """
        self._log_with_context(logging.INFO, message, **kwargs)

    def warning(self, message: str, **kwargs) -> None:
        """
        Logs a warning message with context.

        Args:
            message (str): The message to log.
            **kwargs: Additional context to include with the log record.
        """
        self._log_with_context(logging.WARNING, message, **kwargs)

    def error(self, message: str, exception: Optional[Exception] = None, **kwargs) -> None:
        """
        Logs an error message with an optional exception.

        Args:
            message (str): The message to log.
            exception (Optional[Exception]): The exception to include in the log.
            **kwargs: Additional context to include with the log record.
        """
        if exception:
            self._log_with_context(
                logging.ERROR,
                f"{message}: {str(exception)}",
                exc_info=exception,
                **kwargs
            )
        else:
            self._log_with_context(logging.ERROR, message, **kwargs)

    def critical(self, message: str, exception: Optional[Exception] = None, **kwargs) -> None:
        """
        Logs a critical message with an optional exception.

        Args:
            message (str): The message to log.
            exception (Optional[Exception]): The exception to log.
            **kwargs: Additional context to include with the log record.
        """
        if exception:
            context = self._capture_exception_context()
            self._log_with_context(
                logging.CRITICAL,
                f"CRITICAL: {message} | {context['details']}",
                exc_info=exception,
                **kwargs
            )
        else:
            self._log_with_context(logging.CRITICAL, f"CRITICAL: {message}", **kwargs)

    def _log_with_context(self, level: int, message: str, **kwargs) -> None:
        """
        Internal method to log with additional context from the call stack.

        Args:
            level (int): The logging level for the message.
            message (str): The log message.
            **kwargs: Additional data to pass as 'extra' to the logger.
        """
        extra_fields = {k: v for k, v in kwargs.items() if k != 'exc_info'}

        # Get the calling frame for better context
        frame = sys._getframe(2)
        line_no = frame.f_lineno
        method_name = frame.f_code.co_name
        caller_class = None

        if 'self' in frame.f_locals:
            caller_obj = frame.f_locals['self']
            caller_class = caller_obj.__class__.__name__
            module_name = (
                caller_obj.__class__.__module__ + '.py'
                if caller_obj.__class__.__module__ else None
            )
            caller_info = f"{module_name} | {caller_class}"
        else:
            caller_info = frame.f_globals.get('__name__', 'Unknown')

        message = f"{caller_info} | {method_name} | Line: {line_no} | {message}"

        self.logger.log(
            level,
            message,
            extra=extra_fields,
            exc_info=kwargs.get('exc_info')
        )

    def _capture_exception_context(self) -> Dict[str, Any]:
        """
        Capture comprehensive exception context for logging and debugging.

        Returns:
            Dict[str, Any]: A dictionary containing exception details.
        """
        exc_type, exc_value, exc_traceback = sys.exc_info()
        frame = inspect.currentframe().f_back

        return {
            'exception_type': exc_type.__name__ if exc_type else 'Unknown',
            'exception_message': str(exc_value) if exc_value else '',
            'function_name': frame.f_code.co_name if frame else 'Unknown',
            'filename': frame.f_code.co_filename if frame else 'Unknown',
            'line_number': frame.f_lineno if frame else 0,
            'details': (
                f"Type: {exc_type.__name__ if exc_type else 'Unknown'} | "
                f"Function: {frame.f_code.co_name if frame else 'Unknown'} | "
                f"Line: {frame.f_lineno if frame else 0}"
            ),
            'traceback_lines': traceback.format_tb(exc_traceback) if exc_traceback else [],
            'full_traceback': ''.join(traceback.format_tb(exc_traceback)) if exc_traceback else ''
        }

    def __enter__(self) -> 'AsyncLogger':
        """
        Context manager entry.

        Returns:
            AsyncLogger: The logger instance.
        """
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """
        Context manager exit with cleanup.

        Safely closes all handlers and stops the queue listener, ensuring
        no file handles are leaked. Errors are logged to stderr as fallback
        since the logger itself may be unusable during cleanup.

        Args:
            exc_type: Exception type if an exception occurred
            exc_val: Exception value if an exception occurred
            exc_tb: Exception traceback if an exception occurred
        """
        # Step 1: Stop queue listener first (prevents new messages)
        if hasattr(self, 'queue_listener'):
            try:
                self.queue_listener.stop()
            except Exception as e:
                # Can't use logger here - it may be broken
                print(f"[AsyncLogger] Error stopping queue listener: {e}", file=sys.stderr)

        # Step 2: Close all handlers safely
        # Copy list to avoid modification during iteration
        handlers_to_close = list(self.logger.handlers)

        for handler in handlers_to_close:
            try:
                # Flush buffered data before closing
                handler.flush()
            except Exception as e:
                print(f"[AsyncLogger] Error flushing handler {handler}: {e}", file=sys.stderr)

            try:
                # Close the handler
                handler.close()
            except Exception as e:
                print(f"[AsyncLogger] Error closing handler {handler}: {e}", file=sys.stderr)

            try:
                # Remove from logger
                self.logger.removeHandler(handler)
            except Exception as e:
                print(f"[AsyncLogger] Error removing handler {handler}: {e}", file=sys.stderr)

    def __repr__(self) -> str:
        """
        Returns a readable string representation of the logger.

        Returns:
            str: String representation showing app name, level, and handler count.
        """
        return (
            f"AsyncLogger(app='{self.app_name}', "
            f"level={logging.getLevelName(self.log_level)}, "
            f"handlers={len(self.logger.handlers)})"
        )


# Example usage
if __name__ == "__main__":

    # Create logger instance
    logger = AsyncLogger(app_name = "My App")

    # Use the logger
    logger.info("Application started")
    logger.debug("Debug information", user_id=123, action="login")
    logger.warning("This is a warning")

    try:
        raise ValueError("Example error")
    except Exception as e:
        logger.error("An error occurred", exception=e)

