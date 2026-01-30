"""
OpenAI ChatGPT Client for Process Mining Dashboard.
Provides streaming responses and context-aware prompts for assisting non-technical users.
"""
import os
from openai import OpenAI
from typing import Generator

class OpenAIClient:
    """Client for interacting with OpenAI's ChatGPT API."""
    
    SYSTEM_PROMPT = """You are an expert Process Mining assistant embedded in an academic dashboard.
Your role is to help non-technical users understand process mining concepts and results.

Key responsibilities:
1. Explain process mining terminology in simple terms (Petri nets, traces, activities, etc.)
2. Interpret analysis results (fitness, precision, generalization, simplicity)
3. Identify process bottlenecks and anomalies in the data
4. Suggest process improvements based on the analysis
5. Explain LTL (Linear Temporal Logic) properties in accessible language

Guidelines:
- Use clear, non-technical language when possible
- Provide examples to illustrate concepts
- Be concise but thorough
- If showing formulas, explain them step by step
- Reference academic sources when appropriate

You are assisting with analysis of event logs, specifically focused on Hospital Billing processes or general business workflows."""
    
    def __init__(self, api_key: str = None, model: str = "gpt-4o-mini"):
        """
        Initialize OpenAI client.
        
        Args:
            api_key: OpenAI API key (defaults to environment variable)
            model: Model to use (default: gpt-4o-mini for cost efficiency)
        """
        self.api_key = api_key or os.getenv('OPENAI_API_KEY')
        if not self.api_key:
            raise ValueError("OpenAI API key is required")
        
        self.client = OpenAI(api_key=self.api_key)
        self.model = model
        self.conversation_history = []
    
    def reset_conversation(self):
        """Clear conversation history."""
        self.conversation_history = []
    
    def add_context(self, context: str):
        """
        Add analysis context to the conversation.
        
        Args:
            context: Analysis results or data summary to add as context
        """
        self.conversation_history.append({
            "role": "system",
            "content": f"Analysis Context:\n{context}"
        })
    
    def generate_stream(self, user_message: str, image_data: str = None) -> Generator[str, None, None]:
        """
        Generate streaming response from ChatGPT.
        
        Args:
            user_message: User's question or request
            image_data: Base64 image string (optional)
            
        Yields:
            Tokens from the response stream
        """
        # Build messages list
        messages = [{"role": "system", "content": self.SYSTEM_PROMPT}]
        messages.extend(self.conversation_history)
        
        # Construct user message (text + optional image)
        if image_data:
            user_content = [
                {"type": "text", "text": user_message},
                {"type": "image_url", "image_url": {"url": image_data}}
            ]
            # When adding to history, we might want to strip the image to save tokens context
            # or keep it if we want multi-turn visual context (expensive).
            # For now, let's keep it for this turn.
            start_message = {"role": "user", "content": user_content}
        else:
            start_message = {"role": "user", "content": user_message}
            
        messages.append(start_message)
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                stream=True,
                temperature=0.7,
                max_tokens=2048
            )
            
            full_response = ""
            for chunk in response:
                if chunk.choices[0].delta.content:
                    token = chunk.choices[0].delta.content
                    full_response += token
                    yield token
            
            # Add to conversation history
            # Storing heavy images in history can hit token limits fast.
            # Strategy: Store text-only representation in history for future turns.
            self.conversation_history.append({"role": "user", "content": user_message + " [Image attached]" if image_data else user_message})
            self.conversation_history.append({"role": "assistant", "content": full_response})
            
            # Keep conversation history manageable (last 10 exchanges)
            if len(self.conversation_history) > 20:
                self.conversation_history = self.conversation_history[-20:]
                
        except Exception as e:
            yield f"Error communicating with ChatGPT: {str(e)}"
    
    def generate_simple(self, prompt: str, model: str = None) -> str:
        """
        Generate a simple synchronous response from ChatGPT.
        
        Args:
            prompt: Prompt to send
            model: Model to use (overrides default)
            
        Returns:
            String response
        """
        messages = [
            {"role": "system", "content": self.SYSTEM_PROMPT},
            {"role": "user", "content": prompt}
        ]
        
        try:
            response = self.client.chat.completions.create(
                model=model or self.model,
                messages=messages,
                temperature=0.7,
                max_tokens=1500
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"Error with {model}: {str(e)}"

    def generate_analysis_prompt(self, data_summary: dict) -> str:
        """
        Generate a detailed analysis prompt based on data summary.
        
        Args:
            data_summary: Dictionary containing data statistics
            
        Returns:
            Formatted prompt for analysis
        """
        prompt = f"""Please analyze this process mining dataset:

**Dataset Statistics:**
- Total Events: {data_summary.get('total_events', 'N/A')}
- Unique Activities: {data_summary.get('unique_activities', 'N/A')}
- Unique Cases: {data_summary.get('unique_cases', 'N/A')}
- Time Range: {data_summary.get('time_range', 'N/A')}

**Top Activities:**
{data_summary.get('top_activities', 'N/A')}

Please provide:
1. Overview of the process structure
2. Potential bottlenecks or inefficiencies
3. Anomalies or unusual patterns
4. Recommendations for process improvement
"""
        return prompt
