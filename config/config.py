MODEL_NAME: str = "gpt-4o"
PROMPT_FILE_PATH: str = "C:/Users/debra/openai/prompts/test_prompts.csv"
OUTPUT_FILE_PATH: str = f"C:/Users/debra/openai/conversation_history/conversation_history_test.csv"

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
DO_SAMPLE: bool = True
EARLY_STOPPING: bool = True
NO_REPEAT_NGRAM_SIZE: int = 0
NUM_BEAMS: int = 1
PAST_PRESENT_SHARE_BUFFER: float = 0.0

STATELESS = True #If True, you choose not use the following options in Advanced Conversation Management section below

# Advanced Conversation Management
# You have a choice between: 
# 1) giving a self-built conversation history to the model with a file path 
# 2) using OPENAI's api to retrieve a conversation history to use as context
# 3) Not including a conversation history at all (Leave both as None)

#Self-Managed Conversation History Parameters
CONVERSATION_HISTORY_PATH: str = f"C:/Users/debra/openai/conversation_history/conversation_history_test.csv"  # Optional: Path to load existing conversation history
INCLUDE_CONVERSATION_HISTORY_IN_PROMPT = False #If true, must pass conversation id or self-managed conversation history

CONVERSATION_ID: str = ""
CREATE_CONVERSATION = False #you should not include a conversation_id (unnecessary )
APPEND_TO_CONVERSATION = False #if true, must include conversation_id and conversation_history_path  

# UPDATE CONVERSATION 
UPDATE_CONVERSATION = False  # If true, pass metadata to update an existing conversation and a conversation id 
METADATA = None 
TRUNCATE = True  # If true, will truncate metadata longer than the api limit

