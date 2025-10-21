# Test Configuration: Token Limit Testing
# This config tests token limit enforcement with a very low limit

PROMPT_FILE_PATH: str = "C:/Users/debra/openai/test_prompts/test_prompts_token_limit.csv"
OUTPUT_FILE_PATH: str = "C:/Users/debra/openai/test_output/token_limit_output.csv"

# Very low token limit to test enforcement
TOKEN_LIMIT_OVERRIDE = True
MAX_OVERALL_TOKEN_LIMIT = 100  # Intentionally low to trigger limit

# Note: API_KEY is read from environment variable OPENAI_API_KEY
