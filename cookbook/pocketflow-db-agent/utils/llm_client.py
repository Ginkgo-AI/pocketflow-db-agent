"""LLM client implementations for query generation."""
import os
import json
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any
import logging

logger = logging.getLogger(__name__)

class LLMClient(ABC):
    """Abstract base class for LLM clients."""
    
    @abstractmethod
    def generate_completion(self, 
                           prompt: str, 
                           temperature: float = 0.1, 
                           max_tokens: int = 4000) -> str:
        """Generate a completion from the prompt."""
        pass
    
    @abstractmethod
    def validate_api_key(self) -> bool:
        """Validate the API key."""
        pass

class OpenAIClient(LLMClient):
    """OpenAI GPT client implementation."""
    
    def __init__(self, 
                 api_key: Optional[str] = None, 
                 model: str = "gpt-4", 
                 organization: Optional[str] = None):
        """Initialize OpenAI client."""
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.model = model
        self.organization = organization
        
        if not self.api_key:
            raise ValueError("OpenAI API key is required")
        
        try:
            from openai import OpenAI
            self.client = OpenAI(
                api_key=self.api_key,
                organization=self.organization
            )
        except ImportError:
            raise ImportError("openai package is required. Install with: pip install openai")
    
    def generate_completion(self, 
                           prompt: str, 
                           temperature: float = 0.1, 
                           max_tokens: int = 4000) -> str:
        """Generate completion using OpenAI."""
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are an expert SQL query generator."},
                    {"role": "user", "content": prompt}
                ],
                temperature=temperature,
                max_tokens=max_tokens,
                top_p=0.9
            )
            
            return response.choices[0].message.content
            
        except Exception as e:
            logger.error(f"OpenAI completion failed: {e}")
            raise RuntimeError(f"Failed to generate completion with OpenAI: {e}")
    
    def validate_api_key(self) -> bool:
        """Validate OpenAI API key."""
        try:
            # Try a simple completion
            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": "Test"}],
                max_tokens=5
            )
            return True
        except Exception as e:
            logger.warning(f"OpenAI API key validation failed: {e}")
            return False

class AnthropicClient(LLMClient):
    """Anthropic Claude client implementation."""
    
    def __init__(self, 
                 api_key: Optional[str] = None, 
                 model: str = "claude-3-haiku-20240307"):
        """Initialize Anthropic client."""
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        self.model = model
        
        if not self.api_key:
            raise ValueError("Anthropic API key is required")
        
        try:
            import anthropic
            self.client = anthropic.Anthropic(api_key=self.api_key)
        except ImportError:
            raise ImportError("anthropic package is required. Install with: pip install anthropic")
    
    def generate_completion(self, 
                           prompt: str, 
                           temperature: float = 0.1, 
                           max_tokens: int = 4000) -> str:
        """Generate completion using Anthropic Claude."""
        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                temperature=temperature,
                system="You are an expert SQL query generator.",
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )
            
            return response.content[0].text
            
        except Exception as e:
            logger.error(f"Anthropic completion failed: {e}")
            raise RuntimeError(f"Failed to generate completion with Anthropic: {e}")
    
    def validate_api_key(self) -> bool:
        """Validate Anthropic API key."""
        try:
            # Try a simple completion
            response = self.client.messages.create(
                model=self.model,
                max_tokens=5,
                messages=[{"role": "user", "content": "Test"}]
            )
            return True
        except Exception as e:
            logger.warning(f"Anthropic API key validation failed: {e}")
            return False

