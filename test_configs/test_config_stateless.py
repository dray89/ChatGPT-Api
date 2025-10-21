# Test Configuration: Stateless Mode (Old Chat Completions API)
# This config tests the old API without conversation management

PROMPT_FILE_PATH: str = "C:/Users/debra/openai/test_prompts/test_prompts_stateless.csv"
OUTPUT_FILE_PATH: str = "C:/Users/debra/openai/test_output/stateless_output.docx"

# Token limits
TOKEN_LIMIT_OVERRIDE = True
MAX_OVERALL_TOKEN_LIMIT = 50000

# Note: API_KEY is read from environment variable OPENAI_API_KEY
# Set it with: $env:OPENAI_API_KEY = "your-key-here" (PowerShell)
