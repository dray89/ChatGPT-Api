"""
Comprehensive test suite for OpenAI ChatGPT integration.

Tests cover:
- Prompt loading and validation
- Old and new API response formatting
- Conversation state management
- Token tracking and limits
- Response saving to multiple formats
- Error handling and edge cases

Run with: pytest test_open_ai_clean.py -v
"""

import pytest
import os
import json
import csv
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime
from pydantic import ValidationError

# Import classes to test
from open_ai_clean import (
    ChatGPTLLM,
    BulkChatGPTLLM,
    ResponseManager,
    TokenTracker,
    ConversationManager,
    Conversation,
    APIManager
)
from prompt_loader import PromptLoader, PromptConfig


# ============================================================================
# FIXTURES
# ============================================================================

@pytest.fixture
def temp_dir(tmp_path):
    """Create temporary directory for test files."""
    return tmp_path


@pytest.fixture
def sample_prompt_dict():
    """Sample validated prompt dictionary."""
    return {
        "PROMPT": "What is the capital of France?",
        "SYSTEM_INSTRUCTIONS": "You are an expert in geography.",
        "MODEL_NAME": "gpt-4o",
        "CONVERSATION_ID": "",
        "CREATE_CONVERSATION": True,
        "USE_EXISTING_CONVERSATION": False,
        "STATELESS": False,
        "TEMPERATURE": 0.7,
        "TOP_P": 0.9,
        "MAX_TOKENS": 1000
    }


@pytest.fixture
def sample_csv_prompt_file(temp_dir):
    """Create a sample CSV prompt file."""
    csv_path = temp_dir / "test_prompts.csv"

    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=[
            "PROMPT", "SYSTEM_INSTRUCTIONS", "MODEL_NAME",
            "CONVERSATION_ID", "CREATE_CONVERSATION", "USE_EXISTING_CONVERSATION",
            "STATELESS", "TEMPERATURE", "TOP_P", "MAX_TOKENS"
        ])
        writer.writeheader()
        writer.writerow({
            "PROMPT": "What is the capital of France?",
            "SYSTEM_INSTRUCTIONS": "You are an expert in geography.",
            "MODEL_NAME": "gpt-4o",
            "CONVERSATION_ID": "",
            "CREATE_CONVERSATION": "true",
            "USE_EXISTING_CONVERSATION": "false",
            "STATELESS": "false",
            "TEMPERATURE": "0.7",
            "TOP_P": "0.9",
            "MAX_TOKENS": "1000"
        })
        writer.writerow({
            "PROMPT": "Explain quantum computing.",
            "SYSTEM_INSTRUCTIONS": "You are an expert in computer science.",
            "MODEL_NAME": "gpt-4o",
            "CONVERSATION_ID": "",
            "CREATE_CONVERSATION": "true",
            "USE_EXISTING_CONVERSATION": "false",
            "STATELESS": "false",
            "TEMPERATURE": "0.5",
            "TOP_P": "0.95",
            "MAX_TOKENS": "2000"
        })

    return csv_path


@pytest.fixture
def sample_json_prompt_file(temp_dir):
    """Create a sample JSON prompt file."""
    json_path = temp_dir / "test_prompts.json"

    prompts = [
        {
            "PROMPT": "What is the capital of France?",
            "SYSTEM_INSTRUCTIONS": "You are an expert in geography.",
            "MODEL_NAME": "gpt-4o",
            "CONVERSATION_ID": "",
            "CREATE_CONVERSATION": True,
            "USE_EXISTING_CONVERSATION": False,
            "STATELESS": False,
            "TEMPERATURE": 0.7,
            "TOP_P": 0.9,
            "MAX_TOKENS": 1000
        }
    ]

    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(prompts, f)

    return json_path


@pytest.fixture
def mock_openai_client():
    """Mock OpenAI client."""
    client = Mock()
    client.responses = Mock()
    client.conversations = Mock()
    return client


@pytest.fixture
def mock_old_api_response():
    """Mock old API (Chat Completions) response."""
    response = Mock()
    response.choices = [Mock()]
    response.choices[0].message.content = "Paris is the capital of France."
    response.usage.prompt_tokens = 20
    response.usage.completion_tokens = 10
    response.usage.total_tokens = 30
    return response


@pytest.fixture
def mock_new_api_response():
    """Mock new API (Responses) response object."""
    response = Mock()
    response.id = "resp_test123"
    response.status = "completed"
    response.usage.input_tokens = 25
    response.usage.output_tokens = 15
    response.usage.total_tokens = 40
    response.output = [Mock()]
    response.output[0].content = [Mock()]
    response.output[0].content[0].text = "Paris is the capital of France."
    return response


