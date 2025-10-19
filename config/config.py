# Easy Python Config File for ChatGPT LLM Application

MODEL_NAME: str = "gpt-4o"

#Use forward slashes instead of backward slashes in file paths
PROMPT_FILE_PATH: str = "C:/Users/debra/openai/prompts/test_prompts.csv"
OUTPUT_FILE_PATH: str = f"C:/Users/debra/openai/conversation_history/conversation_history_test.csv"
RESPONSE_FORMAT = "text"

# Conversation Management
STATELESS = False #If True, you choose not use the following options in Conversation Management section below (They should be False)
CONVERSATION_ID: str = ""
CREATE_CONVERSATION = True #you should not include a conversation_id (unnecessary )
USE_EXISTING_CONVERSATION = False #if true, must include conversation_id and conversation_history_path  

# Put in your own model parameters here
TEMPERATURE: float = 0.7
TOP_P: float = 1.0
MIN_LENGTH: int = 0
MAX_TOKENS: int = 4096
MAX_LENGTH: int = 4096

# Consistency in results
SEED: int = 42

# Streaming 
STREAM: bool = False

#End Program at Total Tokens
TOKEN_LIMIT_OVERRIDE = True
TOKEN_LIMIT = 40000 

# Advanced Parameters
REPETITION_PENALTY: float = 1.0
FREQUENCY_PENALTY = None
PRESENCE_PENALTY = None
DO_SAMPLE: bool = True
EARLY_STOPPING: bool = True
NO_REPEAT_NGRAM_SIZE: int = 0
NUM_BEAMS: int = 1
PAST_PRESENT_SHARE_BUFFER: float = 0.0


