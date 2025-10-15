import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Union, List, Dict, Optional
from pydantic_config_loader import LoadConfig
from openai import OpenAI 
from prompt_loader import PromptLoader

class ChatGPTLLM:
    def __init__(self, config_file_path: Union[str, bytes, os.PathLike]) -> None:
        """Initialize ChatGPT LLM client with configuration."""
        self.today: str = datetime.now().strftime("%Y-%m-%d")
        self.timestamp: str = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        self.config_file_path: Union[str, bytes, os.PathLike] = config_file_path
        self.config = self._load_config(config_file_path)
        self.api_key: Optional[str] = self.config.API_KEY
        self.model_name: str = self.config.MODEL_NAME
        self.prompt: List[Dict[str, str]] = self._load_prompt(self.config.PROMPT_FILE_PATH)
        self.client: OpenAI = self.instantiate_gpt(self.api_key.get_secret_value())
        self.conversation_history: List[Dict[str, str]] = self.load_conversation_history(self.config.CONVERSATION_HISTORY_PATH)
        self.response: Optional[str] = self.execute_workflow()

    def execute_workflow(self):
        for prompt in self.prompt:

            formatted_prompt = self._format_prompt(prompt)
            self.add_to_conversation(formatted_prompt)
            response = self.get_response(
                model=self.model_name,
                conversation_history=formatted_prompt,
                max_tokens=self.config.MAX_TOKENS,
                temperature=self.config.TEMPERATURE,
                top_p=self.config.TOP_P,
                seed=self.config.SEED,
                stream=False,
                presence_penalty=0.6,
                frequency_penalty=0.0,
                response_format={"type": "text"}
            )
            if response:
                cleaned_response = self.clean_response(self.response)
                formatted_prompt.append({"role": "assistant", "content": cleaned_response})
                self.add_to_conversation(formatted_prompt)
                print(f"Response: {cleaned_response}")
            else:
                print("No response received from the model.")
        # Save conversation history at the end
        self.save_conversation_history(self.conversation_history, self.config.OUTPUT_FILE_PATH)

    def _load_config(self, config_file_path: Union[str, bytes, os.PathLike]):
        try:

            config = LoadConfig(config_file_path).config

        except FileNotFoundError:
            print(f"Configuration file not found: {config_file_path}")
            sys.exit(1)
        except Exception as e:
            print(f"Error loading configuration: {e}")
            sys.exit(1)
        return config

    def instantiate_gpt(self, api_key: str) -> OpenAI:
        """Create OpenAI client instance."""
        try:
            client = OpenAI(api_key=api_key)
        except Exception as e:
            pass
        return client

    def _load_prompt(self, prompt_file_path: Union[str, bytes, os.PathLike]):

        prompt = PromptLoader(prompt_file_path).prompt_dict

        return prompt

    def _format_prompt(self, prompt: dict) -> List[Dict[str, str]]:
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

        return input_message

    def add_to_conversation(self, conversation_turn: List[Dict[str, str]]) -> bool:
        self.conversation_history.append(conversation_turn)
        return True

    def get_response(self, model: str, conversation_history: List[Dict[str, str]], max_tokens: int, 
                           temperature: float, top_p: float, seed: int, stream: bool, 
                           presence_penalty: float, frequency_penalty: float, response_format: dict) -> Optional[str]:
        try:
            response = self.client.chat.completions.create(
                model=model,
                messages=conversation_history,
                max_tokens=max_tokens,
                temperature=temperature,
                response_format=response_format,
                top_p=top_p,
                stream=stream,
                seed=seed,
                presence_penalty=presence_penalty,  # Encourage new topics
                frequency_penalty=frequency_penalty  # Reduce repetition
            )
            response = response.choices[0].message.content
            self.response = response
            return True

        except Exception as e:
            print(f"Error getting response: {e}")
            return False

    def load_conversation_history(self, file_path:str) -> List[Dict[str, str]]:
        conversation_history = []
        if not file_path:
            return conversation_history

        try:
            if not os.path.isfile(file_path):
                return conversation_history

            with open(file_path, "r", encoding="utf-8") as f:
                return json.load(f)

        except FileNotFoundError:
            print(f"Conversation history file not found: {file_path}")

        except json.JSONDecodeError:
            print(f"Error decoding JSON from conversation history file: {file_path}")

        except Exception as e:
            print(f"Error reading conversation history: {e}")

        return conversation_history

    def save_conversation_history(self, conversation_history: List[Dict[str,str]], file_path: str) -> bool:
        try:
            if not os.path.isfile(file_path):
                os.makedirs(os.path.dirname(file_path), exist_ok=True)

            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(conversation_history, f, indent=4)
                return True 

        except Exception as e:
            print(f"Error saving conversation history: {e}")
            return False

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
        # Remove leading/trailing whitespace
        cleaned = response.strip()
        # Replace multiple spaces with a single space
        cleaned = re.sub(r'\s+', ' ', cleaned)
        return cleaned

    def clean_response(self, response: str) -> str:
        response_format = "text" #change later
        if response_format == "json":
            return self.clean_json(response)
        elif response_format == "text":
            return self.clean_text(response)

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