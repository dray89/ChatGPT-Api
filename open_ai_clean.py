import json
import os
import re
import csv
import sys
from datetime import datetime
from pathlib import Path
from typing import Union, List, Dict, Optional, Any
from pydantic_config_loader import LoadConfig
from openai import OpenAI 
from prompt_loader import PromptLoader
from async_logger import AsyncLogger
from copy import deepcopy
import utilities
from docx import Document
from docx.shared import Pt, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH


class APIManager:
    """Manages OpenAI API client instantiation and configuration."""

    def __init__(self, api_key) -> None:
        """
        Initialize API manager with API key.

        Args:
            api_key: Pydantic SecretStr containing the OpenAI API key
        """
        self.logger = AsyncLogger(app_name = "ChatGPTLLM").logger
        self.api_key: str = api_key
        self.client: OpenAI = self.instantiate_gpt(self.api_key.get_secret_value())
        self.conversations_api : Optional[object] = self.conversations_api()

    def conversations_api(self) -> object:
        """
        Access the conversations API endpoint.
        Returns:
            Conversations API object
        """
        if not hasattr(self.client, "conversations"):
            return self.client.beta.conversations
        else:
            return self.client.conversations

    def instantiate_gpt(self, api_key: str) -> OpenAI:
        """Create OpenAI client instance."""
        try:
            client = OpenAI(api_key=api_key)
            self.logger.info("[INFO] Instantiated GPT client.")
            return client
        except Exception as e:
            self.logger.critical(f"[APIManager.instantiate_gpt] Failed to create OpenAI client | Error: {e} | Action: Verify API key is valid and network connection is active")
            raise

class ChatGPTLLM:
    def __init__(self, config_file_path: Union[str, bytes, os.PathLike]) -> None:
        """Initialize ChatGPT LLM client with configuration."""
        self.logger = AsyncLogger(app_name = "ChatGPTLLM").logger
        self.timestamp: str = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

        self.config_file_path: Union[str, bytes, os.PathLike] = config_file_path
        self.config = self._load_config(config_file_path)
        self.api_manager = APIManager(self.config.API_KEY)
        self.client: OpenAI = self.api_manager.client
        self.tracker = TokenTracker(self.config.MAX_OVERALL_TOKEN_LIMIT)

        self.response_manager = None
        self.conversation_manager = None

    def _load_config(self, config_file_path: Union[str, bytes, os.PathLike]) -> object:
        """
        Load configuration from file.

        Args:
            config_file_path: Path to configuration file

        Returns:
            Loaded configuration object

        Raises:
            FileNotFoundError: If configuration file not found
            ValidationError: If configuration validation fails
            Exception: If other errors occur during loading
        """
        try:
            config = LoadConfig(config_file_path).config
            self.logger.info(f"[INFO] Loaded configuration from {config_file_path}.")
        except FileNotFoundError as e:
            self.logger.critical(f"[ChatGPTLLM._load_config] Configuration file not found | Path: {config_file_path} | Action: Verify file path exists and is accessible")
            raise
        except Exception:
            # Detailed validation errors already logged by LoadConfig
            raise
        return config

    def _load_prompt(self, prompt_file_path: Union[str, bytes, os.PathLike]) -> List[Dict[str, str]]:
        """
        Load prompts from file.

        Args:
            prompt_file_path: Path to prompt file (CSV or JSON)

        Returns:
            List of prompt dictionaries
        """
        prompt = PromptLoader(prompt_file_path).prompt_dict
        self.logger.info(f"[INFO] Loaded prompt from {prompt_file_path}.")
        return prompt


    def _format_prompt(self, prompt: dict) -> List[Dict[str, str]]:
        try:
            if prompt.get("STATELESS"):
                return self.old_api_format_prompt(prompt)
            else:
                return self.new_api_format_prompt(prompt)
        except Exception as e:
            self.logger.error(f"[ChatGPTLLM._format_prompt] Failed to format prompt message | Error: {e} | Action: Verify prompt is a valid dictionary")
            return str(prompt)

    def new_api_format_prompt(self, prompt: dict, type_: Optional[str] = "text") -> Dict[str, Any]:
        '''
        Format prompt for new OpenAI Conversation/Responses API.

        Supported type values: 'code_interpreter_call', 'computer_call',
        'computer_call_output', 'file_search_call', 'function_call',
        'function_call_output', 'image_generation_call', 'item_reference',
        'local_shell_call', 'local_shell_call_output', 'message',
        'reasoning', and 'web_search_call'.

        Args:
            prompt: Validated prompt dictionary
            type_: Content type (default: "text")

        Returns:
            Formatted message dictionary for new API

        Raises:
            ValueError: If unsupported content type provided
        '''
        if not isinstance(type_, str):
            raise TypeError(f"type_ must be string, got {type(type_).__name__}")

        type_lower = type_.lower()

        if "text" in type_lower:
            content = [{"type": "input_text", "text": prompt.get("PROMPT", "")}]
        else:
            raise ValueError(
                f"Unsupported content type: '{type_}'. "
                f"Only 'text' is currently implemented. "
                f"To add support for {type_}, extend this method."
            )

        input_message = {
            "instructions": prompt.get("SYSTEM_INSTRUCTIONS", ""),
            "input": [
                {
                    "type": "message",
                    "role": "user",
                    "content": content
                }
            ]
        }
        return input_message

    def old_api_format_prompt(self, prompt: dict) -> List[Dict[str, str]]:
        """
        Format prompt dictionary into OpenAI message format.

        Args:
            prompt: Dictionary containing 'system_instructions' and 'prompt' keys

        Returns:
            List of message dictionaries with 'role' and 'content' keys
        """

        input_message=[
                    {
                        "role": "system",
                        "content": prompt.get("SYSTEM_INSTRUCTIONS", "")
                    },
                    {
                        "role": "user",
                        "content": prompt.get("PROMPT", "")
                    }
                ]

        return input_message

    def get_response(self, prompt: Dict[str, str]) -> Optional[object]:
        """
        Get response from ChatGPT model.

        Args:
            prompt: Dictionary containing 'system_instructions' and 'prompt' keys

        Returns:
            Response object from OpenAI API (either completion or run status)

        Raises:
            Exception: If API call fails


        """
        model_name = prompt.get("MODEL_NAME")
        formatted_prompt = self._format_prompt(prompt)

        try:
            self.conversation_manager = Conversation(self.api_manager.conversations_api, prompt)
            self.response_manager = ResponseManager(prompt, self.api_manager.client)
            conversation = self.conversation_manager.conversation_state_decision()
            if not conversation:
                return self.response_manager.get_old_api_response(model_name, formatted_prompt)

            #for message in formatted_prompt:
                #self.conversation_manager.create_conversation_item(conversation_id = conversation.id, role= message.get("role"), content= message.get("content"), type_ = "text")

            run = self.response_manager.get_new_api_response(formatted_prompt, model_name, conversation.id)

            status = self.response_manager.get_response_object(run.id)
            return status 

        except Exception as e:
            self.logger.error(f"[ChatGPTLLM.get_response] Failed to get response from OpenAI API | Error: {e} | Action: Check API key, model name, and network connection")
            raise e


    def convert_response_to_text(self, prompt: Dict[str, str], status: object, output_file_path: Union[str, bytes, os.PathLike], conversation_id: Optional[str] = None) -> str:
        """
        Convert API response to text and save to file.

        Args:
            prompt: Original prompt dictionary
            status: Response object from OpenAI API
            conversation_id: Optional conversation ID if using conversation API

        Returns:
            Cleaned response text
        """
        if not conversation_id:
            response = status.choices[0].message.content
            cleaned_response = self.response_manager.clean_response(response)
            response_usage = self.tracker._update_token_usage(status, api="old") #Update the class with token usage during the run, not just this response
 
            
        elif conversation_id:
            if status.status != "completed":
                self.logger.error(f"[ChatGPTLLM.convert_response_to_text] No status returned from conversation API | Conversation ID: {conversation_id} | Action: Check if conversation run completed successfully")
                return ""

            items = self.conversation_manager.conversation_items(conversation_id, order="desc", limit=1)
            response = items.data[0].content[0].text

            cleaned_response = self.response_manager.clean_response(response)
            self.logger.info(f"[INFO] Received response from model: {cleaned_response}.")
                    
            response_usage = self.tracker._update_token_usage(status, api="new") #Update the class with token usage during the run, not just this response
                
            # Save conversation turn at the end
            #Record only the token usage for this response
        
        self.response_manager.save_response(prompt, cleaned_response, response_usage,  conversation_id, output_file_path)

        return cleaned_response

