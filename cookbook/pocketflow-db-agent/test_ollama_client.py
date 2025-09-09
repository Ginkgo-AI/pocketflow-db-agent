#!/usr/bin/env python3
"""Test script to verify Ollama integration with the db-agent."""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

import logging
from utils.llm_client import OllamaClient

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_ollama_client():
    """Test the OllamaClient implementation."""
    print("=" * 50)
    print("Testing Ollama Client Integration")
    print("=" * 50)
    
    try:
        # Initialize client with settings from .env
        client = OllamaClient(
            base_url="http://localhost:11434",
            model="phi3.5:latest",
            timeout=60
        )
        
        print(f"✅ OllamaClient initialized successfully")
        print(f"   Base URL: {client.base_url}")
        print(f"   Model: {client.model}")
        print(f"   Timeout: {client.timeout}s")
        
        # Test API connection
        print("\n🔍 Testing API connection...")
        if client.validate_api_key():
            print("✅ API connection successful")
        else:
            print("❌ API connection failed")
            return False
        
        # List available models
        print("\n📋 Available models:")
        models = client.list_available_models()
        for model in models[:5]:  # Show first 5
            print(f"   - {model}")
        if len(models) > 5:
            print(f"   ... and {len(models) - 5} more models")
        
        # Test a simple completion
        print("\n🤖 Testing completion generation...")
        test_prompt = """Given this database schema:
        
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    name TEXT,
    email TEXT,
    city TEXT
);

CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER,
    total_amount DECIMAL(10,2),
    order_date DATE,
    status TEXT
);

Generate a SQL query to find the top 3 customers by total order amount.

Respond with valid JSON containing the SQL query and metadata."""
        
        print("Sending test prompt to Ollama...")
        response = client.generate_completion(test_prompt, temperature=0.1, max_tokens=500)
        
        print(f"✅ Completion generated successfully")
        print(f"Response length: {len(response)} characters")
        print(f"First 200 characters: {response[:200]}...")
        
        # Try to parse as JSON to validate format
        import json
        try:
            parsed = json.loads(response)
            if 'sql' in parsed:
                print("✅ Response contains SQL query")
                print(f"SQL: {parsed['sql'][:100]}...")
            if 'explanation' in parsed:
                print("✅ Response contains explanation")
            if 'confidence' in parsed:
                print(f"✅ Response contains confidence: {parsed['confidence']}")
        except json.JSONDecodeError as e:
            print(f"⚠️  Response is not valid JSON: {e}")
            print("This might be due to the model not following instructions perfectly")
        
        return True
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        return False

def test_api_directly():
    """Test the Ollama API directly using requests."""
    print("\n" + "=" * 50)
    print("Testing Ollama API Directly")
    print("=" * 50)
    
    try:
        import requests
        
        # Test list models
        response = requests.get("http://localhost:11434/api/tags", timeout=5)
        if response.status_code == 200:
            models = response.json().get('models', [])
            print(f"✅ API accessible - {len(models)} models available")
            
            # Check if phi3.5:latest is available
            model_names = [m['name'] for m in models]
            if 'phi3.5:latest' in model_names:
                print("✅ phi3.5:latest model is available")
                return True
            else:
                print("⚠️  phi3.5:latest not found in available models")
                print("Available models:", model_names[:5])
                return False
        else:
            print(f"❌ API request failed with status {response.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ API test failed: {e}")
        return False

if __name__ == "__main__":
    print("🦙 PocketFlow Database Agent - Ollama Integration Test\n")
    
    # Test API directly first
    api_test = test_api_directly()
    
    if api_test:
        # Test the client implementation
        client_test = test_ollama_client()
        
        if client_test:
            print("\n" + "=" * 50)
            print("✅ ALL TESTS PASSED!")
            print("🎉 Ollama integration is working correctly")
            print("=" * 50)
        else:
            print("\n" + "=" * 50)
            print("❌ CLIENT TEST FAILED")
            print("The API works but there's an issue with the client implementation")
            print("=" * 50)
    else:
        print("\n" + "=" * 50)
        print("❌ API TEST FAILED")
        print("Check Ollama installation and service status")
        print("=" * 50)