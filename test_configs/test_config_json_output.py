# Test Configuration: JSON Output Format
# This config tests JSON output file format

PROMPT_FILE_PATH: str = "C:/Users/debra/openai/test_prompts/test_prompts_mixed.csv"
OUTPUT_FILE_PATH: str = "C:/Users/debra/openai/test_output/output.json"

# Token limits
TOKEN_LIMIT_OVERRIDE = True
MAX_OVERALL_TOKEN_LIMIT = 100000

# Note: API_KEY is read from environment variable OPENAI_API_KEY