class BulkChatGPTLLM(ChatGPTLLM):
    """
    ChatGPT LLM client for processing multiple prompts in bulk.

    Extends ChatGPTLLM to handle multiple prompts from a file,
    with token limit tracking across all responses.
    """

    def __init__(self, config_file_path: Union[str, bytes, os.PathLike]) -> None:
        """
        Initialize bulk ChatGPT client.

        Args:
            config_file_path: Path to configuration file
        """
        super().__init__(config_file_path)
        self.prompts: List[dict] = self._load_prompt(self.config.PROMPT_FILE_PATH)
        self.number_of_prompts: int = len(self.prompts)
        self.responses: List[Optional[str]] = self.get_bulk_responses()

    def get_file_name(self, file_name: str, num: int) -> str:
        if self.number_of_prompts <= 99:
            name = f"{num:02d}_" + file_name
        elif self.number_of_prompts > 99 and self.number_of_prompts < 1000:
            name = f"{num:03d}_" + file_name
        else:
            name = f"{num:04d}_" + file_name

        return name 

    def get_bulk_responses(self) -> List[Optional[str]]:
        """
        Process all prompts and collect responses.

        Returns:
            List of response strings

        Notes:
            Will stop processing if token limit is exceeded
        """
        responses = []
        num = 0 
        output_file_path = self.config.OUTPUT_FILE_PATH
        file_name = os.path.basename(output_file_path)
        file_names = []
        for prompt in self.prompts:
            num += 1
            
            name = self.get_file_name(file_name, num)

            path = os.path.join(os.path.dirname(output_file_path), name)
            file_names.append(path)

            status = self.get_response(prompt)
            response = self.convert_response_to_text(prompt, status, path, self.conversation_manager.conversation_id)
            responses.append(response)

            if self.config.TOKEN_LIMIT_OVERRIDE:
                total_tokens = self.tracker.total_token_usage
                result = self.tracker._check_token_limit(total_tokens)
                if result:
                    self.logger.info("Total token limit exceeded. Ending program.")
                    break 

        if file_name.endswith(".docx") or file_name.endswith(".doc"):
            self.merge_output(output_file_path, file_names)

        return responses

    def merge_output(self, output_file_path: Union[str, bytes, os.PathLike], file_names: List[Union[str, bytes, os.PathLike]]) -> None:
        """
        Merge individual response files based on file extension.

        Args:
            output_file_path: Path to merged output file
            file_names: List of individual file paths to merge

        Notes:
            Dispatches to appropriate merge function based on file extension
        """
        if output_file_path.endswith(".docx") or output_file_path.endswith(".doc"):
            self.merge_docx_output(output_file_path, file_names)
        elif output_file_path.endswith(".csv"):
            self.merge_csv_output(output_file_path, file_names)
        elif output_file_path.endswith(".json"):
            self.merge_json_output(output_file_path, file_names)
        else:
            ext = os.path.splitext(output_file_path)[1]
            self.logger.error(f"[BulkChatGPTLLM.merge_output] Unsupported file extension for merging | File: {output_file_path} | Extension: {ext} | Supported: .docx, .csv, .json | Action: Change OUTPUT_FILE_PATH extension in config")

    def merge_docx_output(self, output_file_path: Union[str, bytes, os.PathLike], file_names: List[Union[str, bytes, os.PathLike]]) -> None:
        """
        Merge individual DOCX response files into a single document.

        Args:
            output_file_path: Path to merged output file
            file_names: List of individual DOCX file paths to merge
        """
        try:
            # Validate path safety
            safe_path = utilities.validate_safe_path(output_file_path)
            output_file_path = str(safe_path)

            if os.path.exists(output_file_path):
                base = os.path.basename(output_file_path)
                base = "MASTER_" + base
                output_file_path = os.path.join(os.path.dirname(output_file_path), base)

            merged_doc = Document()
            for file in file_names:
                if os.path.exists(file):
                    try:
                        sub_doc = Document(file)
                        for element in sub_doc.element.body:
                            merged_doc.element.body.append(element)
                    except FileNotFoundError as e:
                        self.logger.error(f"[BulkChatGPTLLM.merge_docx_output] DOCX file not found | File: {file} | Error: {e} | Action: File may have been moved or deleted")
                    except PermissionError as e:
                        self.logger.error(f"[BulkChatGPTLLM.merge_docx_output] Permission denied reading DOCX file | File: {file} | Error: {e} | Action: Close file if open in another program")
                    except Exception as e:
                        self.logger.error(f"[BulkChatGPTLLM.merge_docx_output] Failed to read DOCX file | File: {file} | Error: {e} | Action: File may be corrupted")

            merged_doc.save(output_file_path)
            self.logger.info(f"[INFO] Merged DOCX output saved to {output_file_path}.")
        except PermissionError as e:
            self.logger.critical(f"[BulkChatGPTLLM.merge_docx_output] Permission denied saving merged file | File: {output_file_path} | Error: {e} | Action: Close file if open, check folder write permissions")
        except OSError as e:
            self.logger.critical(f"[BulkChatGPTLLM.merge_docx_output] OS error merging DOCX files | File: {output_file_path} | Error: {e} | Action: Check disk space and file system permissions")
        except Exception as e:
            self.logger.critical(f"[BulkChatGPTLLM.merge_docx_output] Failed to merge DOCX files | File: {output_file_path} | Error: {e} | Action: Contact developer with error details")

    def merge_csv_output(self, output_file_path: Union[str, bytes, os.PathLike], file_names: List[Union[str, bytes, os.PathLike]]) -> None:
        """
        Merge individual CSV response files into a single CSV file.

        Args:
            output_file_path: Path to merged output file
            file_names: List of individual CSV file paths to merge
        """
        try:
            # Validate path safety
            safe_path = utilities.validate_safe_path(output_file_path)
            output_file_path = str(safe_path)

            if os.path.exists(output_file_path):
                base = os.path.basename(output_file_path)
                base = "MASTER_" + base
                output_file_path = os.path.join(os.path.dirname(output_file_path), base)

            all_rows = []
            fieldnames = None

            for file in file_names:
                try:
                    with open(file, "r", newline="", encoding="utf-8") as csvfile:
                        reader = csv.DictReader(csvfile)
                        if fieldnames is None:
                            fieldnames = reader.fieldnames
                        for row in reader:
                            all_rows.append(row)
                except FileNotFoundError as e:
                    self.logger.error(f"[BulkChatGPTLLM.merge_csv_output] CSV file not found | File: {file} | Error: {e} | Action: File may have been moved or deleted")
                except PermissionError as e:
                    self.logger.error(f"[BulkChatGPTLLM.merge_csv_output] Permission denied reading CSV file | File: {file} | Error: {e} | Action: Close file if open in another program")
                except csv.Error as e:
                    self.logger.error(f"[BulkChatGPTLLM.merge_csv_output] CSV parsing error | File: {file} | Error: {e} | Action: Check file format and encoding")
                except Exception as e:
                    self.logger.error(f"[BulkChatGPTLLM.merge_csv_output] Failed to read CSV file | File: {file} | Error: {e} | Action: File may be corrupted")

            if fieldnames and all_rows:
                try:
                    with open(output_file_path, "w", newline="", encoding="utf-8") as csvfile:
                        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                        writer.writeheader()
                        writer.writerows(all_rows)
                    self.logger.info(f"[INFO] Merged CSV output saved to {output_file_path}.")
                except PermissionError as e:
                    self.logger.critical(f"[BulkChatGPTLLM.merge_csv_output] Permission denied writing merged file | File: {output_file_path} | Error: {e} | Action: Close file if open, check folder write permissions")
                except OSError as e:
                    self.logger.critical(f"[BulkChatGPTLLM.merge_csv_output] OS error writing merged CSV | File: {output_file_path} | Error: {e} | Action: Check disk space and file system permissions")
                except Exception as e:
                    self.logger.critical(f"[BulkChatGPTLLM.merge_csv_output] Failed to write merged CSV | File: {output_file_path} | Error: {e} | Action: Contact developer with error details")
        except Exception as e:
            self.logger.critical(f"[BulkChatGPTLLM.merge_csv_output] Failed to merge CSV files | Error: {e} | Action: Contact developer with error details")

    def merge_json_output(self, output_file_path: Union[str, bytes, os.PathLike], file_names: List[Union[str, bytes, os.PathLike]]) -> None:
        """
        Merge individual JSON response files into a single JSON array.

        Args:
            output_file_path: Path to merged output file
            file_names: List of individual JSON file paths to merge
        """
        try:
            # Validate path safety
            safe_path = utilities.validate_safe_path(output_file_path)
            output_file_path = str(safe_path)

            if os.path.exists(output_file_path):
                base = os.path.basename(output_file_path)
                base = "MASTER_" + base
                output_file_path = os.path.join(os.path.dirname(output_file_path), base)

            all_data = []

            for file in file_names:
                try:
                    data = utilities.load_json(file)
                    if isinstance(data, list):
                        all_data.extend(data)
                    else:
                        all_data.append(data)

                except FileNotFoundError as e:
                    self.logger.error(f"[BulkChatGPTLLM.merge_json_output] JSON file not found | File: {file} | Error: {e} | Action: File may have been moved or deleted")
                except PermissionError as e:
                    self.logger.error(f"[BulkChatGPTLLM.merge_json_output] Permission denied reading JSON file | File: {file} | Error: {e} | Action: Close file if open in another program")
                except json.JSONDecodeError as e:
                    self.logger.error(f"[BulkChatGPTLLM.merge_json_output] JSON parsing error | File: {file} | Error: {e} | Action: Check file contains valid JSON")
                except Exception as e:
                    self.logger.error(f"[BulkChatGPTLLM.merge_json_output] Failed to read JSON file | File: {file} | Error: {e} | Action: File may be corrupted")

            if all_data:
                try:
                    utilities.write_json(output_file_path, all_data)
                    self.logger.info(f"[INFO] Merged JSON output saved to {output_file_path}.")
                except PermissionError as e:
                    self.logger.critical(f"[BulkChatGPTLLM.merge_json_output] Permission denied writing merged file | File: {output_file_path} | Error: {e} | Action: Close file if open, check folder write permissions")
                except OSError as e:
                    self.logger.critical(f"[BulkChatGPTLLM.merge_json_output] OS error writing merged JSON | File: {output_file_path} | Error: {e} | Action: Check disk space and file system permissions")
                except Exception as e:
                    self.logger.critical(f"[BulkChatGPTLLM.merge_json_output] Failed to write merged JSON | File: {output_file_path} | Error: {e} | Action: Contact developer with error details")
        except Exception as e:
            self.logger.critical(f"[BulkChatGPTLLM.merge_json_output] Failed to merge JSON files | Error: {e} | Action: Contact developer with error details")

