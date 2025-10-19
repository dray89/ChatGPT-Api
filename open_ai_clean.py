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
from docx import Document
from docx.shared import Pt, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
import os
import datetime

class BulkChatGPTLLM(ChatGPTLLM):
    def __init__(self, config_file_path: Union[str, bytes, os.PathLike]) -> None:
        super().__init__(config_file_path)
        self.prompts: List[dict] = self._load_prompt(self.config.PROMPT_FILE_PATH)
        self.number_of_prompts: int = len(self.prompts)
        self.responses: List[Optional[str]] = self.get_bulk_responses()

    def get_bulk_responses(self) -> List[Optional[str]]:
        responses = []
        for prompt in self.prompt:
            status = self.get_response(prompt)
            response = self.convert_response_to_text(status, self.conversation_manager.conversation_id)
            responses.append(response)

            if self.config.TOKEN_LIMIT_OVERRIDE:
                total_tokens = self.tracker.total_token_usage
                result = self.tracker._check_token_limit(total_tokens)
                if result:
                    self.logger.info("Total token limit exceeded. Ending program.")
                    break 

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
        
        self.client: OpenAI = APIManager(self.config.API_KEY).client
        self.tracker = TokenTracker(self.config.TOKEN_LIMIT)

        self.model_name: str = self.config.MODEL_NAME
        self.conversation_manager = Conversation(self.client, self.config)
        self.conversation_history = self.conversation_manager.conversation_history
        self.response_manager = ResponseManager(response_format=self.config.RESPONSE_FORMAT)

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

    def request_status(self):
        status = self.client.conversations.runs.retrieve(conversation_id, run.id)
        return status

    def get_response(self, prompt) -> Optional[str]:
        formatted_prompt = self._format_prompt(prompt)

        try:
            conversation = self.conversation_manager.conversation_state_decision()
            for message in formatted_prompt:
                self.create_conversation_item(conversation_id = conversation['id'], role= message["role"], content= message["content"], _type = "text")

            run =  self.client.conversations.runs.create(
                            conversation_id,
                            model=self.model_name,
                            temperature=self.config.TEMPERATURE,
                            top_p=self.config.TOP_P,
                            max_output_tokens=self.config.MAX_TOKENS,
                            seed=self.config.SEED,
                            stream=self.config.STREAM,
                            presence_penalty=self.config.PRESENCE_PENALTY, #encourages new topics
                            frequency_penalty=self.config.FREQUENCY_PENALTY, #reduces repetition
                            response_format=self.config.RESPONSE_FORMAT,
                        )
           

            status = self.request_status(conversation_id, run.id)
            return status 

        except Exception as e:
            self.logger.error(f"Error getting response from model: {e}")
            raise e

            

    def convert_response_to_text(self, status, conversation_id: str) -> str:
            if status:
                items = self.conversation_manager.conversation_items(conversation_id, order="desc", limit=1)
                response = items.data[0].content[0].text

                cleaned_response = self.clean_response(response)
                self.logger.info(f"[INFO] Received response from model: {cleaned_response}.")
                    
                token_usage = self.tracker._update_token_usage(response) #Update the class with token usage during the run, not just this response
                response_usage = self.tracker.get_response_usage(response) #Get token usage for this response only
                
                # Save conversation turn at the end
                #Record only the token usage for this response
                self.response_manager.save_response(prompt, self.cleaned_response, response_usage, self.config.OUTPUT_FILE_PATH)

                return cleaned_response