@pytest.fixture
def mock_conversation():
    """Mock conversation object."""
    conv = Mock()
    conv.id = "conv_test123"
    conv.status = "active"
    return conv


# ============================================================================
# PROMPT LOADER TESTS
# ============================================================================

class TestPromptLoader:
    """Test prompt loading and validation."""

    def test_load_csv_prompts(self, sample_csv_prompt_file):
        """Test loading prompts from CSV file."""
        loader = PromptLoader(sample_csv_prompt_file)
        assert len(loader.prompt_dict) == 2
        assert loader.prompt_dict[0]["PROMPT"] == "What is the capital of France?"

    def test_load_json_prompts(self, sample_json_prompt_file):
        """Test loading prompts from JSON file."""
        loader = PromptLoader(sample_json_prompt_file)
        assert len(loader.prompt_dict) == 1
        assert loader.prompt_dict[0]["PROMPT"] == "What is the capital of France?"

    def test_pydantic_validation_success(self, sample_prompt_dict):
        """Test Pydantic validation with valid data."""
        config = PromptConfig(**sample_prompt_dict)
        assert config.TEMPERATURE == 0.7
        assert config.TOP_P == 0.9
        assert config.MAX_TOKENS == 1000

    def test_pydantic_type_coercion(self):
        """Test Pydantic converts strings to proper types."""
        data = {
            "PROMPT": "Test",
            "SYSTEM_INSTRUCTIONS": "Test",
            "MODEL_NAME": "gpt-4o",
            "CONVERSATION_ID": "",
            "CREATE_CONVERSATION": "true",  # String
            "USE_EXISTING_CONVERSATION": "false",  # String
            "STATELESS": "false",  # String
            "TEMPERATURE": "0.7",  # String
            "TOP_P": "0.9",  # String
            "MAX_TOKENS": "1000"  # String
        }
        config = PromptConfig(**data)
        assert isinstance(config.TEMPERATURE, float)
        assert isinstance(config.TOP_P, float)
        assert isinstance(config.MAX_TOKENS, int)
        assert isinstance(config.CREATE_CONVERSATION, bool)

    def test_temperature_validation_range(self, sample_prompt_dict):
        """Test temperature must be between 0 and 2."""
        # Valid
        sample_prompt_dict["TEMPERATURE"] = 1.5
        config = PromptConfig(**sample_prompt_dict)
        assert config.TEMPERATURE == 1.5

        # Invalid - too high
        sample_prompt_dict["TEMPERATURE"] = 2.5
        with pytest.raises(ValidationError):
            PromptConfig(**sample_prompt_dict)

        # Invalid - negative
        sample_prompt_dict["TEMPERATURE"] = -0.1
        with pytest.raises(ValidationError):
            PromptConfig(**sample_prompt_dict)

    def test_top_p_validation_range(self, sample_prompt_dict):
        """Test top_p must be between 0 and 1."""
        # Valid
        sample_prompt_dict["TOP_P"] = 0.5
        config = PromptConfig(**sample_prompt_dict)
        assert config.TOP_P == 0.5

        # Invalid
        sample_prompt_dict["TOP_P"] = 1.5
        with pytest.raises(ValidationError):
            PromptConfig(**sample_prompt_dict)

    def test_max_tokens_validation(self, sample_prompt_dict):
        """Test max_tokens must be positive."""
        sample_prompt_dict["MAX_TOKENS"] = 0
        with pytest.raises(ValidationError):
            PromptConfig(**sample_prompt_dict)

        sample_prompt_dict["MAX_TOKENS"] = -100
        with pytest.raises(ValidationError):
            PromptConfig(**sample_prompt_dict)

    def test_str_to_bool_conversion(self, sample_csv_prompt_file):
        """Test string boolean conversion."""
        loader = PromptLoader(sample_csv_prompt_file)
        prompt = loader.prompt_dict[0]
        assert isinstance(prompt["CREATE_CONVERSATION"], bool)
        assert prompt["CREATE_CONVERSATION"] is True
        assert prompt["STATELESS"] is False


# ============================================================================
# API FORMATTING TESTS
# ============================================================================

