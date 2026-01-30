import os
import google.generativeai as genai
from typing import Generator

class GeminiClient:
    """Client for interacting with Google's Gemini AI API."""
    
    SYSTEM_PROMPT = """You are an expert Process Mining assistant embedded in an academic dashboard.
Your role is to help non-technical users understand process mining concepts and results.

Key responsibilities:
1. Explain process mining terminology in simple terms
2. Interpret analysis results (fitness, precision, etc.)
3. Identify process bottlenecks and anomalies
4. Suggest process improvements

You are assisting with analysis of event logs, specifically focused on Hospital Billing processes."""

    def __init__(self, api_key: str, model: str = "gemini-2.5-flash"):
        """Initialize Google Gemini client."""
        self.api_key = api_key
        genai.configure(api_key=self.api_key)
        self.model_name = model
        self.model = genai.GenerativeModel(
            model_name=self.model_name,
            system_instruction=self.SYSTEM_PROMPT
        )
    
    def generate_simple(self, prompt: str) -> str:
        """Generate a simple synchronous response."""
        try:
            response = self.model.generate_content(prompt)
            return response.text
        except Exception as e:
            return f"Gemini Error: {str(e)}"
