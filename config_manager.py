"""
Easy to edit and extend Pydantic classes.
Can serve as a starting point for your own projects!
Demonstrates major Pydantic and pydantic_settings features in 5 classes.

Classes:
1. CommaSeparatedEnvSource - Custom environment variable parsing
2. NestedDataModel - BaseModel for nested configurations
3. AzureKeyVaultConfig - Azure Key Vault secrets integration
4. GoogleCloudSecretsConfig - GCP Secret Manager + Docker secrets
5. ApplicationConfig - Core Pydantic validation features 
"""

from asyncio import streams
from datetime import datetime
from pickletools import int4
import sys
import json
import os
from typing import Union, Any, Optional
from collections.abc import Callable
from pydantic.fields import FieldInfo
import json
from datetime import datetime
from typing import Any, Dict, Optional, Set, Union


from typing_extensions import Annotated
from pydantic import (
    model_validator,   # Decorator for custom validation methods (pre=True/after)
    BaseModel,          # Core typed data model with validation and serialization
    ConfigDict,         # v2 model config (assign to `model_config` for env prefix, extra, etc.)
    ValidationError,    # Exception raised on validation failures (.errors() for details)
    Field,              # Field metadata: default, alias, examples, constraints, repr=False
    AliasChoices,       # Allow multiple input aliases for one field when parsing
    SecretStr,          # Secret string with masked repr and masked JSON dump
    TypeAdapter,        # Validate/serialize arbitrary types without defining a BaseModel
)

from pydantic_settings import (
    BaseSettings,                 # Settings model that can load values from multiple sources (env, files, CLI)
    CliPositionalArg,             # Mark a settings field as a positional CLI argument
    CliSubCommand,                # Define a subcommand with its own settings model
    get_subcommand,               # Helper to read which subcommand was chosen from CLI args
    EnvSettingsSource,            # Built-in source that reads environment variables (supports nested delimiters)
    PydanticBaseSettingsSource,   # Base class to implement a custom settings source
    SettingsConfigDict,           # v2 settings config dict (env_prefix, env_nested_delimiter, case_sensitive, etc.)
    CliApp,                       # Build a CLI app from your settings models with flags and help text
    AzureKeyVaultSettingsSource,          # Cloud secret source for Azure Key Vault (requires extra deps)
    GoogleSecretManagerSettingsSource,    # Cloud secret source for Google Secret Manager (requires extra deps)
)


# =============================================================================
# CLASS 5: Application Configuration (Core Features + CLI)
# =============================================================================

class UserConfig(BaseSettings):
    """
    Core application configuration demonstrating most Pydantic features.

    Demonstrates:
    - Type validation (str, int, float, datetime, list, set)
    - DSN validation (Redis, PostgreSQL, AMQP)
    - Field aliases (alias, validation_alias, AliasChoices)
    - ImportString for dynamic function imports
    - Environment variable prefix
    - Nested delimiter for complex objects
    - Case sensitivity
    - String max length validation
    - Revalidate instances on assignment
    - Nested models (DatabaseCredentials, RedisConfig, NestedDataModel)
    - CLI parsing with CliSubCommand
    - SecretStr for sensitive data


    """
    PROMPT_FILE_PATH: str | bytes | os.PathLike
    OUTPUT_FILE_PATH: str | bytes | os.PathLike
    API_KEY: SecretStr  # Use SecretStr for sensitive data
    MAX_OVERALL_TOKEN_LIMIT: int 
    TOKEN_LIMIT_OVERRIDE: bool

    # =========================================================================
    # Authentication & Security (with aliases)
    # =========================================================================
    #auth_token: str = Field(default='default-token', validation_alias='my_auth_key')
    #api_key: str = Field(default='default-key', alias='my_api_key')

    # =========================================================================
    # Model Configuration
    # =========================================================================
    model_config = SettingsConfigDict(

        env_prefix= "OPENAI_",
        #env_nested_delimiter='__',
        case_sensitive=True,
        str_max_length=500,
        revalidate_instances='always',
        populate_by_name=True,  # Allow both field names and aliases
    )






