# Test Configuration: Conversation Mode (New Responses API)
# This config tests the new API with conversation management

PROMPT_FILE_PATH: str = "C:/Users/debra/openai/test_prompts/test_prompts_new_conversation.csv"
OUTPUT_FILE_PATH: str = "C:/Users/debra/openai/test_output/conversation_output.docx"

# Token limits
TOKEN_LIMIT_OVERRIDE = True
MAX_OVERALL_TOKEN_LIMIT = 100000

# Note: API_KEY is read from environment variable OPENAI_API_KEY
