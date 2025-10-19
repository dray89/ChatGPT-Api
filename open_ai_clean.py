import json
import os
import re
import csv
import sys
from datetime import datetime
from pathlib import Path
from typing import Union, List, Dict, Optional
from pydantic_config_loader import LoadConfig
from openai import OpenAI 
from prompt_loader import PromptLoader
from async_logger import AsyncLogger
from copy import deepcopy
import utilities

class BulkChatGPTLLM(ChatGPTLLM):
    def __init__(self, config_file_path: Union[str, bytes, os.PathLike]) -> None:
        super().__init__(config_file_path)
        self.number_of_prompts: int = len(self.prompt)
        self.responses: List[Optional[str]] = self.get_bulk_responses()

    def get_bulk_responses(self) -> List[Optional[str]]:
        responses = []
        for prompt in self.prompt:
            response = self.get_response(prompt)
            responses.append(response)
        return responses

class APIManager:
    def __init__(self, api_key):
        self.logger = AsyncLogger(app_name = "ChatGPTLLM").logger
        self.api_key: str = api_key
        self.client: OpenAi = self.instantiate_gpt(self.api_key.get_secret_value())

    def instantiate_gpt(self, api_key: str) -> OpenAI:
        """Create OpenAI client instance."""
        try:
            client = OpenAI(api_key=api_key)
            self.logger.info("[INFO] Instantiated GPT client.")
        except Exception as e:
            self.logger.critical(f"Error instantiating GPT client: {e}")
        return client

class ChatGPTLLM:
    def __init__(self, config_file_path: Union[str, bytes, os.PathLike]) -> None:
        """Initialize ChatGPT LLM client with configuration."""
        self.logger = AsyncLogger(app_name = "ChatGPTLLM").logger
        
        self.timestamp: str = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

        self.config_file_path: Union[str, bytes, os.PathLike] = config_file_path
        self.config = self._load_config(config_file_path)

        self.tracker = TokenTracker(self.config.TOKEN_LIMIT)
        self.model_name: str = self.config.MODEL_NAME
        self.prompt: List[Dict[str, str]] = self._load_prompt(self.config.PROMPT_FILE_PATH)

        self.client: OpenAI = APIManager(self.config.API_KEY).client
        self.conversation_manager = Conversation(self.client, self.config)
        self.conversation_history = self.conversation_manager.conversation_history

        self.response: Optional[str] = self.get_response()
       

    def _load_config(self, config_file_path: Union[str, bytes, os.PathLike]):
        try:

            config = LoadConfig(config_file_path).config
            self.logger.info(f"[INFO] Loaded configuration from {config_file_path}.")
        except FileNotFoundError:
            self.logger.critical(f"Configuration file not found: {config_file_path}")
            sys.exit(1)
        except Exception as e:
            self.logger.critical(f"Error loading configuration: {e}")
            sys.exit(1)
        return config

    def _load_prompt(self, prompt_file_path: Union[str, bytes, os.PathLike]):

        prompt = PromptLoader(prompt_file_path).prompt_dict
        self.logger.info(f"[INFO] Loaded prompt from {prompt_file_path}.")
        return prompt

    def _format_prompt(self, prompt: dict) -> List[Dict[str, str]]:
        try:
            input_message=[
                    {
                        "role": "system",
                        "content": prompt.get("system_instructions", "")
                    },
                    {
                        "role": "user",
                        "content": prompt.get("prompt", "")
                    }
                ]
        except Exception as e:
            self.logger.error(f"Error formatting prompt: {e}")
            input_message = []

        return input_message

    def get_response(self) -> Optional[str]:
       
    
            formatted_prompt = self._format_prompt(prompt)
        
            if self.config.INCLUDE_CONVERSATION_HISTORY_IN_PROMPT:
                temp_p = deepcopy(self.conversation_history)
                temp_p.append(formatted_prompt)
                message = temp_p
            else:
                message = formatted_prompt 

            kwargs = { "model":self.model_name,
                        "messages":message,
                        "max_tokens":self.config.MAX_TOKENS,
                        "temperature":self.config.TEMPERATURE,
                        "top_p":self.config.TOP_P,
                        "seed":self.config.SEED,
                        "stream":self.config.STREAM,
                        "presence_penalty": self.config.PRESENCE_PENALTY, #Encourages new topics
                        "frequency_penalty": self.config.FREQUENCY_PENALTY, #Reduces repetition
                        "response_format": self.config.RESPONSE_FORMAT }
            try:
                response = self.client.chat.completions.create(**kwargs)
                token_usage = tracker._update_token_usage(response)

                response = response.choices[0].message.content
                if response:
                    cleaned_response = self.clean_response(response)
                    self.logger.info(f"[INFO] Received response from model: {cleaned_response}.")

                formatted_prompt.extend([{"role": "assistant", "content": cleaned_response}])

                self.conversation_history.append(formatted_prompt)
                    
                formatted_prompt.append(self.tracker.get_response_usage(response))
                
                # Save conversation turn at the end
                self.save_response(formatted_prompt, self.config.OUTPUT_FILE_PATH)

                if self.config.TOKEN_LIMIT_OVERRIDE:
                    total_tokens = tracker.total_token_usage
                    result = tracker._check_token_limit(total_tokens)
                    if result:
                        break

            except Exception as e:
                self.logger.error(f"Error getting response from model: {e}")
                raise e

        return cleaned_response



    def clean_json(self, response: str) -> str:
        # Remove literal \n characters (but keep actual newlines)
        cleaned = re.sub(r'\\n', '', response)

        # Remove extra whitespace between JSON elements
        cleaned = re.sub(r'\n\s+', ' ', cleaned)
    
        # Clean up multiple spaces
        cleaned = re.sub(r'\s+', ' ', cleaned)
    
        # Remove leading/trailing whitespace
        cleaned = cleaned.strip()

        cleaned = json.loads(cleaned)  # Validate JSON format
        return cleaned

    def clean_text(self, response: str) -> str:
        try:
            # Remove leading/trailing whitespace
            cleaned = response.strip()
            # Replace multiple spaces with a single space
            cleaned = re.sub(r'\s+', ' ', cleaned)
        except Exception as e:
            self.logger.error(f"Error cleaning text response: {e}")
            cleaned = response

        return cleaned

    def clean_response(self, response: str) -> str:
        response_format = "text" #change later
        if response_format == "json":
            return self.clean_json(response)
        elif response_format == "text":
            return self.clean_text(response)

    def save_response(self, conversation_turn: List[Dict[str]], file_path: str) -> bool:
        try:

            if not os.path.isfile(file_path):
                os.makedirs(os.path.dirname(file_path), exist_ok=True)

            fieldnames = ["role", "content", "prompt_tokens", "completion_tokens", "total_tokens"]

            with open(file_path, "a", newline="") as csvfile:
                # Create a DictWriter object
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

                if csvfile.tell() == 0:
                    # Write the header row
                    writer.writeheader()

                for message in conversation_turn:
                    writer.writerow(message)

            self.logger.info(f"[INFO] Saved conversation history to {file_path}.")
            return True

        except Exception as e:
            self.logger.critical(f"Error saving conversation history: {e}")
            return False