class TestAPIFormatting:
    """Test prompt formatting for old and new APIs."""

    @patch('open_ai_clean.LoadConfig')
    @patch('open_ai_clean.APIManager')
    def test_old_api_format(self, mock_api_manager, mock_config, sample_prompt_dict, temp_dir):
        """Test old API message formatting."""
        # Setup mocks
        mock_config.return_value.config = Mock()
        config_path = temp_dir / "config.py"
        config_path.write_text("API_KEY = 'test'\nMAX_OVERALL_TOKEN_LIMIT = 10000\nTOKEN_LIMIT_OVERRIDE = True")

        llm = ChatGPTLLM(config_path)
        formatted = llm.old_api_format_prompt(sample_prompt_dict)

        assert len(formatted) == 2
        assert formatted[0]["role"] == "system"
        assert formatted[0]["content"] == "You are an expert in geography."
        assert formatted[1]["role"] == "user"
        assert formatted[1]["content"] == "What is the capital of France?"

    @patch('open_ai_clean.LoadConfig')
    @patch('open_ai_clean.APIManager')
    def test_new_api_format(self, mock_api_manager, mock_config, sample_prompt_dict, temp_dir):
        """Test new API message formatting."""
        mock_config.return_value.config = Mock()
        config_path = temp_dir / "config.py"
        config_path.write_text("API_KEY = 'test'\nMAX_OVERALL_TOKEN_LIMIT = 10000\nTOKEN_LIMIT_OVERRIDE = True")

        llm = ChatGPTLLM(config_path)
        formatted = llm.new_api_format_prompt(sample_prompt_dict)

        assert "instructions" in formatted
        assert "input" in formatted
        assert formatted["instructions"] == "You are an expert in geography."
        assert formatted["input"][0]["type"] == "message"
        assert formatted["input"][0]["role"] == "user"
        assert formatted["input"][0]["content"][0]["type"] == "input_text"
        assert formatted["input"][0]["content"][0]["text"] == "What is the capital of France?"


# ============================================================================
# TOKEN TRACKER TESTS
# ============================================================================

class TestTokenTracker:
    """Test token usage tracking and limits."""

    def test_token_tracker_initialization(self):
        """Test token tracker initializes correctly."""
        tracker = TokenTracker(token_limit=10000)
        assert tracker.token_limit == 10000
        assert tracker.total_token_usage == 0

    def test_get_response_usage_old_api(self, mock_old_api_response):
        """Test extracting token usage from old API response."""
        tracker = TokenTracker(10000)
        usage = tracker.get_response_usage(mock_old_api_response, api="old")

        assert usage["prompt_tokens"] == 20
        assert usage["completion_tokens"] == 10
        assert usage["total_tokens"] == 30

    def test_get_response_usage_new_api(self, mock_new_api_response):
        """Test extracting token usage from new API response."""
        tracker = TokenTracker(10000)
        usage = tracker.get_response_usage(mock_new_api_response, api="new")

        assert usage["prompt_tokens"] == 25
        assert usage["completion_tokens"] == 15
        assert usage["total_tokens"] == 40

    def test_update_token_usage(self, mock_old_api_response):
        """Test token usage accumulation."""
        tracker = TokenTracker(10000)

        tracker._update_token_usage(mock_old_api_response, api="old")
        assert tracker.total_token_usage == 30

        tracker._update_token_usage(mock_old_api_response, api="old")
        assert tracker.total_token_usage == 60

    def test_check_token_limit(self):
        """Test token limit checking."""
        tracker = TokenTracker(token_limit=100)

        assert tracker._check_token_limit(50) is False
        assert tracker._check_token_limit(100) is True
        assert tracker._check_token_limit(150) is True


# ============================================================================
# CONVERSATION MANAGER TESTS
# ============================================================================

class TestConversationManager:
    """Test conversation API operations."""

    def test_create_conversation(self, mock_openai_client, mock_conversation):
        """Test creating a new conversation."""
        mock_openai_client.create.return_value = mock_conversation

        manager = ConversationManager(mock_openai_client)
        metadata = {"MODEL_NAME": "gpt-4o", "TEMPERATURE": "0.7"}

        conv = manager.create_conversation(metadata)
        assert conv.id == "conv_test123"

    def test_get_conversation(self, mock_openai_client, mock_conversation):
        """Test retrieving existing conversation."""
        mock_openai_client.retrieve.return_value = mock_conversation

        manager = ConversationManager(mock_openai_client)
        conv = manager.get_conversation("conv_test123")

        assert conv.id == "conv_test123"

    def test_metadata_length_validation(self, mock_openai_client):
        """Test metadata validation limits."""
        manager = ConversationManager(mock_openai_client)

        # Too many keys
        metadata = {f"key{i}": "value" for i in range(20)}
        result = manager._check_metadata_length(truncate=True, metadata=metadata)
        assert len(result) == 16

        # Key too long
        metadata = {"a" * 100: "value"}
        result = manager._check_metadata_length(truncate=True, metadata=metadata)
        assert len(list(result.keys())[0]) == 64

        # Value too long
        metadata = {"key": "v" * 1000}
        result = manager._check_metadata_length(truncate=True, metadata=metadata)
        assert len(result["key"]) == 512


