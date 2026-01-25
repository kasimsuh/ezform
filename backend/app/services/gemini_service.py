import google.generativeai as genai
from typing import List, Dict, Any, Optional
import logging
import json
import re
import asyncio
from concurrent.futures import ThreadPoolExecutor
from app.core.config import get_settings
from app.core.exceptions import GeminiAPIException
from app.services.text_number_utils import (
    extract_number_from_text,
    fuzzy_match_option,
)

logger = logging.getLogger(__name__)
settings = get_settings()

# Thread pool for running sync Gemini calls without blocking
_executor = ThreadPoolExecutor(max_workers=4)

# Patterns that indicate user is asking a question, not providing an answer
QUESTION_PATTERNS = [
    r"what (are|is|do|can|should)",
    r"can you (tell|show|explain|help)",
    r"how (do|can|should)",
    r"which (one|option)",
    r"tell me (about|the|more)",
    r"explain",
    r"help me",
    r"i don't (know|understand)",
    r"what('s| is) (this|that)",
    r"options",
    r"\?$",  # Ends with question mark
]

# Template questions for common field types
QUESTION_TEMPLATES = {
    "text": "Please enter your {label}.",
    "checkbox": "Would you like to check '{label}'? Say yes or no.",
    "radio": "For {label}, please choose one of the following options: {options}. Which one would you like?",
    "dropdown": "For {label}, your options are: {options}. Which one would you like?",
    "date": "What date would you like for {label}? For example, January 15, 2024.",
    "number": "Please enter the number for {label}.",
    "signature": "Please type your name to sign for {label}.",
}


def _clean_option_for_display(option: str) -> str:
    """Clean option value for user-friendly display.

    Example: "st._george" -> "St. George"
             "scarborough_utsc" -> "Scarborough Utsc"
    """
    # Replace underscores and dots with spaces
    cleaned = option.replace("_", " ").replace(".", " ")
    # Remove extra spaces
    cleaned = " ".join(cleaned.split())
    # Title case
    cleaned = cleaned.title()
    return cleaned


def _format_options_for_speech(options: List[str]) -> str:
    """Format options in a speech-friendly numbered list.

    Example: ["st._george", "scarborough_utsc"]
    Returns: "Option 1: St. George. Option 2: Scarborough Utsc"
    """
    if not options:
        return ""

    formatted = []
    for i, opt in enumerate(options, 1):
        display_opt = _clean_option_for_display(opt)
        formatted.append(f"Option {i}: {display_opt}")

    return ". ".join(formatted)