class ResponseManager:
    """Manages response cleaning and saving to various file formats."""

    def __init__(self, prompt: Dict[str, str], client: OpenAI) -> None:
        """
        Initialize response manager.

        Args:
            response_format: Format of responses ('json' or 'text')
        """
        
        self.logger = AsyncLogger(app_name = "ChatGPTLLM").logger
        self.timestamp: datetime = datetime.now()
        self.client = client
        self.prompt = prompt 

    def get_response_object(self, _id: str) -> object:
        return self.client.responses.retrieve(_id)

    def get_old_api_response(self, model_name: str, formatted_prompt: Dict[str, str]) -> Optional[object]:
        """
        Get response from ChatGPT model using old API format.
        Args:
            prompt: Dictionary containing 'system_instructions' and 'prompt' keys

        Returns:
            Response object from OpenAI API
        """
        _format = "text"
        response_format = {"type": "json"} if _format.lower() == 'json' else {"type": "text"}
        response = self.client.chat.completions.create(model=model_name,
                                                messages=formatted_prompt,
                                                temperature=self.prompt.get("TEMPERATURE"),
                                                top_p=self.prompt.get("TOP_P"),
                                                max_tokens=self.prompt.get("MAX_TOKENS"),
                                                stream= False,
                                                response_format= response_format,
                                            )
        return response

    def get_new_api_response(self, formatted_prompt, model_name: str, conversation_id: str) -> Optional[object]:
        run =  self.client.responses.create(
                instructions= formatted_prompt["instructions"],
                input= formatted_prompt["input"],
                conversation=conversation_id,
                model=model_name,
                temperature=self.prompt.get("TEMPERATURE"),
                top_p=self.prompt.get("TOP_P"),
                max_output_tokens=self.prompt.get("MAX_TOKENS"),
                stream= False,
            )
        return run

    def clean_json(self, response: str) -> Dict[str, Any]:
        """
        Clean and validate JSON response.

        Args:
            response: Raw JSON string from API

        Returns:
            Parsed JSON dictionary

        Raises:
            json.JSONDecodeError: If response is not valid JSON
        """
        try:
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
        except json.JSONDecodeError as e:
            self.logger.error(f"[ResponseManager.clean_json] Invalid JSON format in response | Error: {e} | Action: Check RESPONSE_FORMAT config is 'json' and model returns valid JSON")
            raise
        except Exception as e:
            self.logger.error(f"[ResponseManager.clean_json] Failed to clean JSON response | Error: {e} | Action: Contact developer with error details")
            raise

    def clean_text(self, response: str) -> str:
        try:
            # Remove leading/trailing whitespace
            cleaned = response.strip()
            # Replace multiple spaces with a single space
            cleaned = re.sub(r'\s+', ' ', cleaned)
        except Exception as e:
            self.logger.error(f"[ResponseManager.clean_text] Failed to clean text response | Error: {e} | Action: Contact developer with error details")
            cleaned = response

        return cleaned

    def clean_response(self, response: str, response_format: str = "text") -> Union[str, Dict[str, Any]]:
        """
        Clean response based on configured format.

        Args:
            response: Raw response string

        Returns:
            Cleaned response (string for text, dict for JSON)
        """
        if response_format == "json":
            return self.clean_json(response)
        elif response_format == "text":
            return self.clean_text(response)
        elif response_format == "csv":
            return self.clean_json(response)

        return self.clean_text(response)

    def save_response(self, prompt: Dict[str, str], response: str, tokens: Dict[str, int], conversation_id: str, file_path: str) -> bool:
        """
        Save response to file based on file extension.

        Args:
            prompt: Original prompt dictionary
            response: Generated response text
            tokens: Token usage dictionary
            file_path: Output file path (.docx, .csv, or .json)

        Returns:
            True if save successful, False otherwise
        """
                    # --- SAVE FILE ---
        if file_path.endswith(".docx") or file_path.endswith(".doc"):
            self.save_response_as_docx(prompt, response, tokens, conversation_id, file_path)
        elif file_path.endswith(".csv"):
            self.save_response_as_csv(prompt, response, tokens, conversation_id, file_path)
        elif file_path.endswith(".json"):
            self.save_response_as_json(prompt, response, tokens, conversation_id, file_path)
        else:
            ext = file_path.split(".")[-1]
            self.logger.critical(f"[ResponseManager.save_response] Unsupported file extension | File: {file_path} | Extension: .{ext} | Supported: .docx, .csv, .json | Action: Change OUTPUT_FILE_PATH extension in config to .docx, .csv, or .json")
            file_path = file_path[:-len(ext)] + "docx"
            self.save_response_as_docx(prompt, response, tokens, conversation_id, file_path)

    def save_response_as_csv(self, prompt: Dict[str, str], response: str, tokens: Dict[str, int], conversation_id: str, file_path: str) -> bool:
        """
        Save response as CSV file.

        Args:
            prompt: Original prompt dictionary
            response: Generated response text
            tokens: Token usage dictionary
            file_path: Output CSV file path

        Returns:
            True if save successful, False otherwise
        """
        try:
            # Validate path safety
            safe_path = utilities.validate_safe_path(file_path)
            file_path = str(safe_path)

            if not os.path.isfile(file_path):
                utilities.ensure_directory_exists(file_path)
            elif os.path.exists(file_path):
                file_path = utilities.add_timestamp_to_filename(file_path, self.timestamp)
            conversation_turn = {}
            conversation_turn["system_instructions"] = prompt.get("SYSTEM_INSTRUCTIONS")
            conversation_turn["user_prompt"] = prompt.get("PROMPT")
            conversation_turn["response"] = response
            conversation_turn["prompt_tokens"] = tokens.get("prompt_tokens")
            conversation_turn["completion_tokens"] = tokens.get("completion_tokens")
            conversation_turn["total_tokens"] = tokens.get("total_tokens")
            conversation_turn["conversation_id"] = conversation_id

            fieldnames = ["conversation_id", "system_instructions", "user_prompt", "response", "prompt_tokens", "completion_tokens", "total_tokens"]

            with open(file_path, "a", newline="") as csvfile:
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

                if csvfile.tell() == 0:
                    writer.writeheader()

                writer.writerow(conversation_turn)

            self.logger.info(f"[INFO] Saved conversation history to {file_path}.")
            return True

        except FileNotFoundError as e:
            self.logger.critical(f"[ResponseManager.save_response_as_csv] File path not found | Path: {file_path} | Error: {e} | Action: Check directory exists and is accessible")
            return False
        except PermissionError as e:
            self.logger.critical(f"[ResponseManager.save_response_as_csv] Permission denied | File: {file_path} | Error: {e} | Action: Close file if open, check folder write permissions")
            return False
        except OSError as e:
            self.logger.critical(f"[ResponseManager.save_response_as_csv] OS error saving CSV | File: {file_path} | Error: {e} | Action: Check disk space and file system permissions")
            return False
        except csv.Error as e:
            self.logger.critical(f"[ResponseManager.save_response_as_csv] CSV writing error | File: {file_path} | Error: {e} | Action: Contact developer with error details")
            return False
        except Exception as e:
            self.logger.critical(f"[ResponseManager.save_response_as_csv] Failed to save CSV | File: {file_path} | Error: {e} | Action: Contact developer with error details")
            return False

    def save_response_as_docx(self, prompt: Dict[str, str], response: str, tokens: Dict[str, int], conversation_id: str, file_path: str) -> bool:
        """
        Save response as formatted Word document.

        Creates a formatted document including:
        - System message
        - User prompt
        - Assistant response
        - Token usage table

        Args:
            prompt: Original prompt dictionary
            response: Generated response text
            tokens: Token usage dictionary
            file_path: Output .docx file path

        Returns:
            True if save successful, False otherwise
        """
        try:
            # Validate path safety
            safe_path = utilities.validate_safe_path(file_path)
            file_path = str(safe_path)

            if not os.path.isfile(file_path):
                os.makedirs(os.path.dirname(file_path), exist_ok=True)

            elif os.path.exists(file_path):
                file_path = file_path.replace(".docx", f"_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.docx")

            os.makedirs(os.path.dirname(file_path), exist_ok=True)

            # Create document
            doc = Document()

            # --- HEADER ---
            title = doc.add_heading("AI Conversation Record", level=1)
            title.alignment = WD_ALIGN_PARAGRAPH.CENTER
            doc.add_paragraph(self.timestamp.strftime("%B %d, %Y %I:%M %p")).alignment = WD_ALIGN_PARAGRAPH.CENTER
            doc.add_paragraph().add_run().add_break()  # spacer

            # --- CONVERSATION ID ---
            if conversation_id:
                doc.add_heading("Conversation ID", level=2)
                doc.add_paragraph(conversation_id, style="Normal")

            # --- SYSTEM MESSAGE ---
            system_msg = prompt.get("SYSTEM_INSTRUCTIONS")
            if system_msg:
                doc.add_heading("System Message", level=2)
                doc.add_paragraph(system_msg, style="Normal")

            # --- USER PROMPT ---

            user_prompt = prompt.get("PROMPT")
            if user_prompt:
                doc.add_heading("User Prompt", level=2)
                doc.add_paragraph(user_prompt, style="Normal")

            # --- TOKEN USAGE ---
            doc.add_heading("Token Usage", level=2)
            table = doc.add_table(rows=2, cols=3)
            hdr_cells = table.rows[0].cells
            hdr_cells[0].text = "Prompt Tokens"
            hdr_cells[1].text = "Completion Tokens"
            hdr_cells[2].text = "Total Tokens"

            val_cells = table.rows[1].cells
            val_cells[0].text = str(tokens.get("prompt_tokens"))
            val_cells[1].text = str(tokens.get("completion_tokens"))
            val_cells[2].text = str(tokens.get("total_tokens"))

            # Adjust table formatting
            for row in table.rows:
                for cell in row.cells:
                    for paragraph in cell.paragraphs:
                        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER

            # --- RESPONSE ---
            if response:
                doc.add_heading("Assistant Response", level=2)
                response_paragraph = doc.add_paragraph(response, style="Normal")
                response_paragraph.paragraph_format.space_after = Pt(10)

            doc.save(file_path)
            self.logger.info(f"[INFO] Saved formatted Word document to {file_path}.")
            return True

        except FileNotFoundError as e:
            self.logger.critical(f"[ResponseManager.save_response_as_docx] File path not found | Path: {file_path} | Error: {e} | Action: Check directory exists and is accessible")
            return False
        except PermissionError as e:
            self.logger.critical(f"[ResponseManager.save_response_as_docx] Permission denied | File: {file_path} | Error: {e} | Action: Close file if open, check folder write permissions")
            return False
        except OSError as e:
            self.logger.critical(f"[ResponseManager.save_response_as_docx] OS error saving DOCX | File: {file_path} | Error: {e} | Action: Check disk space and file system permissions")
            return False
        except Exception as e:
            self.logger.critical(f"[ResponseManager.save_response_as_docx] Failed to save DOCX | File: {file_path} | Error: {e} | Action: Contact developer with error details")
            return False

    def save_response_as_json(self, prompt: Dict[str, str], response: str, tokens: Dict[str, int], conversation_id: str, file_path: str) -> bool:
        """
        Save response as JSON file.

        Args:
            prompt: Original prompt dictionary
            response: Generated response text
            tokens: Token usage dictionary
            file_path: Output JSON file path

        Returns:
            True if save successful, False otherwise
        """
        try:
            # Validate path safety
            safe_path = utilities.validate_safe_path(file_path)
            file_path = str(safe_path)

            if not os.path.isfile(file_path):
                os.makedirs(os.path.dirname(file_path), exist_ok=True)
            elif os.path.exists(file_path):
                file_path = file_path.replace(".json", f"_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.json")

            conversation_turn = {
                "conversation_id": conversation_id,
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
            utilities.write_json(file_path, data)

            self.logger.info(f"[INFO] Saved conversation history to {file_path}.")
            return True
        except FileNotFoundError as e:
            self.logger.critical(f"[ResponseManager.save_response_as_json] File path not found | Path: {file_path} | Error: {e} | Action: Check directory exists and is accessible")
            return False
        except PermissionError as e:
            self.logger.critical(f"[ResponseManager.save_response_as_json] Permission denied | File: {file_path} | Error: {e} | Action: Close file if open, check folder write permissions")
            return False
        except json.JSONDecodeError as e:
            self.logger.critical(f"[ResponseManager.save_response_as_json] Invalid JSON in existing file | File: {file_path} | Error: {e} | Action: Delete or fix existing JSON file")
            return False
        except OSError as e:
            self.logger.critical(f"[ResponseManager.save_response_as_json] OS error saving JSON | File: {file_path} | Error: {e} | Action: Check disk space and file system permissions")
            return False
        except Exception as e:
            self.logger.critical(f"[ResponseManager.save_response_as_json] Failed to save JSON | File: {file_path} | Error: {e} | Action: Contact developer with error details")
            return False


class TokenTracker:
    """Tracks token usage across API calls and enforces token limits."""

    def __init__(self, token_limit: int) -> None:
        """
        Initialize token tracker.

        Args:
            token_limit: Maximum total tokens allowed across all calls
        """
        self.logger = AsyncLogger(app_name = "ChatGPTLLM").logger
        self.token_limit: int = token_limit
        self.total_token_usage: int = 0

    def get_response_usage(self, response: object, api: str) -> Dict[str, int]:
        """
        Extract token usage from API response.

        Args:
            response: OpenAI API response object

        Returns:
            Dictionary with prompt_tokens, completion_tokens, total_tokens
        """
        if api == "old":
            prompt_tokens = response.usage.prompt_tokens
            completion_tokens = response.usage.completion_tokens

        elif api == "new":
            prompt_tokens = response.usage.input_tokens
            completion_tokens =  response.usage.output_tokens 
         
        total_tokens = response.usage.total_tokens

        return {
            'prompt_tokens': prompt_tokens,
            'completion_tokens': completion_tokens,
            'total_tokens': total_tokens
        }

    def _update_token_usage(self, response: object, api: str) -> Dict[str, int]:
        """
        Update tracker with new response token usage.

        Args:
            response: OpenAI API response object

        Returns:
            Token usage dictionary for this response
        """
        token_usage = self.get_response_usage(response, api)
        self.total_token_usage += token_usage.get('total_tokens', 0)
        return token_usage

    def _check_token_limit(self, total_tokens: int) -> bool:
        """
        Check if token limit has been exceeded.

        Args:
            total_tokens: Total tokens used so far

        Returns:
            True if limit exceeded, False otherwise
        """
        if total_tokens >= self.token_limit:
            self.logger.info("Run has gone over the token limit across all bulk turns. Ending the program.")
            return True
        else:
            return False

class ConversationManager:
    """Manages OpenAI conversation API operations."""
    def __init__(self, conversations_api: OpenAI, conversation_id: Optional[str] = None) -> None:
        """
        Initialize conversation manager.

        Args:
            client: OpenAI client instance
            conversation_id: Optional existing conversation ID
        """
        self.logger = AsyncLogger(app_name = "ChatGPTLLM").logger
        self.conversation_id = conversation_id
        self.conversations_api = conversations_api

    def create_conversation(self, metadata: Dict[str, Any], items: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Create a new conversation with metadata and initial items.

        Args:
            metadata: Dictionary of metadata key-value pairs
            items: Dictionary of initial conversation items

        Returns:
            Created conversation object
        """
        metadata  = {
        "MODEL_NAME": metadata.get("MODEL_NAME"),
        # Put in your own model parameters here
        "TEMPERATURE": metadata.get("TEMPERATURE"),
        "TOP_P": metadata.get("TOP_P"),
        "MAX_TOKENS": metadata.get("MAX_TOKENS"),
        }

        metadata = self._check_metadata_length(True, metadata)

        kwargs = {"metadata": metadata, "items": items}
        if not items:
            kwargs.pop("items")

        conversation = self.conversations_api.create(
            **kwargs
        )
        return conversation

    def get_conversation(self, conversation_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Retrieve an existing conversation by ID.

        Args:
            conversation_id: ID of conversation to retrieve

        Returns:
            Conversation object if found, None otherwise
        """
        if not conversation_id:
            return None

        conversation = self.conversations_api.retrieve(conversation_id)
        return conversation

    def _check_metadata_length(self, truncate: bool, metadata: Dict[str, Any]) -> Union[bool, Dict[str, Any]]:
        """
        Validate and optionally truncate metadata to API limits.

        Args:
            truncate: Whether to auto-truncate oversized metadata
            metadata: Metadata dictionary to validate

        Returns:
            Validated metadata dict if successful, False if validation fails
        """

        if len(metadata) > 16:
            if not truncate:
                self.logger.error(f"[ConversationManager._check_metadata_length] Too many metadata entries | Count: {len(metadata)} | Max: 16 | Action: Set truncate=True or reduce metadata to 16 key-value pairs")
                return False

            metadata =  {k: v for i, (k, v) in enumerate(metadata.items()) if i < 16}

        for key, value in metadata.items():
            if not isinstance(value, str):
                value = str(value)
                metadata[key] = value

            if len(key) > 64:
                if not truncate:
                    self.logger.error(f"[ConversationManager._check_metadata_length] Metadata key too long | Key: '{key}' | Length: {len(key)} | Max: 64 | Action: Set truncate=True or shorten key name")
                    return False

                metadata = {k[:64]: v for k, v in metadata.items()}

            if len(value) > 512:
                if not truncate:
                    self.logger.error(f"[ConversationManager._check_metadata_length] Metadata value too long | Key: '{key}' | Value length: {len(value)} | Max: 512 | Action: Set truncate=True or shorten value")
                    return False

                metadata[key] = value[:512]

        return metadata

    def update_conversation(self, conversation_id: str, metadata: Dict[str, Any], truncate: bool = True) -> Union[bool, Dict[str, Any]]:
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
        
        conversation = self.conversations_api.update(
                          conversation_id,
                          metadata=metadata
                        )
        return conversation

    def delete_conversation(self, conversation_id: str) -> bool:
        """
        Delete a conversation by ID.

        Args:
            conversation_id: ID of conversation to delete

        Returns:
            True if deletion successful
        """
        self.client.conversations.delete(conversation_id)
        return True

    def conversation_items(self, conversation_id: str, limit: int = 20, after: Optional[str] = None,
                                 include: Optional[List[str]] = None, order: Optional[str] = None) -> object:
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
        items = self.conversations_api.items.list(conversation_id, limit=limit, after=after, include=include, order=order)
        return items

    def create_conversation_item(self, conversation_id: str, role: str, content: str, type_: str) -> object:
        """
        Create a new item in a conversation.

        Args:
            conversation_id: ID of the conversation to add item to
            role: Role of message sender (user, assistant, system, or developer)
            content: Content of the message
            type_: Type of content (text, image, or audio)
            possible types:
            'input_text', 'input_image', 'output_text', 'refusal', 
            'input_file', 'computer_screenshot', and 'summary_text'
        Returns:
            Created item object
        """

        items = self.conversations_api.items.create(
          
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

    def retrieve_item(self, conversation_id: str, item_id: str) -> object:
        """
        Retrieve a specific item from a conversation.

        Args:
            conversation_id: ID of the conversation
            item_id: ID of the item to retrieve

        Returns:
            Item object
        """

        item = self.conversations_api.items.retrieve(conversation_id=conversation_id, item_id=item_id)

        return item

    def delete_item(self, conversation_id: str, item_id: str) -> object:
        """
        Delete an item from a conversation.

        Args:
            conversation_id: ID of the conversation
            item_id: ID of the item to delete

        Returns:
            Updated conversation object
        """
        conversation = self.conversations_api.items.delete(conversation_id, item_id)

        return conversation 


class Conversation(ConversationManager):
    """
    Handles conversation state management and decision logic.

    Determines whether to create new conversations, use existing ones,
    or operate in stateless mode.
    """

    def __init__(self, client: OpenAI, prompt: object) -> None:
        """
        Initialize conversation handler.

        Args:
            client: OpenAI client instance
            prompt: Prompt object for conversation
            config: Configuration object with conversation settings
        """
        super().__init__(client, prompt.get("CONVERSATION_ID"))
        self.prompt = prompt
        self.stateless = self.prompt.get("STATELESS")
        self.create_new = self.prompt.get("CREATE_CONVERSATION")
        self.use_existing_conversation = self.prompt.get("USE_EXISTING_CONVERSATION")
        self.conversation_id = self.prompt.get("CONVERSATION_ID")
        self.conversation_history = self.get_conversation(self.conversation_id)

    def conversation_state_decision(self) -> Optional[Dict[str, Any]]:
        """
        Determine conversation state and return appropriate conversation object.

        Returns:
            Conversation dict if created/loaded, None if stateless mode

        Notes:
            - Returns None in stateless mode
            - Loads existing conversation if ID provided and use_existing_conversation=True
            - Creates new conversation if create_conversation=True
        """
        conversation = None

        if self.stateless:
            self.logger.info("Stateless mode enabled. Skipping conversation management.")

        elif self.conversation_id and self.use_existing_conversation:
            conversation = self.get_conversation(self.conversation_id)
            self.logger.info(f"Loaded existing conversation with ID: {self.conversation_id}")

        elif self.create_new:
            conversation = self.create_conversation(metadata = self.prompt)
            if getattr(conversation, "status", None) == "active":
                self.logger.info(f"Created new conversation with ID: {conversation.id}")

            self.conversation_id = conversation.id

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
    ChatGPT = BulkChatGPTLLM(config_file_path=config_file_path)


if __name__ == "__main__":
    main()