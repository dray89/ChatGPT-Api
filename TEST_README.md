# Comprehensive Test Suite for OpenAI ChatGPT Integration

This directory contains a complete test suite for testing all workflows and features of the OpenAI ChatGPT integration.

## Test Files Overview

### Main Test File
- **`test_open_ai_clean.py`** - Comprehensive pytest test suite covering all functionality

### Test Configuration Files (`test_configs/`)

All config files require the `OPENAI_API_KEY` environment variable to be set:
```powershell
# PowerShell
$env:OPENAI_API_KEY = "your-api-key-here"

# CMD
set OPENAI_API_KEY=your-api-key-here

# Bash/Linux
export OPENAI_API_KEY="your-api-key-here"
```

| Config File | Purpose | Output Format |
|------------|---------|---------------|
| `test_config_stateless.py` | Tests old Chat Completions API (stateless mode) | DOCX |
| `test_config_conversation.py` | Tests new Responses API with conversation management | DOCX |
| `test_config_existing_conversation.py` | Tests continuing an existing conversation | DOCX |
| `test_config_token_limit.py` | Tests token limit enforcement | CSV |
| `test_config_json_output.py` | Tests JSON output format | JSON |
| `test_config_csv_output.py` | Tests CSV output format | CSV |

### Test Prompt Files (`test_prompts/`)

| Prompt File | Workflow Tested | Number of Prompts |
|------------|-----------------|-------------------|
| `test_prompts_stateless.csv` | Stateless mode (old API) | 5 |
| `test_prompts_new_conversation.csv` | Create new conversations (new API) | 5 |
| `test_prompts_existing_conversation.csv` | Continue existing conversation | 3 |
| `test_prompts_mixed.csv` | Mix of stateless and conversation modes | 8 |
| `test_prompts_token_limit.csv` | Token limit testing (intentionally exceeds limit) | 10 |
| `test_prompts.json` | JSON format prompts (mixed workflows) | 3 |

## Workflows Tested

### 1. Stateless Mode (Old Chat Completions API)
**Config:** `test_config_stateless.py`
**Prompts:** `test_prompts_stateless.csv`

Tests the traditional Chat Completions API without conversation management. Each prompt is independent.

```bash
python open_ai_clean.py
# Uses config/config.py by default
# Or specify test config:
# Update config/config.py to point to test files
```

**Prompt Configuration:**
- `STATELESS = TRUE`
- `CREATE_CONVERSATION = FALSE`
- `USE_EXISTING_CONVERSATION = FALSE`

### 2. New Conversation Mode (New Responses API)
**Config:** `test_config_conversation.py`
**Prompts:** `test_prompts_new_conversation.csv`

Tests creating new conversations with the Responses API. Each prompt creates a separate conversation.

**Prompt Configuration:**
- `STATELESS = FALSE`
- `CREATE_CONVERSATION = TRUE`
- `USE_EXISTING_CONVERSATION = FALSE`
- `CONVERSATION_ID` is empty

### 3. Existing Conversation Mode
**Config:** `test_config_existing_conversation.py`
**Prompts:** `test_prompts_existing_conversation.csv`

Tests continuing an existing conversation.

**Setup Required:**
1. First create a conversation using workflow #2
2. Copy the conversation ID from the output
3. Replace `REPLACE_WITH_ACTUAL_CONVERSATION_ID` in the CSV with the real ID

**Prompt Configuration:**
- `STATELESS = FALSE`
- `CREATE_CONVERSATION = FALSE`
- `USE_EXISTING_CONVERSATION = TRUE`
- `CONVERSATION_ID` = actual conversation ID

### 4. Mixed Workflows
**Config:** `test_config_json_output.py` or `test_config_csv_output.py`
**Prompts:** `test_prompts_mixed.csv`

Tests multiple workflows in a single run. Some prompts use stateless mode, others create conversations.

### 5. Token Limit Testing
**Config:** `test_config_token_limit.py`
**Prompts:** `test_prompts_token_limit.csv`

Tests that the program correctly stops when token limit is exceeded. Uses a very low limit (100 tokens) with 10 prompts.

Expected behavior: Should process 1-2 prompts then stop with "Total token limit exceeded" message.

### 6. Output Format Testing

**JSON Output:**
- Config: `test_config_json_output.py`
- Output: `test_output/output.json`

**CSV Output:**
- Config: `test_config_csv_output.py`
- Output: `test_output/output.csv`

**DOCX Output:**
- Config: `test_config_stateless.py` (and others)
- Output: `test_output/*.docx`

## Running Tests

### 1. Unit Tests (Pytest)

```bash
# Install pytest if needed
pip install pytest

# Run all tests
pytest test_open_ai_clean.py -v

# Run specific test class
pytest test_open_ai_clean.py::TestPromptLoader -v

# Run specific test
pytest test_open_ai_clean.py::TestPromptLoader::test_load_csv_prompts -v

# Show detailed output
pytest test_open_ai_clean.py -v --tb=short

# Stop on first failure
pytest test_open_ai_clean.py -x
```

### 2. Integration Tests (Manual)

#### Test Stateless Workflow
```bash
# 1. Update config/config.py
PROMPT_FILE_PATH = "C:/Users/debra/openai/test_prompts/test_prompts_stateless.csv"
OUTPUT_FILE_PATH = "C:/Users/debra/openai/test_output/stateless_output.docx"

# 2. Run the program
python open_ai_clean.py

# 3. Check output file
# Verify test_output/stateless_output.docx contains 5 responses
```

