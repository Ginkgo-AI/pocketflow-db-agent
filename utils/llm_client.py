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

class MockLLMClient(LLMClient):
    """Mock LLM client for testing."""
    
    def __init__(self, responses: Optional[List[str]] = None):
        """Initialize mock client with predefined responses."""
        self.responses = responses or [
            '{"sql": "SELECT COUNT(*) as customer_count FROM customers", "explanation": "Count total customers", "confidence": 0.9, "warnings": []}',
            '{"sql": "SELECT * FROM products WHERE category = \'Electronics\'", "explanation": "Filter products by Electronics category", "confidence": 0.8, "warnings": []}',
            '{"sql": "SELECT c.name, SUM(o.total_amount) as total FROM customers c JOIN orders o ON c.customer_id = o.customer_id GROUP BY c.customer_id ORDER BY total DESC LIMIT 5", "explanation": "Get top 5 customers by total order amount", "confidence": 0.85, "warnings": []}',
            '{"sql": "SELECT c.name, c.email, o.order_id, o.order_date, o.total_amount FROM customers c JOIN orders o ON c.customer_id = o.customer_id WHERE o.status = \'pending\'", "explanation": "List pending orders with customer details", "confidence": 0.9, "warnings": []}',
            '{"sql": "SELECT c.city, AVG(o.total_amount) as avg_order_value FROM customers c JOIN orders o ON c.customer_id = o.customer_id GROUP BY c.city", "explanation": "Calculate average order value by city", "confidence": 0.8, "warnings": []}',
            '{"sql": "SELECT name, stock_quantity FROM products WHERE stock_quantity < 50 ORDER BY stock_quantity ASC", "explanation": "Find products with low stock", "confidence": 0.9, "warnings": []}',
            '{"sql": "SELECT COUNT(*) as recent_orders FROM orders WHERE order_date >= date(\'now\', \'-30 days\')", "explanation": "Count orders from last 30 days", "confidence": 0.85, "warnings": []}',
            '{"sql": "SELECT p.category, SUM(oi.quantity) as total_sold FROM products p JOIN order_items oi ON p.product_id = oi.product_id GROUP BY p.category ORDER BY total_sold DESC", "explanation": "Get product categories by sales volume", "confidence": 0.8, "warnings": []}'
        ]
        self.call_count = 0
    
    def generate_completion(self, 
                           prompt: str, 
                           temperature: float = 0.1, 
                           max_tokens: int = 4000) -> str:
        """Return a mock response."""
        response = self.responses[self.call_count % len(self.responses)]
        self.call_count += 1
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