class TokenTracker:
    def __init__(self, token_limit):
        self.logger = AsyncLogger(app_name = "ChatGPTLLM").logger
        self.token_limit = token_limit
        self.token_tracker = []

    def get_response_usage(self, response):
        prompt_tokens = response.usage.prompt_tokens
        completion_tokens = response.usage.completion_tokens
        total_tokens = response.usage.total_tokens
        return {
            'prompt_tokens': prompt_tokens,
            'completion_tokens': completion_tokens,
            'total_tokens': total_tokens
        }

    def _update_token_usage(self, response):
        token_usage = self.get_response_usage(response)
        self.token_tracker.append(token_usage)
        return token_usage

    def _check_token_limit(self, total_tokens: int):
        if total_tokens >= self.token_limit:
            return True
        else:
            self.logger.info("Run has gone over the token limit across all bulk turns. Ending the program.")
            return False

    @property
    def total_token_usage(self):
        total_tokens = 0
        for turn in self.token_tracker:
            total_tokens += turn['total_tokens']
        return total_tokens

class Conversation(ConversationManager):
    def __init__(self, client, config):
        super().__init__(client, config.CONVERSATION_ID)
        self.config = config
        self.create_conversation = self.config.CREATE_CONVERSATION
        self.append_to_conversation = self.config.APPEND_TO_CONVERSATION
        self.file_path = self.config.CONVERSATION_HISTORY_PATH
        self.conversation_id = self.config.CONVERSATION_ID
        self.conversation_history = self.get_conversation(self.conversation_id) or self.load_conversation_history(file_path)

    def conversation_state_decision(self):
        '''
        If a conversation_id exists ? load it.

        If not, and “track_conversation” is true ? create a new one.

        If stateless ? skip all conversation creation.
        '''
        conversation = None
        fabricated_history = []

        if self.conversation_id:
            conversation = self.get_conversation(self.conversation_id)
        
        if self.file_path:
            fabricated_history = self.load_conversation_history(self.file_path)
        
        if append_to_conversation:
            self._append_to_conversation_workflow()
        if create_conversation:
            self._create_conversation_workflow()
        
        return conversation 

    def _append_to_conversation_workflow(self, conversation, fabricated_history):
        if conversation and fabricated_history:
            conversation = self.update_conversation(self.conversation_id, self.config.METADATA, self.config.TRUNCATE)
            return conversation

    def _create_conversation_workflow(self):
        conversation = self.create_conversation()
        if fabricated_history:
            self._append_to_conversation_workflow(conversation, fabricated_history)
        return conversation

    def load_external_conversation_history(self, file_path: Optional[str] = None) -> List[Dict[str, str]]:
        """
        Loads an external conversation history file (e.g., CSV or log export) and returns
        it as a list of message dictionaries. This allows users to import a preexisting or
        simulated conversation context into the chat workflow.

        Args:
            file_path (Optional[str]): Path to the conversation history file.
                If None or invalid, an empty list is returned.

        Returns:
            List[Dict[str, str]]: A list of message dictionaries representing the conversation
                history. Each dictionary typically contains keys such as:
                    - "role": The role of the message sender ("user", "assistant", "system").
                    - "content": The text content of the message.

        Notes:
            - This function is useful for seeding fake or previously recorded conversations
              into a new or existing session, allowing for context simulation or testing.
            - Currently expects a CSV file with column headers matching the message keys.
            - Handles missing or unreadable files gracefully and logs critical errors.
            - Does not automatically inject the loaded messages into a conversation; this
              should be done separately (e.g., via `create_conversation_item`).

        Example:
            history = manager.load_external_conversation_history("sample_conversation.csv")
            for msg in history:
                manager.create_conversation_item(conv_id, msg["content"], "text", msg["role"])
        """

        conversation_history = []

        if not file_path:
            return conversation_history 

        try:
            if not os.path.isfile(file_path):
                return conversation_history

            file_path_suffix = Path(file_path).suffix
            elif file_path_suffix == ".csv":
                conversation_history =  self._load_csv(file_path)
            elif file_path_suffix == ".json":
                conversation_history = self._load_json(file_path)

        if conversation_history:
            self.logger.info(f"[INFO] Loaded conversation history from {file_path}.")

        except FileNotFoundError:
            self.logger.critical(f"Conversation history file not found: {file_path}")

        except Exception as e:
            self.logger.critical(f"Error reading conversation history: {e}")

        return conversation_history

    def _load_json(self, file_path):
        try:
            conversation_history = utilities.load_json(file_path)
        except Exception as e:
            self.logger.error(f"failed to load json with error {e}")
        return conversation_history 

    def _load_csv(self, file_path):
        try:
            conversation_history = list(utilities.load_csv(file_path))
        except Exception as e:
            self.logger.error(f"failed to load csv with error {e}")
        return conversation_history

