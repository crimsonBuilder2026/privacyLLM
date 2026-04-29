import httpx
import logging
from typing import Optional, Dict, Any
from app.config import settings

logger = logging.getLogger(__name__)


class LLMClient:
    """Async HTTP client for querying external LLM APIs (Ollama, OpenAI, etc.)."""
    
    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout: int = 60
    ):
        """
        Initialize LLM Client.
        
        Args:
            base_url: Base URL for LLM API (e.g., 'http://localhost:11434' for Ollama)
            api_key: API key for authentication (for OpenAI, etc.)
            timeout: Request timeout in seconds
        """
        self.base_url = base_url or self._get_default_base_url()
        self.api_key = api_key
        self.timeout = timeout
    
    def _get_default_base_url(self) -> str:
        """Get default base URL from environment or use Ollama."""
        from os import getenv
        return getenv("LLM_BASE_URL", "http://localhost:11434")
    
    async def query_llm(self, prompt: str, model: str = "llama3") -> str:
        """
        Query the LLM with a prompt.
        
        Args:
            prompt: The input prompt to send to the LLM
            model: Model name (e.g., 'llama3', 'gpt-3.5-turbo')
        
        Returns:
            Generated text from the LLM
        
        Raises:
            ValueError: If prompt is empty or invalid
            httpx.HTTPError: If HTTP request fails
            Exception: For other unexpected errors
        """
        if not prompt or not isinstance(prompt, str):
            logger.warning("Invalid prompt provided")
            raise ValueError("Prompt must be a non-empty string")
        
        try:
            # Determine if this is Ollama or OpenAI API based on base URL
            if "openai" in self.base_url.lower():
                return await self._query_openai(prompt, model)
            else:
                # Default to Ollama
                return await self._query_ollama(prompt, model)
        except httpx.TimeoutException as e:
            logger.error(f"LLM request timeout: {str(e)}")
            raise
        except httpx.ConnectError as e:
            logger.error(f"Failed to connect to LLM API at {self.base_url}: {str(e)}")
            raise
        except httpx.HTTPError as e:
            logger.error(f"HTTP error during LLM query: {str(e)}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error during LLM query: {str(e)}")
            raise
    
    async def _query_ollama(self, prompt: str, model: str) -> str:
        """
        Query Ollama API.
        
        Args:
            prompt: The input prompt
            model: Model name
        
        Returns:
            Generated text from Ollama
        """
        url = f"{self.base_url}/api/generate"
        
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": False
        }
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            logger.debug(f"Querying Ollama: {url} with model {model}")
            response = await client.post(url, json=payload)
            response.raise_for_status()
            
            data = response.json()
            generated_text = data.get("response", "")
            
            logger.debug(f"Received response from Ollama: {len(generated_text)} characters")
            return generated_text
    
    async def _query_openai(self, prompt: str, model: str) -> str:
        """
        Query OpenAI API.
        
        Args:
            prompt: The input prompt
            model: Model name (e.g., 'gpt-3.5-turbo', 'gpt-4')
        
        Returns:
            Generated text from OpenAI
        
        Raises:
            ValueError: If API key is not configured
        """
        if not self.api_key:
            raise ValueError("API key is required for OpenAI API")
        
        url = f"{self.base_url}/v1/chat/completions"
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": model,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.7,
            "max_tokens": 2048
        }
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            logger.debug(f"Querying OpenAI: {url} with model {model}")
            response = await client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            
            data = response.json()
            generated_text = data["choices"][0]["message"]["content"]
            
            logger.debug(f"Received response from OpenAI: {len(generated_text)} characters")
            return generated_text
    
    async def query_with_context(
        self,
        prompt: str,
        model: str = "llama3",
        context: Optional[str] = None
    ) -> str:
        """
        Query LLM with optional context.
        
        Args:
            prompt: The input prompt
            model: Model name
            context: Optional context to prepend to the prompt
        
        Returns:
            Generated text from the LLM
        """
        full_prompt = f"{context}\n\n{prompt}" if context else prompt
        return await self.query_llm(full_prompt, model)


# Global instance with default configuration
llm_client = LLMClient()