class ResponseManager:
    def __init__(self, response_format):
        self.logger = AsyncLogger(app_name = "ChatGPTLLM").logger
        self.response_format = response_format #change later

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

    def save_response(self, prompt: str, response: str, file_path: str) -> bool:
                    # --- SAVE FILE ---
        if file_path.endswith(".docx"):
            self.save_response_as_docx(prompt, response, tokens, file_path)
        elif file_path.endswith(".csv"):
            self.save_response_as_csv(prompt, response, tokens, file_path)
        elif file_path.endswith(".json"):
            self.save_response_as_json(prompt, response, tokens, file_path)
        else:
            ext = file_path.split(".")[-1]
            self.logger.critical(f"Unsupported file extension: .{ext}. Supported extensions are .docx, .csv, .json.")
            file_path[:-1] + f"_{self.timestamp}.docx"
            self.save_response_as_docx(prompt, response, tokens, file_path)

    def save_response_as_csv(self, prompt: str, response: str, tokens: dict, file_path: str) -> bool:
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

    def save_response_as_docx(self, prompt: str, response: str, tokens: dict, file_path: str) -> bool:
        """
        Saves a formatted Word document of the AI conversation turn, including:
            - System message
            - Prompt
            - Response
            - Token usage (prompt, completion, total)
        with clear headers and nice layout.
        """
        try:
            if not os.path.isfile(file_path):
                return False

            elif os.path.exists(file_path):
                file_path = file_path.replace(".docx", f"_{self.timestamp}.docx")

            os.makedirs(os.path.dirname(file_path), exist_ok=True)

            # Create document
            doc = Document()

            # --- HEADER ---
            title = doc.add_heading("AI Conversation Record", level=1)
            title.alignment = WD_ALIGN_PARAGRAPH.CENTER
            doc.add_paragraph(self.timestamp.strftime("%B %d, %Y %I:%M %p")).alignment = WD_ALIGN_PARAGRAPH.CENTER
            doc.add_paragraph().add_run().add_break()  # spacer

            # --- SYSTEM MESSAGE ---

            system_msgs = msg.get("content") for msg in prompt if msg.get("role") == "system"
            if system_msgs:
                doc.add_heading("System Message", level=2)
                doc.add_paragraph(system_msgs[-1].get("content", ""), style="Normal")

            # --- USER PROMPT ---
            user_prompt = msg.get("content") for msg in prompt if msg.get("role") == "user"
            doc.add_heading("User Prompt", level=2)
            doc.add_paragraph(user_prompt, style="Normal")

            # --- RESPONSE ---
            doc.add_heading("Assistant Response", level=2)
            response_paragraph = doc.add_paragraph(response, style="Normal")
            response_paragraph.paragraph_format.space_after = Pt(10)

            # --- TOKEN USAGE ---
            doc.add_heading("Token Usage", level=2)
            table = doc.add_table(rows=2, cols=3)
            hdr_cells = table.rows[0].cells
            hdr_cells[0].text = "Prompt Tokens"
            hdr_cells[1].text = "Completion Tokens"
            hdr_cells[2].text = "Total Tokens"

            val_cells = table.rows[1].cells
            val_cells[0].text = str(tokens["prompt_tokens"])
            val_cells[1].text = str(tokens["completion_tokens"])
            val_cells[2].text = str(tokens["total_tokens"])

            # Adjust table formatting
            for row in table.rows:
                for cell in row.cells:
                    for paragraph in cell.paragraphs:
                        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER

            doc.save(file_path)
            self.logger.info(f"[INFO] Saved formatted Word document to {file_path}.")
            return True

        except Exception as e:
            self.logger.critical(f"Error saving Word document: {e}")
            return False

    def save_response_as_json(self, prompt: str, response: str, tokens: dict, file_path: str) -> bool:
        try:
            if not os.path.isfile(file_path):
                os.makedirs(os.path.dirname(file_path), exist_ok=True)

            conversation_turn = {
                "conversation_id": self.conversation_manager.conversation_id,
                "prompt": prompt,
                "response": response,
                "tokens": tokens
            }
            if os.path.exists(file_path):
                with open(file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
            else:
                data = []
            data.append(conversation_turn)
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4)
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
        self.stateless = self.config.STATELESS
        self.create_conversation = self.config.CREATE_CONVERSATION
        self.use_existing_conversation = self.config.USE_EXISTING_CONVERSATION
        self.file_path = self.config.CONVERSATION_HISTORY_PATH
        self.conversation_id = self.config.CONVERSATION_ID
        self.conversation_history = self.get_conversation(self.conversation_id)

    def conversation_state_decision(self):
        '''
        If a conversation_id exists → load it.

        If not, and “track_conversation” is true → create a new one.

        If stateless → skip all conversation creation.
        '''
        conversation = None

        if self.stateless:
            self.logger.info("Stateless mode enabled. Skipping conversation management.")

        elif self.conversation_id and self.use_existing_conversation:
            conversation = self.get_conversation(self.conversation_id)
            self.logger.info(f"Loaded existing conversation with ID: {self.conversation_id}")

        elif self.create_conversation:
            conversation = self.create_conversation()
            self.logger.info(f"Created new conversation with ID: {conversation['id']}")
            self.conversation_id = conversation['id']

        return conversation 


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

    def create_conversation_item(self, conversation_id: str, role: str, content: str, type_: str):
        '''
        Args:
        conversation_id (str): The ID of the conversation to add an item to.
        role (string, required): The role of the message input. One of user, assistant, system, or developer.
        content (string, required): The content of the message input.
        type_ (string, required): The type of the message input. One of text, image, or audio.
   
 
        self.client.conversations.items.create(conversation_id, item)
                                    file_search_call.results: Search results of the file search tool call.
                                    message.input_image.image_url: Image urls from the input message.
                                    message.output_text.logprobs: Logprobs with assistant messages.
                                    reasoning.encrypted_content: Encrypted version of reasoning tokens.


        '''
 
        if type_.lower() == "text":
            content = [{"type": type_, "text": content}]
        elif type_.lower() == "image":
            content = [{"type": type_, "image_url": "<url>"}]
        elif type_.lower() == "audio":
            content = [{"type": type_, "audio_url": "<url>"}]
        else:
            content = [{"type": "text", "text": input_}]

        items = self.client.conversations.items.create(
          
          conversation_id,
          items=[
            {
              "type": "message",
              "role": role,
              "content": content, 
            }
          ],
          include=["web_search_call.action.sources"]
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