class OllamaClient(LLMClient):
    """Ollama local LLM client implementation."""
    
    def __init__(self,
                 base_url: str = "http://localhost:11434",
                 model: str = "codellama:7b",
                 timeout: int = 60):
        """Initialize Ollama client."""
        self.base_url = base_url.rstrip('/')
        self.model = model
        self.timeout = timeout
        
        try:
            import requests
            self.requests = requests
        except ImportError:
            raise ImportError("requests package is required for Ollama. Install with: pip install requests")
        
        # Validate connection to Ollama server
        if not self.validate_api_key():
            logger.warning(f"Unable to connect to Ollama at {self.base_url}. Make sure Ollama is running.")
    
    def generate_completion(self,
                           prompt: str,
                           temperature: float = 0.1,
                           max_tokens: int = 4000) -> str:
        """Generate completion using Ollama."""
        max_retries = 2
        for attempt in range(max_retries):
            try:
                # Enhanced system prompt for better SQL generation
                full_prompt = f"""You are an expert SQL query generator. You must respond with valid JSON containing the SQL query and metadata.

{prompt}

IMPORTANT: Respond ONLY with a JSON object in this exact format:
{{"sql": "your-sql-query-here", "explanation": "brief explanation", "confidence": 0.9, "warnings": []}}

Do not include any text before or after the JSON object."""

                # Create session with connection pooling for better socket management
                session = self.requests.Session()
                session.mount('http://', self.requests.adapters.HTTPAdapter(pool_connections=1, pool_maxsize=1))
                
                response = session.post(
                    f"{self.base_url}/api/generate",
                    json={
                        "model": self.model,
                        "prompt": full_prompt,
                        "stream": False,
                        "options": {
                            "temperature": temperature,
                            "num_predict": max_tokens,
                            "top_p": 0.9,
                            "stop": ["\n\n"]  # Stop at double newline to prevent rambling
                        }
                    },
                    timeout=(30, self.timeout)  # (connection timeout, read timeout)
                )
                
                if response.status_code != 200:
                    raise RuntimeError(f"Ollama API returned status {response.status_code}: {response.text}")
                
                result = response.json()
                completion = result.get("response", "").strip()
                
                # Log the raw response for debugging
                logger.debug(f"Ollama raw response: {completion[:200]}...")
                
                # Extract JSON from response if it contains extra text
                # This is especially useful for smaller models that don't follow instructions perfectly
                try:
                    import re
                    import json
                    
                    # Try to find JSON in the response
                    json_pattern = r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}'
                    matches = re.findall(json_pattern, completion)
                    
                    for match in matches:
                        try:
                            # Validate it's proper JSON
                            parsed = json.loads(match)
                            if isinstance(parsed, dict) and 'sql' in parsed:
                                logger.debug(f"Extracted JSON from response: {match[:100]}...")
                                return match
                        except json.JSONDecodeError:
                            continue
                    
                    # If no valid JSON found, return original completion
                    logger.debug("No valid JSON found in response, returning original")
                    return completion
                    
                except Exception as e:
                    logger.debug(f"JSON extraction failed: {e}, returning original response")
                    return completion
                
            except (self.requests.exceptions.Timeout, self.requests.exceptions.ConnectionError) as e:
                if attempt < max_retries - 1:
                    logger.warning(f"Ollama request failed (attempt {attempt + 1}/{max_retries}), retrying...")
                    import time
                    time.sleep(2)  # Brief pause before retry
                    continue
                else:
                    if isinstance(e, self.requests.exceptions.Timeout):
                        logger.error(f"Ollama request timed out after {self.timeout}s (tried {max_retries} times)")
                        raise RuntimeError(f"Ollama request timed out after {max_retries} attempts. Try increasing timeout or using a smaller/faster model.")
                    else:
                        logger.error(f"Cannot connect to Ollama at {self.base_url}")
                        raise RuntimeError(f"Cannot connect to Ollama server at {self.base_url}. Make sure Ollama is running and accessible.")
            except KeyboardInterrupt:
                logger.info("Ollama request interrupted by user")
                raise RuntimeError("Request interrupted by user")
            except Exception as e:
                logger.error(f"Ollama completion failed: {e}")
                raise RuntimeError(f"Failed to generate completion with Ollama: {e}")
    
    def validate_api_key(self) -> bool:
        """Validate Ollama server connection."""
        try:
            response = self.requests.get(f"{self.base_url}/api/tags", timeout=5)
            if response.status_code == 200:
                # Check if the specified model is available
                tags = response.json()
                models = [model["name"] for model in tags.get("models", [])]
                if self.model not in models:
                    logger.warning(f"Model '{self.model}' not found in Ollama. Available models: {models}")
                    logger.info(f"You can pull the model with: ollama pull {self.model}")
                return True
            return False
        except Exception as e:
            logger.debug(f"Ollama server validation failed: {e}")
            return False
    
    def list_available_models(self) -> List[str]:
        """List available models in Ollama."""
        try:
            response = self.requests.get(f"{self.base_url}/api/tags", timeout=5)
            if response.status_code == 200:
                tags = response.json()
                return [model["name"] for model in tags.get("models", [])]
            return []
        except Exception:
            return []

