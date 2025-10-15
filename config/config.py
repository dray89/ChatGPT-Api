MODEL_NAME: str = "gpt-4o"
PROMPT_FILE_PATH: str = "C:/Users/debra/openai/prompts/test_prompts.csv"
OUTPUT_FILE_PATH: str = f"C:/Users/debra/openai/conversation_history/conversation_history_test.csv"
CONVERSATION_HISTORY_PATH: str = None  # Optional: Path to load existing conversation history

# Put in your own model parameters here
TEMPERATURE: float = 0.7
TOP_P: float = 1.0
REPETITION_PENALTY: float = 1.0
DO_SAMPLE: bool = True
EARLY_STOPPING: bool = True
NO_REPEAT_NGRAM_SIZE: int = 0
NUM_BEAMS: int = 1
PAST_PRESENT_SHARE_BUFFER: float = 0.0
MIN_LENGTH: int = 0
MAX_TOKENS: int = 4096
MAX_LENGTH: int = 4096
SEED: int = 42

# Optional prompt enhancements
PERSPECTIVE: str = "professional, expert, experienced, knowledgeable, skilled, proficient, adept, capable, qualified, competent"
STYLE: str = "engaging, informative, clear, concise, persuasive, compelling, captivating, interesting, dynamic, lively"
TONE: str = "friendly, conversational, approachable, warm, welcoming, personable, relatable, casual, informal, relaxed"
CONSTRAINT: str = "specific, measurable, achievable, relevant, time-bound, realistic, practical, feasible, attainable, actionable"