class GeminiService:
    """Service for interacting with Google Gemini API."""

    def __init__(self):
        """Initialize Gemini service with API key."""
        try:
            genai.configure(api_key=settings.gemini_api_key)
            self.model = genai.GenerativeModel(settings.gemini_model)
            self._question_cache: Dict[str, str] = {}
            logger.info(f"Gemini service initialized with model: {settings.gemini_model}")
        except Exception as e:
            logger.error(f"Failed to initialize Gemini service: {str(e)}")
            raise GeminiAPIException(f"Failed to initialize Gemini: {str(e)}")

    def _is_user_asking_question(self, message: str) -> bool:
        """Check if the user is asking a question rather than providing an answer."""
        message_lower = message.lower().strip()

        for pattern in QUESTION_PATTERNS:
            if re.search(pattern, message_lower):
                return True

        return False

    def _get_template_question(
        self,
        field_type: str,
        field_label: str,
        options: Optional[List[str]] = None
    ) -> str:
        """Get a template-based question (instant, no API call)."""
        template = QUESTION_TEMPLATES.get(field_type, QUESTION_TEMPLATES["text"])
        options_str = _format_options_for_speech(options) if options else ""
        return template.format(label=field_label, options=options_str)

    def generate_question(
        self,
        field_name: str,
        field_type: str,
        field_label: str,
        field_required: bool,
        options: Optional[List[str]] = None,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        use_ai: bool = True
    ) -> str:
        """Generate a conversational question for a form field."""
        # Check cache first
        cache_key = f"{field_type}:{field_label}:{','.join(options or [])}"
        if cache_key in self._question_cache:
            return self._question_cache[cache_key]

        # Use template for faster response
        if not use_ai:
            return self._get_template_question(field_type, field_label, options)

        try:
            prompt = f"""You are a friendly assistant helping someone fill out a form using voice.
The question will be read aloud by text-to-speech, so make it clear and easy to listen to.

Generate a conversational question for this field:
- Field name: {field_label}
- Field type: {field_type}
- Required: {'Yes' if field_required else 'No (optional)'}
"""
            if options:
                options_formatted = _format_options_for_speech(options)
                prompt += f"- Available options (read them out clearly): {options_formatted}\n"

            prompt += """
Rules:
- Keep it conversational and friendly
- If there are options, READ OUT each option clearly with its number (e.g., "Option 1: Choice A, Option 2: Choice B")
- This will be spoken aloud, so avoid abbreviations
- Do NOT use JSON or any special formatting
- The question MUST end with a question mark (?)

Question:"""

            response = self.model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=0.7,
                    max_output_tokens=150
                )
            )

            # Check if response was blocked or empty
            if not response.candidates:
                logger.warning(f"No candidates in Gemini response for '{field_name}', using template")
                return self._get_template_question(field_type, field_label, options)

            # Check for blocked content
            candidate = response.candidates[0]
            if hasattr(candidate, 'finish_reason') and candidate.finish_reason not in (None, 1, 'STOP'):
                logger.warning(f"Gemini response blocked for '{field_name}' (reason: {candidate.finish_reason}), using template")
                return self._get_template_question(field_type, field_label, options)

            try:
                question = response.text.strip()
            except ValueError as e:
                # response.text raises ValueError if blocked
                logger.warning(f"Could not get response text for '{field_name}': {e}, using template")
                return self._get_template_question(field_type, field_label, options)

            if not question:
                logger.warning(f"Empty response for '{field_name}', using template")
                return self._get_template_question(field_type, field_label, options)

            # Clean any accidental JSON or formatting
            question = self._clean_response_text(question)

            # Validate the question is complete (should end with ? or . and be reasonable length)
            if not self._is_valid_question(question, field_label):
                logger.warning(f"Invalid/incomplete AI question for '{field_name}': '{question}', using template")
                return self._get_template_question(field_type, field_label, options)

            self._question_cache[cache_key] = question
            logger.info(f"Generated question for '{field_name}': {question}")
            return question

        except Exception as e:
            logger.error(f"Failed to generate question: {str(e)}")
            return self._get_template_question(field_type, field_label, options)

    def _is_valid_question(self, question: str, field_label: str) -> bool:
        """Check if a generated question is valid and complete."""
        if not question:
            return False

        # Question should be at least 10 characters
        if len(question) < 10:
            return False

        # Question should end with proper punctuation
        if not question.rstrip().endswith(('?', '.', ':', '!')):
            return False

        # Check for obvious truncation patterns
        truncation_patterns = [
            'would you like',
            'can you',
            'please',
            'what is your',
            'could you',
        ]
        question_lower = question.lower().rstrip()
        for pattern in truncation_patterns:
            if question_lower.endswith(pattern):
                return False

        return True

    def extract_answer(
        self,
        user_message: str,
        field_name: str,
        field_type: str,
        options: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Extract structured answer from user's natural language response."""

        # First, check if user is asking a question instead of answering
        if self._is_user_asking_question(user_message):
            return {
                "value": None,
                "confidence": "low",
                "needs_clarification": True,
                "clarification_question": self._generate_help_response(field_name, field_type, options)
            }

        # Try simple extraction first (instant, no API call)
        simple_result = self._try_simple_extraction(user_message, field_type, options, field_name)
        if simple_result:
            logger.info(f"Simple extraction for '{field_name}': {simple_result['value']}")
            return simple_result

        # Use AI for complex extraction
        try:
            prompt = f"""Extract the user's answer for a form field.

User said: "{user_message}"
Field: {field_name}
Field type: {field_type}
"""
            if options:
                prompt += f"Valid options: {', '.join(options)}\n"

            prompt += """
Task: Extract ONLY the relevant value from what the user said.

Rules:
- Return ONLY a simple JSON object, nothing else
- For checkboxes: use "Yes" or "Off"
- For dropdowns/radio: use the exact option text
- For text: extract the relevant text value
- For dates: use the date mentioned
- If unclear, set needs_clarification to true

Return this exact JSON format (no markdown, no code blocks):
{"value": "the extracted value", "confidence": "high", "needs_clarification": false}

JSON response:"""

            response = self.model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=0.1,
                    max_output_tokens=150
                )
            )

            if not response.candidates or not response.text:
                return {
                    "value": user_message.strip(),
                    "confidence": "low",
                    "needs_clarification": False
                }

            result_text = response.text.strip()
            result = self._parse_json_response(result_text)

            if result and "value" in result:
                # Clean the extracted value
                result["value"] = self._clean_extracted_value(result.get("value", ""))
                logger.info(f"AI extraction for '{field_name}': {result['value']}")
                return result

            # Fallback: use cleaned message as value
            return {
                "value": user_message.strip(),
                "confidence": "medium",
                "needs_clarification": False
            }

        except Exception as e:
            logger.error(f"Failed to extract answer: {str(e)}")
            return {
                "value": user_message.strip(),
                "confidence": "low",
                "needs_clarification": False
            }

    def _generate_help_response(
        self,
        field_name: str,
        field_type: str,
        options: Optional[List[str]] = None
    ) -> str:
        """Generate a helpful response when user asks a question."""
        if options:
            options_list = ", ".join(options)
            return f"For {field_name}, you can choose from these options: {options_list}. Which would you like?"

        if field_type == "checkbox":
            return f"This is a checkbox for '{field_name}'. Would you like me to check it? Just say yes or no."

        if field_type == "date":
            return f"Please provide a date for {field_name}. You can say it naturally, like 'January 15, 2024'."

        if field_type == "number":
            return f"Please provide a number for {field_name}."

        return f"Please provide your {field_name}. What would you like to enter?"

    def _try_simple_extraction(
        self,
        user_message: str,
        field_type: str,
        options: Optional[List[str]] = None,
        field_name: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """Try to extract answer without AI for simple/obvious responses."""
        message_lower = user_message.lower().strip()
        message_clean = user_message.strip()

        # Check if field name suggests it should contain a number
        numeric_field_keywords = ['age', 'number', 'amount', 'quantity', 'count', 'total', 'year', 'phone', 'zip']
        field_name_lower = (field_name or '').lower()
        is_numeric_field = any(keyword in field_name_lower for keyword in numeric_field_keywords)

        # Checkbox: yes/no responses
        if field_type == "checkbox":
            yes_words = ("yes", "yeah", "yep", "sure", "ok", "okay", "yea", "y", "true", "check", "checked", "select")
            no_words = ("no", "nope", "nah", "n", "false", "uncheck", "unchecked", "skip", "none", "don't", "dont")

            if any(word == message_lower or message_lower.startswith(word + " ") for word in yes_words):
                return {"value": "Yes", "confidence": "high", "needs_clarification": False}
            if any(word == message_lower or message_lower.startswith(word + " ") for word in no_words):
                return {"value": "Off", "confidence": "high", "needs_clarification": False}

        # Dropdown/Radio: match to options
        if field_type in ("dropdown", "radio") and options:
            # Exact match
            for opt in options:
                if opt.lower() == message_lower:
                    return {"value": opt, "confidence": "high", "needs_clarification": False}

            # Partial match (option contained in message)
            for opt in options:
                if opt.lower() in message_lower:
                    return {"value": opt, "confidence": "high", "needs_clarification": False}

            # Fuzzy match with number normalization (handles "Choice two" -> "Choice 2")
            fuzzy_result = fuzzy_match_option(message_clean, options)
            if fuzzy_result:
                return {"value": fuzzy_result, "confidence": "high", "needs_clarification": False}

            # Numeric selection (handles both "2" and "two")
            selection_num = extract_number_from_text(message_clean)
            if selection_num and selection_num.isdigit():
                idx = int(selection_num) - 1
                if 0 <= idx < len(options):
                    return {"value": options[idx], "confidence": "high", "needs_clarification": False}

        # Text: use as-is if it looks like an answer (not a question)
        if field_type == "text":
            if len(message_clean) >= 2 and not self._is_user_asking_question(user_message):
                # For text fields with numeric names (like "Age"), try to convert word numbers
                if is_numeric_field:
                    extracted_num = extract_number_from_text(user_message)
                    if extracted_num:
                        return {"value": extracted_num, "confidence": "high", "needs_clarification": False}
                return {"value": message_clean, "confidence": "high", "needs_clarification": False}

        # Number: extract numeric value (handles both "25" and "twenty-five")
        if field_type == "number":
            extracted_num = extract_number_from_text(user_message)
            if extracted_num:
                return {"value": extracted_num, "confidence": "high", "needs_clarification": False}

        return None

    def _parse_json_response(self, text: str) -> Optional[Dict[str, Any]]:
        """Parse JSON from AI response, handling various formats."""
        if not text:
            return None

        # Remove markdown code blocks
        text = re.sub(r'```json\s*', '', text)
        text = re.sub(r'```\s*', '', text)
        text = text.strip()

        # Try direct parse
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        # Try to find JSON object in text
        json_match = re.search(r'\{[^{}]*\}', text)
        if json_match:
            try:
                return json.loads(json_match.group())
            except json.JSONDecodeError:
                pass

        # Try to find JSON with nested braces
        json_match = re.search(r'\{.*\}', text, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group())
            except json.JSONDecodeError:
                pass

        return None

    def _clean_extracted_value(self, value: Any) -> str:
        """Clean extracted value, removing any JSON artifacts."""
        if value is None:
            return ""

        value_str = str(value).strip()

        # Remove JSON-like artifacts
        value_str = re.sub(r'^[`\'"]+|[`\'"]+$', '', value_str)
        value_str = re.sub(r'```json\s*', '', value_str)
        value_str = re.sub(r'```\s*', '', value_str)
        value_str = re.sub(r'^\{.*"value"\s*:\s*["\']?', '', value_str)
        value_str = re.sub(r'["\']?\s*[,}].*$', '', value_str)

        return value_str.strip()

    def _clean_response_text(self, text: str) -> str:
        """Clean AI response text, removing any formatting artifacts."""
        if not text:
            return ""

        # Remove markdown code blocks
        text = re.sub(r'```[\s\S]*?```', '', text)
        text = re.sub(r'`[^`]*`', '', text)

        # Remove JSON artifacts
        if text.strip().startswith('{'):
            # Try to extract just the value if it's JSON
            try:
                data = json.loads(text)
                if isinstance(data, dict) and 'value' in data:
                    return str(data['value'])
            except:
                pass

        return text.strip()

    async def extract_answer_async(
        self,
        user_message: str,
        field_name: str,
        field_type: str,
        options: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Async version of extract_answer."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            _executor,
            lambda: self.extract_answer(user_message, field_name, field_type, options)
        )

    async def generate_question_async(
        self,
        field_name: str,
        field_type: str,
        field_label: str,
        field_required: bool,
        options: Optional[List[str]] = None
    ) -> str:
        """Async version of generate_question."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            _executor,
            lambda: self.generate_question(
                field_name, field_type, field_label, field_required, options
            )
        )


# Global service instance
_gemini_service: Optional[GeminiService] = None


def get_gemini_service() -> GeminiService:
    """Get or create the global Gemini service instance."""
    global _gemini_service
    if _gemini_service is None:
        _gemini_service = GeminiService()
    return _gemini_service
