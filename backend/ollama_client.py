import os
import logging
import threading
import requests

logger = logging.getLogger("research_assistant")

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")
MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b-instruct")

_generation_lock = threading.Lock()


class OllamaError(Exception):
    pass


def ask_ollama(prompt: str, stream: bool = False, timeout: int = 150) -> str:
    with _generation_lock:
        try:
            response = requests.post(
                OLLAMA_URL,
                json={"model": MODEL, "prompt": prompt, "stream": stream},
                timeout=timeout
            )
            response.raise_for_status()
            return response.json()["response"]
        except requests.exceptions.Timeout:
            logger.error("Ollama request timed out")
            raise OllamaError("The model took too long to respond. Try again or check if Ollama is overloaded.")
        except requests.exceptions.ConnectionError:
            logger.error("Cannot reach Ollama service")
            raise OllamaError("Cannot reach the local AI model. Is Ollama running?")
        except requests.exceptions.HTTPError as e:
            logger.error(f"Ollama returned an error: {e}")
            raise OllamaError(f"Model error: {e}")