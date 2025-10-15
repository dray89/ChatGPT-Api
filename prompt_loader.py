import os
from pathlib import Path
import json 
import csv
from charset_normalizer import detect
from json import JSONDecodeError

class PromptLoader:
    def __init__(self, prompt_file_path):
        self.prompt_file_path: str | bytes | os.PathLike = prompt_file_path
        self.prompt_dict = self.load_prompt()

    def load_prompt(self):

        prompt_file_path = self.prompt_file_path

        if not prompt_file_path:
            #input custom logging logic here
            raise ValueError("Prompt file path is not set in the config.")

        if not os.path.isfile(prompt_file_path):
            #input custom logging logic here
            raise FileNotFoundError(f"Prompt file not found: {prompt_file_path}")

        _, extension = os.path.splitext(prompt_file_path)

        if not extension in {".json", ".csv"}:
            raise ValueError(f"Unsupported file type: {extension}")

        try:
            # Convert to Path object for safer path handling
            prompt_file_path = Path(prompt_file_path)

            if extension == '.json':
                prompts = self._load_json(prompt_file_path)

            elif extension == '.csv':
                prompts = self._load_csv(prompt_file_path)
                print(prompts)
                print(type(prompts))

            if isinstance(prompts, list):
                return prompts

            elif isinstance(prompts, dict):
                print([prompts])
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
            raise JSONDecodeError(f"Error occurred when loading JSON file {prompt_file_path}: {e}")

    def _load_csv(self, prompt_file_path):
        with open(prompt_file_path, "rb") as f:
            raw_data = f.read()
            result = detect(raw_data)
        try:

            csv_reader = csv.DictReader(open(prompt_file_path, "r", encoding=result['encoding']))
            return list(csv_reader)

        except csv.Error as e:
            raise ValueError(f"Error parsing CSV file {prompt_file_path}: {e}")