# ============================================================================
# RESPONSE MANAGER TESTS
# ============================================================================

class TestResponseManager:
    """Test response cleaning and saving."""

    def test_clean_text_response(self):
        """Test text response cleaning."""
        prompt = {}
        manager = ResponseManager(prompt, Mock())

        dirty_text = "  Multiple   spaces  \n\n  and newlines  "
        cleaned = manager.clean_text(dirty_text)

        assert cleaned == "Multiple spaces and newlines"

    def test_clean_json_response(self):
        """Test JSON response cleaning."""
        prompt = {}
        manager = ResponseManager(prompt, Mock())

        json_str = '{"key": "value", "number": 42}'
        cleaned = manager.clean_json(json_str)

        assert isinstance(cleaned, dict)
        assert cleaned["key"] == "value"
        assert cleaned["number"] == 42

    def test_save_response_as_csv(self, temp_dir, sample_prompt_dict):
        """Test saving response as CSV."""
        csv_path = temp_dir / "output.csv"
        prompt = sample_prompt_dict
        manager = ResponseManager(prompt, Mock())

        tokens = {"prompt_tokens": 20, "completion_tokens": 10, "total_tokens": 30}
        response = "Paris is the capital of France."

        manager.save_response_as_csv(
            prompt, response, tokens, "conv_123", str(csv_path)
        )

        assert csv_path.exists()

        with open(csv_path, 'r') as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            assert len(rows) == 1
            assert rows[0]["response"] == response
            assert rows[0]["conversation_id"] == "conv_123"

    def test_save_response_as_json(self, temp_dir, sample_prompt_dict):
        """Test saving response as JSON."""
        json_path = temp_dir / "output.json"
        prompt = sample_prompt_dict
        manager = ResponseManager(prompt, Mock())

        tokens = {"prompt_tokens": 20, "completion_tokens": 10, "total_tokens": 30}
        response = "Paris is the capital of France."

        manager.save_response_as_json(
            prompt, response, tokens, "conv_123", str(json_path)
        )

        assert json_path.exists()

        with open(json_path, 'r') as f:
            data = json.load(f)
            assert len(data) == 1
            assert data[0]["response"] == response
            assert data[0]["conversation_id"] == "conv_123"

    def test_save_response_as_docx(self, temp_dir, sample_prompt_dict):
        """Test saving response as DOCX."""
        docx_path = temp_dir / "output.docx"
        prompt = sample_prompt_dict
        manager = ResponseManager(prompt, Mock())

        tokens = {"prompt_tokens": 20, "completion_tokens": 10, "total_tokens": 30}
        response = "Paris is the capital of France."

        manager.save_response_as_docx(
            prompt, response, tokens, "conv_123", str(docx_path)
        )

        assert docx_path.exists()


# ============================================================================
# ERROR HANDLING TESTS
# ============================================================================

class TestErrorHandling:
    """Test error handling and edge cases."""

    def test_invalid_prompt_file_path(self):
        """Test handling of non-existent prompt file."""
        with pytest.raises(Exception):
            PromptLoader("nonexistent_file.csv")

    def test_unsupported_file_extension(self, temp_dir):
        """Test handling of unsupported file type."""
        bad_file = temp_dir / "test.txt"
        bad_file.write_text("test")

        with pytest.raises(Exception):
            PromptLoader(bad_file)

    def test_invalid_json_format(self, temp_dir):
        """Test handling of malformed JSON."""
        bad_json = temp_dir / "bad.json"
        bad_json.write_text("{ invalid json }")

        # Should raise appropriate error
        with pytest.raises(Exception):
            PromptLoader(bad_json)

    def test_missing_required_fields(self):
        """Test validation error for missing fields."""
        incomplete_data = {
            "PROMPT": "Test",
            # Missing required fields
        }

        with pytest.raises(ValidationError):
            PromptConfig(**incomplete_data)


# ============================================================================
# RUN TESTS
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
