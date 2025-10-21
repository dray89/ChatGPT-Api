# Test Configuration: Existing Conversation Mode
# This config tests continuing an existing conversation

PROMPT_FILE_PATH: str = "C:/Users/debra/openai/test_prompts/test_prompts_existing_conversation.csv"
OUTPUT_FILE_PATH: str = "C:/Users/debra/openai/test_output/existing_conversation_output.docx"

# Token limits
TOKEN_LIMIT_OVERRIDE = False  # No token limit for this test
MAX_OVERALL_TOKEN_LIMIT = 100000

# Note: API_KEY is read from environment variable OPENAI_API_KEY
# Note: You must set the CONVERSATION_ID in the CSV file to an existing conversation ID