class ConversationManager:
    def __init__(self, client, conversation_id: Optional[str] = None):
        self.logger = AsyncLogger(app_name = "ChatGPTLLM").logger
        self.conversation_id = conversation_id
        self.client = client

    def create_conversation(self, metadata: dict, items: dict):
        conversation = self.client.conversations.create(
                          metadata=metadata,
                          items=items
                        )
        return conversation

    def get_conversation(self, conversation_id: Optional[str] = None):
        if not conversation_id:
            return None 

        conversation = self.client.conversations.retrieve(conversation_id)
        return conversation

    def _check_metadata_length(self, truncate: bool, metadata: dict) -> bool:
        if len(metadata) > 16:
            if not truncate:
                self.logger.error("Cannot update conversation. Metadata exceeds maximum of 16 key-value pairs. Set truncate = True or alter metadata.")
                return False

            metadata =  {k: v for i, (k, v) in enumerate(metadata.items()) if i < 16}

        for key, value in metadata.items():
            if len(key) > 64:
                if not truncate:
                    self.logger.error(f"Cannot update conversation. Key '{key}' exceeds maximum length of 64. Set truncate = True or alter metadata.")
                    return False

                metadata = {k[:64]: v for k, v in metadata.items()}

            if len(value) > 512:
                if not truncate:
                    self.logger.error(f"Cannot update conversation. Value for key '{key}' exceeds maximum length of 512. Set truncate = True or alter metadata.")
                    return False

                metadata[key] = value[:512]

        return metadata

    def update_conversation(self, conversation_id: str, metadata: dict, truncate: bool = True):
        '''
        Args:
                conversation_id (str): The ID of the conversation to update.
                metadata (dict): A dictionary containing metadata to update the conversation with.
                Set of 16 key-value pairs that can be attached to an object. This can be useful for storing additional information about the object in a structured format, and querying for objects via API or the dashboard.
                Keys are strings with a maximum length of 64 characters. Values are strings with a maximum length of 512 characters.
                truncate (bool, optional): Whether to truncate the metadata if it exceeds the maximum allowed size. Default is True.
        '''
        metadata = self._check_metadata_length(truncate, metadata)
        if not metadata:
            return False
        
        conversation = self.client.conversations.update(
                          conversation_id,
                          metadata=metadata
                        )
        return conversation

    def delete_conversation(self, conversation_id: str):
        self.client.conversations.delete(conversation_id)
        return True

    def conversation_items(self, conversation_id: str, limit: int = 20, after: Optional[str] = None, 
                                 include: Optional[list] = None, order: Optional[str] = None):
        '''
        Args:
        conversation_id (str): The ID of the conversation to retrieve items from.
        limit (int, optional): A limit on the number of objects to be returned. Limit can range between 1 and 100, and the default is 20.
        after (str, optional): An item ID to list items after, used in pagination.
        include (list, optional): List of item types to include. Possible values are:
                                    web_search_call.action.sources: Sources of the web search tool call.
                                    code_interpreter_call.outputs: Outputs of python code execution 
                                    computer_call_output.output.image_url: Image urls from the computer call output.
                                    file_search_call.results: Search results of the file search tool call.
                                    message.input_image.image_url: Image urls from the input message.
                                    message.output_text.logprobs: Logprobs with assistant messages.
                                    reasoning.encrypted_content: Encrypted version of reasoning tokens.
        order (str, optional): Order of items. Possible values are 'asc' or 'desc'. Default is 'desc'.
        '''
        items = self.client.conversations.items.list(conversation_id, limit=limit, after=after, include=include, order=order)
        return items

    def create_conversation_item(self, conversation_id: str, input_: object, type_: str, role: str, include: str = None, ):
        '''
        Args:
        conversation_id (str): The ID of the conversation to add an item to.
        input_ (object): An input to the model.
        type_ (string, required): The type of the message input. One of text, image, or audio.
        role (string, required): The role of the message input. One of user, assistant, system, or developer.
        include (str, optional):  List of item types to include. Possible values are:
                                    web_search_call.action.sources: Sources of the web search tool call.
                                    code_interpreter_call.outputs: Outputs of python code execution 
                                    computer_call_output.output.image_url: Image urls from the computer call output.
                                    file_search_call.results: Search results of the file search tool call.
                                    message.input_image.image_url: Image urls from the input message.
                                    message.output_text.logprobs: Logprobs with assistant messages.
                                    reasoning.encrypted_content: Encrypted version of reasoning tokens.



        '''
        if type_.lower() == "text":
            content = [{"type": type_, "text": input_}]
        elif type_.lower() == "image":
            content =[{"type": "image", "image_url": "<url>"}]        
        elif type_.lower() == "audio":
            content = [{"type": "audio", "audio_url": "<url>"}]

        items = self.client.conversations.items.create(
          
          conversation_id,
          items=[
            {
              "type": "message",
              "role": role,
              "content": content, 
            }
          ],
        )
      return items

    def retrieve_item(self, conversation_id:str, item_id:str):
        item = client.conversations.items.retrieve(conversation_id, item_id)
        return item

    def delete_item(self, conversation_id, item_id):
        conversation = client.conversations.items.delete(conversation_id, item_id)
        return conversation 


def main():
    
    '''
    models = [
    "gpt-4o",                   # Latest GPT-4 Omni
    "gpt-4o-mini",              # Smaller GPT-4 Omni
    "gpt-4-turbo",              # GPT-4 Turbo
    "gpt-4-turbo-preview",      # GPT-4 Turbo Preview
    "gpt-4-1106-preview",       # GPT-4 Turbo (November 2023)
    "gpt-4-0125-preview",       # GPT-4 Turbo (January 2024)
    "gpt-4",                    # Original GPT-4
    "gpt-4-0613",              # GPT-4 (June 2023)
   "gpt-3.5-turbo",           # Latest GPT-3.5 Turbo
   "gpt-3.5-turbo-1106",      # GPT-3.5 Turbo (November 2023)
   "gpt-3.5-turbo-0125"       # GPT-3.5 Turbo (January 2024)

]
    '''

    directory = Path(__file__).parent
    config_file_path = os.path.join(directory, "config/config.py")
    ChatGPT = ChatGPTLLM(config_file_path=config_file_path)


if __name__ == "__main__":
    main()