class MockLLMClient(LLMClient):
    """Mock LLM client for testing."""
    
    def __init__(self, responses: Optional[List[str]] = None):
        """Initialize mock client with predefined responses."""
        self.responses = responses or [
            '{"sql": "SELECT COUNT(customer_id) FROM customers LIMIT 1000", "explanation": "Count total customers", "confidence": 0.9, "warnings": []}',
            '{"sql": "SELECT * FROM products WHERE category = \'Electronics\' LIMIT 1000", "explanation": "Filter products by Electronics category", "confidence": 0.8, "warnings": ["SELECT * can impact performance, consider specifying columns"]}',
            '{"sql": "SELECT customers.customer_id, customers.name, SUM(orders.total_amount) as total_order_amount FROM customers JOIN orders ON customers.customer_id = orders.customer_id GROUP BY customers.customer_id, customers.name ORDER BY total_order_amount DESC LIMIT 5", "explanation": "Get top 5 customers by total order amount", "confidence": 0.85, "warnings": []}',
            '{"sql": "SELECT * FROM customers INNER JOIN orders ON customers.customer_id = orders.customer_id WHERE orders.status = \'pending\' LIMIT 1000", "explanation": "List pending orders with customer details", "confidence": 0.9, "warnings": ["SELECT * can impact performance, consider specifying columns"]}',
            '{"sql": "SELECT customers.city, AVG(orders.total_amount) as avg_order_value FROM customers JOIN orders ON customers.customer_id = orders.customer_id GROUP BY customers.city ORDER BY avg_order_value DESC LIMIT 1000", "explanation": "Calculate average order value by city", "confidence": 0.8, "warnings": []}',
            '{"sql": "SELECT name, stock_quantity FROM products WHERE stock_quantity < 50 ORDER BY stock_quantity ASC LIMIT 1000", "explanation": "Find products with low stock", "confidence": 0.9, "warnings": []}',
            '{"sql": "SELECT COUNT(*) as recent_orders FROM orders WHERE order_date >= date(\'now\', \'-30 days\') LIMIT 1000", "explanation": "Count orders from last 30 days", "confidence": 0.85, "warnings": []}',
            '{"sql": "SELECT p.category, SUM(oi.quantity) as total_sold FROM products p JOIN order_items oi ON p.product_id = oi.product_id GROUP BY p.category ORDER BY total_sold DESC LIMIT 1000", "explanation": "Get product categories by sales volume", "confidence": 0.8, "warnings": []}'
        ]
        self.call_count = 0
    
    def generate_completion(self,
                           prompt: str,
                           temperature: float = 0.1,
                           max_tokens: int = 4000) -> str:
        """Return a mock response."""
        # Use modulo to cycle through responses safely
        response_index = self.call_count % len(self.responses)
        response = self.responses[response_index]
        self.call_count += 1
        
        # Log for debugging
        logger.debug(f"Mock LLM returning response {response_index}: {response[:100]}...")
        return response
    
    def validate_api_key(self) -> bool:
        """Mock validation always succeeds."""
        return True

def create_llm_client(provider: str,
                     api_key: Optional[str] = None,
                     model: Optional[str] = None,
                     **kwargs) -> LLMClient:
    """Factory function to create LLM client."""
    provider_lower = provider.lower()
    
    if provider_lower == "openai":
        model = model or "gpt-4"
        # Only pass valid constructor arguments to OpenAIClient
        openai_kwargs = {k: v for k, v in kwargs.items() if k in ['organization']}
        return OpenAIClient(api_key=api_key, model=model, **openai_kwargs)
    
    elif provider_lower == "anthropic":
        model = model or "claude-3-haiku-20240307"
        # Only pass valid constructor arguments to AnthropicClient
        anthropic_kwargs = {k: v for k, v in kwargs.items() if k in ['organization']}
        return AnthropicClient(api_key=api_key, model=model, **anthropic_kwargs)
    
    elif provider_lower == "ollama":
        model = model or "codellama:7b"
        # Only pass valid constructor arguments to OllamaClient
        ollama_kwargs = {k: v for k, v in kwargs.items() if k in ['base_url', 'timeout']}
        return OllamaClient(model=model, **ollama_kwargs)
    
    elif provider_lower == "mock":
        # Only pass responses parameter to MockLLMClient
        mock_kwargs = {k: v for k, v in kwargs.items() if k in ['responses']}
        return MockLLMClient(**mock_kwargs)
    
    else:
        raise ValueError(f"Unsupported LLM provider: {provider}")

# Compatibility function for existing code
def call_llm(prompt: str, 
             api_key: Optional[str] = None, 
             model: str = "gpt-4") -> str:
    """Simple function for backward compatibility."""
    client = OpenAIClient(api_key=api_key, model=model)
    return client.generate_completion(prompt)