#### Test Conversation Workflow
```bash
# 1. Update config/config.py
PROMPT_FILE_PATH = "C:/Users/debra/openai/test_prompts/test_prompts_new_conversation.csv"
OUTPUT_FILE_PATH = "C:/Users/debra/openai/test_output/conversation_output.docx"

# 2. Run the program
python open_ai_clean.py

# 3. Check output
# Each response should include a conversation ID
# Verify 5 separate conversations were created
```

#### Test Token Limit
```bash
# 1. Update config/config.py
PROMPT_FILE_PATH = "C:/Users/debra/openai/test_prompts/test_prompts_token_limit.csv"
OUTPUT_FILE_PATH = "C:/Users/debra/openai/test_output/token_limit_output.csv"
TOKEN_LIMIT_OVERRIDE = True
MAX_OVERALL_TOKEN_LIMIT = 100

# 2. Run the program
python open_ai_clean.py

# 3. Verify behavior
# Program should stop after 1-2 prompts with "token limit exceeded" message
```

## Test Coverage

The test suite covers:

✅ **Prompt Loading**
- CSV format loading
- JSON format loading
- Pydantic validation
- Type coercion (strings → floats/ints/bools)
- Error handling for invalid files

✅ **Parameter Validation**
- Temperature range (0-2)
- TOP_P range (0-1)
- MAX_TOKENS > 0
- Boolean parsing
- Required field checking

✅ **API Formatting**
- Old API (Chat Completions) format
- New API (Responses) format with conversations
- Input message structure
- Instructions vs input separation

✅ **Token Tracking**
- Usage extraction (both APIs)
- Token accumulation
- Limit checking
- Different field names (prompt_tokens vs input_tokens)

✅ **Conversation Management**
- Creating conversations
- Retrieving conversations
- Metadata validation (16 key limit, 64 char keys, 512 char values)
- Conversation items

✅ **Response Handling**
- Old API response parsing
- New API response parsing
- Text cleaning
- JSON cleaning
- Response status checking

✅ **File Saving**
- CSV output with conversation ID
- JSON output with full metadata
- DOCX output with formatted sections
- Timestamp handling for existing files

✅ **Error Handling**
- Missing files
- Invalid file formats
- Malformed JSON
- Missing required fields
- Type errors
- API errors

## Expected Test Results

### Pytest Unit Tests
All tests should pass:
```
test_open_ai_clean.py::TestPromptLoader::test_load_csv_prompts PASSED
test_open_ai_clean.py::TestPromptLoader::test_load_json_prompts PASSED
test_open_ai_clean.py::TestPromptLoader::test_pydantic_validation_success PASSED
test_open_ai_clean.py::TestPromptLoader::test_pydantic_type_coercion PASSED
...
========================= X passed in Y.YYs =========================
```

### Integration Tests

**Stateless Output (DOCX):**
- File contains 5 separate conversation records
- Each record has: System Instructions, User Prompt, Response, Token Usage
- No Conversation IDs shown

**Conversation Output (DOCX):**
- File contains 5 separate conversation records
- Each record includes a Conversation ID (conv_XXXX)
- Token usage tracked

**Token Limit Output (CSV):**
- Program stops after 1-2 prompts
- Log shows "Total token limit exceeded"
- CSV contains only partial results

**JSON/CSV Output:**
- Properly formatted JSON array or CSV rows
- All metadata preserved
- Conversation IDs included

## Troubleshooting

### Test Failures

**"Missing OPENAI_API_KEY"**
- Set environment variable: `$env:OPENAI_API_KEY = "sk-..."`

**"File not found"**
- Check file paths use forward slashes: `C:/Users/...`
- Verify test_output directory exists

**"ValidationError"**
- Check prompt file has all required columns
- Verify data types (temperature should be 0-2, etc.)

**"401 Unauthorized"**
- API key is invalid or expired
- Check key starts with `sk-`

**"429 Rate Limit"**
- Too many requests too quickly
- Wait a minute and try again
- Reduce number of prompts in test file

### Output Issues

**No Conversation ID in DOCX:**
- Check `if conversation_id:` condition
- Verify conversation was actually created
- Check logs for conversation creation

**Merged DOCX Files:**
- If running bulk prompts, system creates `MASTER_*.docx`
- Individual files also saved with numeric prefixes

**Empty Responses:**
- Check API key is valid
- Verify model name is correct (gpt-4o)
- Check max_tokens isn't too low

## Notes

- All test files use `gpt-4o` model by default
- Temperature values vary to test different ranges
- Token limits vary by test scenario
- Output directory `test_output/` must exist (or will be created)
- Test prompts use simple questions to minimize token usage and cost
- For existing conversation tests, you must manually insert a real conversation ID

## Creating Custom Tests

To create your own test scenarios:

1. **Copy an existing config file**
   ```python
   # test_configs/my_custom_config.py
   PROMPT_FILE_PATH = "path/to/my_prompts.csv"
   OUTPUT_FILE_PATH = "path/to/my_output.docx"
   TOKEN_LIMIT_OVERRIDE = True
   MAX_OVERALL_TOKEN_LIMIT = 50000
   ```

2. **Create a prompt CSV**
   - Copy header from existing CSV
   - Add your prompts
   - Set appropriate workflow flags

3. **Run your test**
   - Update `config/config.py` to use your files
   - Run `python open_ai_clean.py`
   - Check output

## Test Maintenance

When adding new features:

1. Add unit tests to `test_open_ai_clean.py`
2. Create new test config/prompt files if needed
3. Update this README with new test scenarios
4. Verify all existing tests still pass

## Links

- Main Code: `open_ai_clean.py`
- Prompt Loader: `prompt_loader.py`
- Config Manager: `config_manager.py`, `pydantic_config_loader.py`
- Production Config: `config/config.py`
- Production Prompts: `prompts/test_prompts.csv`
