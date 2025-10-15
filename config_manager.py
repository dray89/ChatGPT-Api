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
try:
    import yaml  # optional dependency for to_yaml
except Exception: 
    yaml = None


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
    MODEL_NAME: str
    PROMPT_FILE_PATH: str | bytes | os.PathLike
    OUTPUT_FILE_PATH: str | bytes | os.PathLike
    # Put in your own model parameters here
    TEMPERATURE: float
    TOP_P: float
    REPETITION_PENALTY: float
    DO_SAMPLE: bool
    EARLY_STOPPING: bool
    NO_REPEAT_NGRAM_SIZE: int
    NUM_BEAMS: int
    PAST_PRESENT_SHARE_BUFFER: float
    MIN_LENGTH: int
    MAX_TOKENS: int
    MAX_LENGTH: int
    SEED: int
    API_KEY: SecretStr  # Use SecretStr for sensitive data
    CONVERSATION_HISTORY_PATH: Optional[str | bytes | os.PathLike] = None  # Optional: Path to load existing conversation history
    # Optional prompt enhancements
    PERSPECTIVE: Optional[str] = None
    STYLE: Optional[str] = None
    TONE: Optional[str] = None
    CONSTRAINT: Optional[str] = None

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

    @model_validator(mode='after')
    def custom_validation(self):
        """Custom validation logic after initialization."""
        self.validate_temperature()

        self.validate_topp()

        self.validate_repetition_penalty()

        self.validate_max_tokens()

        self.validate_length()

        self.validate_num_beams()

        return self

    def validate_ngram_size(self):
        """Ensure NO_REPEAT_NGRAM_SIZE is >= 0."""
        if self.NO_REPEAT_NGRAM_SIZE is not None and self.NO_REPEAT_NGRAM_SIZE < 0:
            raise ValueError('NO_REPEAT_NGRAM_SIZE must be >= 0')
        return self

    def validate_num_beams(self):
        """Ensure NUM_BEAMS is > 0."""
        if self.NUM_BEAMS is not None and self.NUM_BEAMS <= 0:
            raise ValueError('NUM_BEAMS must be > 0')
        return self

    def validate_repetition_penalty(self):
        """Ensure REPETITION_PENALTY is >= 1."""
        if self.REPETITION_PENALTY is not None and self.REPETITION_PENALTY < 1:
            raise ValueError('REPETITION_PENALTY must be >= 1')
        return self

    def validate_max_tokens(self):
        """Ensure MAX_TOKENS is > 0."""
        if self.MAX_TOKENS is not None and self.MAX_TOKENS <= 0:
            raise ValueError('MAX_TOKENS must be > 0')
        return self

    def validate_topp(self):
        """Ensure TOP_P is between 0 and 1."""
        if self.TOP_P is not None and (self.TOP_P < 0 or self.TOP_P > 1):
            raise ValueError('TOP_P must be between 0 and 1')
        return self
    
    def validate_temperature(self):
        """Ensure TEMPERATURE is between 0 and 1."""
        if self.TEMPERATURE is not None and (self.TEMPERATURE < 0 or self.TEMPERATURE > 2):
            raise ValueError('TEMPERATURE must be between 0 and 2')
        return self

    def validate_length(self):
        """Ensure MAX_LENGTH is greater than or equal to MIN_LENGTH."""
        # If MAX_LENGTH is not set, no need to compare
        if not self.MAX_LENGTH:
            return True

        # if MAX_LENGTH IS NEGATIVE OR ZERO, RAISE ERROR
        if not self.MAX_LENGTH > 0:
            raise ValueError('MAX_LENGTH must be greater than 0')

        # If MIN_LENGTH is not set, no need to compare
        if not self.MIN_LENGTH:
            return True

        # If MIN_LENGTH is negative or zero, raise error
        if not self.MIN_LENGTH > 0:
            raise ValueError('MIN_LENGTH must be greater than 0')

        # Ensure MAX_LENGTH is greater than MIN_LENGTH
        if self.MAX_LENGTH < self.MIN_LENGTH:
            raise ValueError('MAX_LENGTH must be greater than MIN_LENGTH')

        # All validations passed
        return self




