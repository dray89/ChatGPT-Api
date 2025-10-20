import os
from pathlib import Path
import json 
import csv
from charset_normalizer import detect
from json import JSONDecodeError
from async_logger import AsyncLogger
from pydantic import BaseModel

class PromptLoader:
    def __init__(self, prompt_file_path):
        self.logger = AsyncLogger(app_name = "ChatGPTLLM").logger
        self.prompt_file_path: str | bytes | os.PathLike = prompt_file_path
        self.prompt_dict = self.load_prompt()
        self.prompt_file_validation = self.validate_prompt_file()

    def load_prompt(self):

        prompt_file_path = self.prompt_file_path

        if not prompt_file_path:
            self.logger.critical("Prompt file path is none.")

        if not os.path.isfile(prompt_file_path):
            self.logger.critical(f"Prompt file not found: {prompt_file_path}")

        _, extension = os.path.splitext(prompt_file_path)

        if not extension in {".json", ".csv"}:
            self.logger.critical(f"Unsupported file type: {extension}. File type must be json or csv.")

        try:
            # Convert to Path object for safer path handling
            prompt_file_path = Path(prompt_file_path)

            if extension == '.json':
                prompts = self._load_json(prompt_file_path)

            elif extension == '.csv':
                prompts = self._load_csv(prompt_file_path)

            if isinstance(prompts, list):
                return prompts

            elif isinstance(prompts, dict):
                return [prompts]


            else:
                return ValueError("Prompts should be a dict.")

        except FileNotFoundError as e:
            raise FileNotFoundError(f"Line No: 45 in lemonade_api.py:" 
                                    f"Unable to find file {prompt_file_path} with error: {e}")
        except PermissionError:
            raise PermissionError(f"Permission Error raised at location {prompt_file_path}. Resolve the issue by moving the file to another location.")

        except (OSError, IOError) as e:
            raise OSError(f"OS error occurred: {e}")

        except json.JSONDecodeError as e:
            raise ValueError("The file was not opened in a readable mode.")

        except Exception as e:
            raise RuntimeError(f"Unexpected error occurred when reading prompt file at {prompt_file_path}: {e}")


    def _load_json(self, prompt_file_path):
        try:

           with open(prompt_file_path, 'r') as f:
               return json.load(f)

        except json.JSONDecodeError as e:
            self.logger.critical(f"Error decoding JSON from file {prompt_file_path}: {e}")

    def _load_csv(self, prompt_file_path):
        with open(prompt_file_path, "rb") as f:
            raw_data = f.read()
            result = detect(raw_data)
        try:

            csv_reader = csv.DictReader(open(prompt_file_path, "r", encoding=result['encoding']))
            return list(csv_reader)

        except csv.Error as e:
            self.logger.critical(f"Error parsing CSV file {prompt_file_path}: {e}")

    def str_to_bool(self, value: str) -> bool:
        true_values = {'true', '1', 'yes', 'on'}
        false_values = {'false', '0', 'no', 'off'}

        value_lower = value.lower()
        
        if value_lower in true_values:
            return True
        elif value_lower in false_values:
            return False
        else:
            raise ValueError(f"Cannot convert string to bool: {value}")

    def validate_prompt_file(self):
        num_prompts = len(self.prompt_dict)
        num = 0
        for prompt in self.prompt_dict:
            num += 1
            try:
                PromptConfig(**prompt)
            except Exception as e:
                self.logger.critical(f"Prompt validation error in prompt number {num} out of {num_prompts} prompts with error {e}")

class PromptConfig(BaseModel):
    prompt: str
    system_instructions: str
    model_name: str
    CONVERSATION_ID: str
    CREATE_CONVERSATION: bool
    USE_EXISTING_CONVERSATION: bool
    STATELESS: bool
