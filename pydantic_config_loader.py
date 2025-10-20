"""
Configuration Manager - Pydantic Multi-Format Loader

Extended from Basic Template with support for JSON, YAML, and TOML files.
This module provides a flexible configuration loading system that can handle
multiple file formats with robust error handling.

Author: Debra Ray
Version: 1.0.0
Get more templates: raydebra.gumroad.com
"""

import importlib.util
import importlib
import sys
import os
import json
from pathlib import Path
from datetime import datetime
from enum import Enum
from typing import Dict, Any, Optional, Type, Union, TypeVar
from types import ModuleType
from config_manager import UserConfig
from async_logger import AsyncLogger
import utilities
from pydantic import ValidationError 

ConfigT = TypeVar('ConfigT', bound='LoadConfig')


__all__ = [
    'LoadConfig'
]

class LoadConfig:
    """
    Multi-format configuration manager for loading and validating configuration files.
    
    Features:
    - Supports Python, JSON, YAML, and TOML file formats
    - Dynamic module loading from Python files
    - Type-hint based validation for basic types
    - Attribute assignment with type checking
    - Detailed error reporting and handling
    - Safe value retrieval with defaults
    
    Usage:
        config = LoadConfig("config.py")  # or .json, .yaml, .toml
        value = config.get("key", default_value)
    """

    def __init__(self, config_file_path: Union[str, bytes, os.PathLike]):
        """
        Initialize the Config object with a configuration file.

        Args:
            config_file_path: Path to the configuration file (required)
                              Supported formats: .py, .json, .yaml, .yml, .toml
        
        Raises:
            ValueError: If the path is empty or has an unsupported extension
            FileNotFoundError: If the file doesn't exist
            TypeError: If config_file_path is not a string, bytes, or PathLike object
        """
        self.logger = AsyncLogger(app_name = "ChatGPTLLM").logger
        self.config_file_path: Union[str, bytes, os.PathLike] = config_file_path
        self._raw_config: Dict[str, Any] = self.load(config_file_path)
        self.timestamp: str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.date: str = datetime.now().strftime("%Y-%m-%d")

        try:
            self.config = UserConfig(**self._raw_config)
        except ValidationError as e:
            self._handle_validation_error(e, config_file_path)
            raise

    def _check_file_path(self, config_file_path: Union[str, bytes, os.PathLike]) -> bool:
        """
        Validate the provided configuration file path.

        Args:
            config_file_path: The path to the configuration file

        Raises:
            ValueError: If the path is empty
            TypeError: If config_file_path is not a string, bytes, or PathLike object
            FileNotFoundError: If the file does not exist

        Returns:
            True if the file path is valid
        """
        if not config_file_path:
            raise ValueError(
                "config_file_path cannot be None or empty. "
                "Provide a path to your configuration file during LoadConfig initialization: LoadConfig('path/to/config.py')."
            )

        if not isinstance(config_file_path, (str, bytes, os.PathLike)):
            raise TypeError("config_file_path must be a string, bytes, or os.PathLike object.")


        # Check file existence using os.path.exists
        if not os.path.isfile(config_file_path):
            abs_path = os.path.abspath(config_file_path)
            raise FileNotFoundError(
                f"Config file not found: {abs_path}\n"
                f"Searched in: {os.path.dirname(abs_path)}\n"
                f"Make sure the file exists and the path is correct."
            )

        return True

    def _get_file_extension(self, config_file_path: Union[str, bytes, os.PathLike]) -> str:
        """
        Determine and validate the file extension for the configuration file.

        Args:
            config_file_path: The path to the configuration file

        Returns:
            The determined file extension as a string (including the dot)
            
        Raises:
            ValueError: If the file extension is not supported (.py, .json, .csv)
        """

        # Check file extension using os.path.splitext
        _, file_ext = os.path.splitext(str(config_file_path))
        if file_ext not in ['.py', '.json', ".csv"]:
            raise ValueError(
                f"Config file must be a .py, .csv, or .json file, got '{file_ext}' instead. "
            )

        return file_ext

    def load(self, config_file_path: Union[str , bytes , os.PathLike]) -> Dict[str, Any]:
        """
        Load configuration from a file based on its extension.
        
        This method determines the file format from the extension and delegates
        to the appropriate loader method.
        
        Args:
            config_file_path: Path to the configuration file
            
        Returns:
            Dictionary containing the loaded configuration
            
        Raises:
            ValueError: If the file extension is not supported
            FileNotFoundError: If the file doesn't exist
            Various format-specific exceptions depending on the file type
        """
        self._check_file_path(config_file_path)
        file_ext = self._get_file_extension(config_file_path)

        if file_ext == '.py':
            return self._load_python(config_file_path)
        elif file_ext == '.json':
            return self._load_json(config_file_path)
        elif file_ext == ".csv":
            return self._load_csv(config_file_path)
        
        raise ValueError(f"Unsupported config file extension: {file_ext}")

    def _load_python(self, config_file_path: Union[str , bytes , os.PathLike]) -> Dict[str, Any]:
        """
        Load a Python configuration file as a module and extract its variables.

        Args:
            config_file_path: Path to the Python configuration file

        Returns:
            Dictionary containing the loaded configuration variables
            
        Raises:
            SyntaxError: If the Python file contains syntax errors
            ImportError: If the Python file imports missing dependencies
            AttributeError: If accessing undefined variables in the config file
            Various other exceptions based on the Python file's content
        """

        config_file_path = Path(config_file_path)

        # Load the config file as a module
        config_module = self._load_module_from_path(config_file_path)

        config = self._make_config_dict(config_module)

        return config

    def get(self, key: str, default: Any = None) -> Any:
        """
        Safely retrieve a value from the configuration with a default fallback.

        Args:
            key: The key of the configuration value to retrieve
            default: The default value to return if the key is not found

        Returns:
            The value associated with the key, or the default value if not found

        Example:
            >>> config = LoadConfig('config.py')
            >>> port = config.get('port', 8000)  # Returns 8000 if 'port' not in config
        """

        return self.config.get(key, default)

    def _handle_validation_error(self, error: ValidationError, config_file_path: Union[str, bytes, os.PathLike]) -> None:
        """
        Parse and log Pydantic validation errors with actionable messages.

        Args:
            error: Pydantic ValidationError containing field-level errors
            config_file_path: Path to the config file being validated
        """
        errors = error.errors()
        self.logger.critical(f"[LoadConfig.__init__] Config validation failed | File: {config_file_path} | Errors: {len(errors)} field(s)")

        for err in errors:
            field = '.'.join(str(loc) for loc in err['loc'])
            error_type = err['type']
            error_msg = err['msg']
            input_value = err.get('input', 'N/A')

            if error_type == 'missing':
                self.logger.critical(f"[LoadConfig.__init__] Missing required field | Field: {field} | Action: Add '{field}' to config file")
            elif error_type in ['int_parsing', 'float_parsing', 'bool_parsing']:
                expected_type = error_type.split('_')[0]
                self.logger.critical(f"[LoadConfig.__init__] Invalid type | Field: {field} | Expected: {expected_type} | Got: {input_value} | Action: Fix value in config file")
            elif 'greater_than' in error_type or 'less_than' in error_type:
                self.logger.critical(f"[LoadConfig.__init__] Value out of range | Field: {field} | Value: {input_value} | Error: {error_msg} | Action: Check field value constraints")
            elif error_type == 'value_error':
                self.logger.critical(f"[LoadConfig.__init__] Invalid value | Field: {field} | Value: {input_value} | Error: {error_msg} | Action: Fix value in config file")
            else:
                self.logger.critical(f"[LoadConfig.__init__] Validation error | Field: {field} | Type: {error_type} | Value: {input_value} | Error: {error_msg} | Action: Fix config file")


    def __repr__(self) -> str:
        """
        Return a developer-friendly string representation of this object.

        Returns:
            String representation showing file name and number of config items
            
        Example:
            >>> config = LoadConfig('config.py')
            >>> print(config)
            Config(file='config.py', items=15)
        """
        items = len(self.config) if hasattr(self, 'config') else 0
        
        return f"Config(file='{self.config_file_path}', items={items})"

    # Private helper methods

    def _load_module_from_path(self, config_file_path: Path) -> ModuleType:
        """
        Dynamically load a Python module from a file path.

        Uses importlib to load the config file as a Python module and execute
        its code. Generates a unique module name to avoid conflicts in sys.modules.

        Args:
            config_file_path: Path to the Python file to load

        Returns:
            The loaded module object with all its attributes accessible

        Raises:
            FileNotFoundError: If the config file doesn't exist
            SyntaxError: If the config file has invalid Python syntax
            ImportError: If the config file imports missing dependencies
            AttributeError: If accessing undefined variables in the config
            TypeError: If spec creation fails
            RuntimeError: For other unexpected errors

        Note:
            Module name is generated with random hex suffix to prevent conflicts
            when loading multiple config files.
        """
        try:
            module_name = f"config_{config_file_path.stem}_{os.urandom(4).hex()}"
            spec = importlib.util.spec_from_file_location(module_name, str(config_file_path))
            if spec is None or spec.loader is None:
                raise TypeError(
                    f"Could not create module spec for config file.\n"
                    f"  File path: {config_file_path.absolute()}\n"
                    f"  Module name: '{module_name}'\n"
                    f"  spec is None: {spec is None}\n"
                    f"  spec.loader is None: {spec.loader is None if spec else 'N/A'}\n"
                    f"This usually means the file is not a valid Python module."
                )

            # Create or update the module
            module = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = module

            # Execute the module code (this is where most errors occur)
            spec.loader.exec_module(module)

            return module

        except SyntaxError as e:
            message = (f"Syntax error in config file at line {e.lineno}, column {e.offset}:\n"
                f"  File: {self.config_file_path.absolute()}\n"
                f"  Line {e.lineno}: {e.text.strip() if e.text else 'N/A'}\n"
                f"  Error: {e.msg}\n"
                f"  Problem at: {' ' * (e.offset - 1) if e.offset else ''}^\n"
                f"Fix the Python syntax error and try again.")
            self.logger.critical(message)

        except ImportError as e:

            message = (
                f"Import error while loading config file:\n"
                f"  Config file: {self.config_file_path.absolute()}\n"
                f"  Module name: '{module_name}'\n"
                f"  Error: {str(e)}\n"
                f"  Missing module: {e.name if hasattr(e, 'name') and e.name else 'unknown'}\n"
                f"Make sure all required modules are installed (e.g., pip install {e.name if hasattr(e, 'name') and e.name else '<module>'})."
            )
            self.logger.critical(message)

        except (NameError, AttributeError) as e:
            self.logger.critical(
                f"Variable/attribute error in config file:\n"
                f"  Config file: {self.config_file_path.absolute()}\n"
                f"  Module name: '{module_name}'\n"
                f"  Error: {str(e)}\n"
                f"Check that all variables are defined before use in your config file."
            )

        except Exception as e:
            # Catch-all for truly unexpected errors (with full context preserved)
            self.logger.critical(
                f"Unexpected error loading config file:\n"
                f"  Config file: {self.config_file_path.absolute()}\n"
                f"  Module name: '{module_name}'\n"
                f"  Error type: {type(e).__name__}\n"
                f"  Error message: {str(e)}\n"
                f"Please check the config file for issues and ensure it's a valid Python file."
            )

    def _make_config_dict(self, module: ModuleType) -> Dict[str, Any]:
        """
        Extract public configuration variables from a loaded Python module.

        Filters out:
            - Private attributes (starting with _)
            - Dunder attributes (__name__, __file__, etc.)
            - Callable objects (functions, classes, methods)
            - Built-in modules

        Args:
            module: The loaded Python module

        Returns:
            Dictionary of configuration variables mapped to their values.
            Only includes public, non-callable attributes.

        Raises:
            RuntimeError: If error occurs accessing module attributes
            TypeError: If module parameter is not a ModuleType
        """
        config = {}
        try:
            if type(module) is not ModuleType:
                raise TypeError(f"Expected a module, got {type(module).__name__} instead.")
        
            attr_names = dir(module)
 
        except RuntimeError as e:
            self.logger.critical(
                f"Error extracting config variables from module:\n"
                f"  Module: {module.__name__ if hasattr(module, '__name__') else 'unknown'}\n"
                f"  Error type: {type(e).__name__}\n"
                f"  Error message: {str(e)}\n"
                f"Ensure the module is a valid Python file with accessible variables."
            )

        for name in attr_names:
            try:
                if not hasattr(module, name):
                    continue  # Skip if attribute doesn't exist (shouldn't happen)

                if callable(getattr(module, name)):
                    continue  # Skip functions and methods

                if name.startswith('_'):
                    continue  # Skip private and dunder attributes

                if name in config:
                    continue  # Skip if already added (shouldn't happen)

                value = getattr(module, name)
                config.update({name: value})

            except RuntimeError as e:
                self.logger.critical(
                    f"Error accessing attribute '{name}' in module:\n"
                    f"  Module: {module.__name__ if hasattr(module, '__name__') else 'unknown'}\n"
                    f"  Attribute: '{name}'\n"
                    f"  Error type: {type(e).__name__}\n"
                    f"  Error message: {str(e)}\n"
                    f"Check that the attribute is defined and accessible."
                )
            except Exception as e:
                self.logger.critical(
                    f"Unexpected error accessing attribute '{name}' in module:\n"
                    f"  Module: {module.__name__ if hasattr(module, '__name__') else 'unknown'}\n"
                    f"  Attribute: '{name}'\n"
                    f"  Error type: {type(e).__name__}\n"
                    f"  Error message: {str(e)}\n"
                    f"Check that the attribute is defined and accessible."
                )

        return config

    def _load_json(self, file_path: Path) -> Dict[str, Any]:
        """
        Load a JSON configuration file.

        Args:
            file_path: Path to the .json file

        Returns:
            Dictionary of configuration data

        Raises:
            ValueError: If JSON is invalid (wraps JSONDecodeError)
            IOError: If file cannot be read or other issues occur
        """
        try:
            return utilities.load_json(file_path)
        except json.JSONDecodeError as e:
            self.logger.critical(f"Invalid JSON in {file_path}: {e}")
        except Exception as e:
            self.logger.critical(f"Failed to load JSON config file: {file_path} with error {e}")

    def _load_csv(self, file_path: Path) -> Dict[str, Any]:
        try:
            return utilities.load_csv(file_path)
        except Exception as e:
            self.logger.critical(f'failed to load CSV config file from {file_path} with error {e}')
