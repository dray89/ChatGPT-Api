import os
from pathlib import Path
import json 
import csv
from charset_normalizer import detect
from json import JSONDecodeError
from async_logger import AsyncLogger
from pydantic import BaseModel, ValidationError, model_validator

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
                raise ValueError(
                    f"Invalid prompt format. Expected list or dict, got {type(prompts).__name__}. "
                    f"Check that {self.prompt_file_path} contains valid JSON/CSV data."
                )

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

    def str_to_bool(self, prompt: dict) -> bool:

        true_values = ['true', 'yes', 'on']
        false_values = ['false', 'no', 'off']

        # --- Convert string booleans before validation ---
        for key, value in list(prompt.items()):
                
            try:

                if str(value).lower() in true_values:
                    prompt[key] = True
                elif str(value).lower() in false_values:
                    prompt[key] = False
                       
            except ValueError:
                pass  # leave original if not convertible

        return prompt

    def validate_prompt_file(self):
        """Validate all prompts in the loaded file against PromptConfig schema."""
        num_prompts = len(self.prompt_dict)
        num = 0

        for prompt in self.prompt_dict:
            num += 1

            if not isinstance(prompt, dict):
                self.logger.critical(
                    f"[PromptLoader.validate_prompt_file] Invalid prompt format | Prompt: #{num}/{num_prompts} | "
                    f"Error: Expected dict but got {type(prompt)} | Action: Fix prompt file format"
                )
                continue

            prompt = self.str_to_bool(prompt)

            try:
                validated = PromptConfig(**prompt)
                self.prompt_dict[num - 1] = validated.model_dump() # Update with potentially converted values
            except ValidationError as e:
                self._handle_validation_error(e, num, num_prompts, prompt)
            except Exception as e:
                self.logger.critical(
                    f"[PromptLoader.validate_prompt_file] Unexpected error validating prompt #{num}/{num_prompts} | "
                    f"Error: {e} | Action: Contact developer with error details"
                )

             

    def _handle_validation_error(self, error: ValidationError, prompt_num: int, total_prompts: int, prompt_data: dict) -> None:
        """
        Parse and log Pydantic validation errors for prompt files.

        Args:
            error: Pydantic ValidationError containing field-level errors
            prompt_num: Current prompt number being validated
            total_prompts: Total number of prompts in file
            prompt_data: Raw prompt dictionary that failed validation
        """
        errors = error.errors()
        self.logger.critical(f"[PromptLoader.validate_prompt_file] Prompt validation failed | Prompt: #{prompt_num}/{total_prompts} | Errors: {len(errors)} field(s)")

        for err in errors:
            field = '.'.join(str(loc) for loc in err['loc'])
            error_type = err['type']
            error_msg = err['msg']
            input_value = err.get('input', 'N/A')

            if error_type == 'missing':
                available_fields = set(prompt_data.keys())
                self.logger.critical(f"[PromptLoader.validate_prompt_file] Missing required field | Prompt: #{prompt_num} | Field: {field} | Available fields: {available_fields} | Action: Add '{field}' column to CSV/JSON")
            elif error_type in ['int_parsing', 'float_parsing', 'bool_parsing', 'string_type']:
                expected_type = error_type.split('_')[0] if '_' in error_type else 'string'
                self.logger.critical(f"[PromptLoader.validate_prompt_file] Invalid type | Prompt: #{prompt_num} | Field: {field} | Expected: {expected_type} | Got: {input_value} | Action: Fix value in row {prompt_num}")
            elif error_type == 'value_error':
                self.logger.critical(f"[PromptLoader.validate_prompt_file] Invalid value | Prompt: #{prompt_num} | Field: {field} | Value: {input_value} | Error: {error_msg} | Action: Fix value in row {prompt_num}")
            else:
                self.logger.critical(f"[PromptLoader.validate_prompt_file] Validation error | Prompt: #{prompt_num} | Field: {field} | Type: {error_type} | Value: {input_value} | Error: {error_msg} | Action: Fix prompt file row {prompt_num}")

class PromptConfig(BaseModel):
    PROMPT: str
    SYSTEM_INSTRUCTIONS: str
    MODEL_NAME: str
    CONVERSATION_ID: str
    CREATE_CONVERSATION: bool
    USE_EXISTING_CONVERSATION: bool
    STATELESS: bool
    TEMPERATURE: float
    TOP_P: float
    MAX_TOKENS: int

    @model_validator(mode='after')
    def custom_validation(self):
        """Custom validation logic after initialization."""
        self.validate_temperature()

        self.validate_topp()

        self.validate_max_tokens()

        return self

    def validate_max_tokens(self):
        """Ensure MAX_TOKENS is > 0."""
        if self.MAX_TOKENS is not None and self.MAX_TOKENS <= 0:
            raise ValueError('MAX_TOKENS must be > 0')
        return self

    def validate_topp(self):
        """Ensure TOP_P is between 0 and 1."""
        if self.TOP_P is not None and (self.TOP_P < 0 or self.TOP_P > 1):
            raise ValueError('TOP_P must be between 0 and 1')
        return self
    
    def validate_temperature(self):
        """Ensure TEMPERATURE is between 0 and 1."""
        if self.TEMPERATURE is not None and (self.TEMPERATURE < 0 or self.TEMPERATURE > 2):
            raise ValueError('TEMPERATURE must be between 0 and 2')
        return self

