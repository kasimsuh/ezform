import google.generativeai as genai
from typing import List, Dict, Any, Optional
import logging
import json
import re
from app.core.config import get_settings
from app.core.exceptions import GeminiAPIException

logger = logging.getLogger(__name__)
settings = get_settings()


class GeminiService:
    """Service for interacting with Google Gemini API."""

    def __init__(self):
        """Initialize Gemini service with API key."""
        try:
            genai.configure(api_key=settings.gemini_api_key)
            self.model = genai.GenerativeModel(settings.gemini_model)
            logger.info(f"Gemini service initialized with model: {settings.gemini_model}")
        except Exception as e:
            logger.error(f"Failed to initialize Gemini service: {str(e)}")
            raise GeminiAPIException(f"Failed to initialize Gemini: {str(e)}")

    def generate_question(
        self,
        field_name: str,
        field_type: str,
        field_label: str,
        field_required: bool,
        options: Optional[List[str]] = None,
        conversation_history: Optional[List[Dict[str, str]]] = None
    ) -> str:
        """Generate a conversational question for a form field.

        Args:
            field_name: Name of the field
            field_type: Type of the field
            field_label: Human-readable label
            field_required: Whether field is required
            options: Options for dropdown/radio fields
            conversation_history: Previous conversation messages

        Returns:
            Generated question text

        Raises:
            GeminiAPIException: If API call fails
        """
        try:
            # Build prompt for question generation
            prompt = self._build_question_prompt(
                field_name,
                field_type,
                field_label,
                field_required,
                options
            )

            # Generate question using Gemini
            response = self.model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=settings.gemini_temperature,
                    max_output_tokens=settings.gemini_max_tokens
                )
            )

            question = response.text.strip()
            logger.info(f"Generated question for field '{field_name}': {question}")

            return question

        except Exception as e:
            logger.error(f"Failed to generate question: {str(e)}")
            raise GeminiAPIException(f"Failed to generate question: {str(e)}")

    def extract_answer(
        self,
        user_message: str,
        field_name: str,
        field_type: str,
        options: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Extract structured answer from user's natural language response.

        Args:
            user_message: User's response
            field_name: Name of the field being answered
            field_type: Type of the field
            options: Valid options for dropdown/radio fields

        Returns:
            Dictionary with extracted answer and metadata

        Raises:
            GeminiAPIException: If API call fails
        """
        try:
            # Build prompt for answer extraction
            prompt = self._build_extraction_prompt(
                user_message,
                field_name,
                field_type,
                options
            )

            # Extract answer using Gemini
            response = self.model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=0.3,  # Lower temperature for extraction
                    max_output_tokens=512
                )
            )

            result_text = response.text.strip()

            # Parse JSON response (handle code fences and extra text)
            result = self._parse_json_from_text(result_text)
            if result is None:
                # If not valid JSON, treat as plain text answer
                result = {
                    "value": result_text,
                    "confidence": "medium",
                    "needs_clarification": False
                }

            logger.info(f"Extracted answer for '{field_name}': {result}")
            return result

        except Exception as e:
            logger.error(f"Failed to extract answer: {str(e)}")
            raise GeminiAPIException(f"Failed to extract answer: {str(e)}")

    def generate_confirmation(
        self,
        field_name: str,
        field_label: str,
        extracted_value: Any
    ) -> str:
        """Generate a confirmation message for extracted data.

        Args:
            field_name: Name of the field
            field_label: Human-readable label
            extracted_value: Extracted value

        Returns:
            Confirmation message

        Raises:
            GeminiAPIException: If API call fails
        """
        try:
            prompt = f"""Generate a brief, friendly confirmation message (1-2 sentences) that:
1. Confirms you've recorded the information
2. States what was recorded clearly

Field: {field_label}
Value: {extracted_value}

Example: "Got it! I've recorded your full name as John Smith."

Generate the confirmation message now:"""

            response = self.model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=0.7,
                    max_output_tokens=100
                )
            )

            confirmation = response.text.strip()
            return confirmation

        except Exception as e:
            logger.error(f"Failed to generate confirmation: {str(e)}")
            # Fallback to simple confirmation
            return f"Got it! I've recorded {field_label} as {extracted_value}."

    def _build_question_prompt(
        self,
        field_name: str,
        field_type: str,
        field_label: str,
        field_required: bool,
        options: Optional[List[str]] = None
    ) -> str:
        """Build prompt for question generation.

        Args:
            field_name: Name of the field
            field_type: Type of the field
            field_label: Human-readable label
            field_required: Whether field is required
            options: Options for dropdown/radio fields

        Returns:
            Formatted prompt string
        """
        prompt = f"""You are helping an elderly or physically impaired person fill out a form through conversation.

Generate a clear, friendly, and simple question to ask for this information:
- Field: {field_label}
- Type: {field_type}
- Required: {'Yes' if field_required else 'No'}
"""

        if options:
            prompt += f"- Valid options: {', '.join(options)}\n"

        prompt += """
Requirements:
1. Use simple, conversational language
2. Be warm and patient
3. Keep it brief (1-2 sentences max)
4. If there are options, present them clearly
5. Don't use technical jargon or field names

Generate the question now:"""

        return prompt

    def _build_extraction_prompt(
        self,
        user_message: str,
        field_name: str,
        field_type: str,
        options: Optional[List[str]] = None
    ) -> str:
        """Build prompt for answer extraction.

        Args:
            user_message: User's response
            field_name: Name of the field
            field_type: Type of the field
            options: Valid options for dropdown/radio fields

        Returns:
            Formatted prompt string
        """
        prompt = f"""Extract the answer from the user's message for a form field.

User said: "{user_message}"
Field type: {field_type}
"""

        if options:
            prompt += f"Valid options: {', '.join(options)}\n"

        prompt += f"""
Respond with a JSON object:
{{
    "value": "extracted value",
    "confidence": "high|medium|low",
    "needs_clarification": true|false,
    "clarification_question": "question to ask if needs_clarification is true"
}}

Rules:
1. Extract the most relevant value from the user's message
2. For dates, convert to YYYY-MM-DD format
3. For checkboxes, return "true" or "false"
4. For numbers, return the numeric value
5. If unclear or ambiguous, set needs_clarification to true
6. If the user's answer doesn't match valid options, set needs_clarification to true

Extract now:"""

        return prompt

    def _parse_json_from_text(self, text: str) -> Optional[Dict[str, Any]]:
        """Best-effort JSON extraction from model output.

        Handles code fences and extra surrounding text.
        """
        # Strip markdown code fences if present
        fenced_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
        if fenced_match:
            text = fenced_match.group(1).strip()

        # Try direct JSON parse
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        # Fallback: extract first JSON object in text
        obj_match = re.search(r"(\{.*\})", text, re.DOTALL)
        if obj_match:
            try:
                return json.loads(obj_match.group(1))
            except json.JSONDecodeError:
                return None

        return None

    def chat(
        self,
        message: str,
        conversation_history: List[Dict[str, str]]
    ) -> str:
        """General chat with Gemini (for clarifications, help, etc.).

        Args:
            message: User's message
            conversation_history: Previous conversation messages

        Returns:
            Gemini's response

        Raises:
            GeminiAPIException: If API call fails
        """
        try:
            # Build context from conversation history
            context = "Conversation history:\n"
            for msg in conversation_history[-5:]:  # Last 5 messages for context
                role = "User" if msg["role"] == "user" else "Assistant"
                context += f"{role}: {msg['content']}\n"

            prompt = f"""{context}

You are a helpful assistant helping someone fill out a form.
Respond to their message in a friendly, clear way.

User: {message}
Assistant:"""

            response = self.model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=0.8,
                    max_output_tokens=200
                )
            )

            return response.text.strip()

        except Exception as e:
            logger.error(f"Failed to chat: {str(e)}")
            raise GeminiAPIException(f"Chat failed: {str(e)}")
