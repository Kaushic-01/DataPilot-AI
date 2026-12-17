import os
from pathlib import Path
from types import SimpleNamespace

from dotenv import load_dotenv


# Load environment variables
PROJECT_ROOT = Path(__file__).resolve().parent.parent

load_dotenv(PROJECT_ROOT / ".env")


# Select AI provider
LLM_PROVIDER = os.getenv(
    "LLM_PROVIDER", "ollama"
).strip().lower()


# Model configuration
GROQ_MODEL = (
    os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b"
).strip()

OLLAMA_MODEL = (
    os.getenv("OLLAMA_MODEL") or "qwen2.5:3b"
).strip()


# Groq compatibility layer
class GroqClientAdapter:

    def __init__(self):
        self._client = None

    def get_client(self):

        if self._client is None:

            from groq import Groq

            api_key = os.getenv("GROQ_API_KEY")

            if not api_key:
                raise ValueError(
                    "GROQ_API_KEY is missing. "
                    "Check your environment settings."
                )

            self._client = Groq(
                api_key=api_key,
                timeout=120,
                max_retries=2
            )

        return self._client

    def chat(
        self,
        model,
        messages,
        options=None,
        format=None,
        keep_alive=None,
        stream=False
    ):

        if stream:
            raise ValueError(
                "Streaming is not supported by this adapter."
            )

        options = options or {}

        request = {
            "model": model,
            "messages": messages,
            "temperature": options.get(
                "temperature", 0.1
            ),
            "max_completion_tokens": max(
                2048,
                options.get("num_predict", 2048)
            )
        }

        # Structured JSON responses
        if format == "json":

            request["response_format"] = {
                "type": "json_object"
            }

        elif format:

            raise ValueError(
                "Unsupported response format."
            )

        response = (
            self.get_client()
            .chat.completions.create(**request)
        )

        choice = response.choices[0]

        if choice.finish_reason == "length":
            raise ValueError(
                "AI response exceeded the token limit."
            )

        content = choice.message.content

        if not content:
            raise ValueError(
                "The AI provider returned an empty response."
            )

        # Preserve existing Ollama response structure
        return SimpleNamespace(
            message=SimpleNamespace(
                content=content
            )
        )

    def list(self):

        response = self.get_client().models.list()

        return SimpleNamespace(
            models=[
                SimpleNamespace(model=item.id)
                for item in response.data
            ]
        )


# Initialise selected provider
if LLM_PROVIDER == "groq":

    MODEL_NAME = GROQ_MODEL

    client = GroqClientAdapter()


elif LLM_PROVIDER == "ollama":

    import ollama

    MODEL_NAME = OLLAMA_MODEL

    client = ollama.Client(
        host="http://127.0.0.1:11434",
        timeout=600
    )


else:

    raise ValueError(
        "LLM_PROVIDER must be 'groq' or 'ollama'."
    )


# Retrieve available models
def get_available_models():

    response = client.list()

    return [
        model.model
        for model in response.models
    ]


# Test provider connection
def check_connection():

    models = get_available_models()

    return {
        "provider": LLM_PROVIDER,
        "model": MODEL_NAME,
        "available": MODEL_NAME in models
    }