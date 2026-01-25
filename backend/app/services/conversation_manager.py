from typing import Dict, Any, List, Optional
import logging
import asyncio
from app.models.schemas import FormField
from app.services.gemini_service import GeminiService, get_gemini_service
from app.core.session import session_manager
from app.core.exceptions import ConversationException, SessionNotFoundException

logger = logging.getLogger(__name__)


class ConversationManager:
    """Optimized conversation flow orchestrator for form filling."""

    def __init__(self):
        self.gemini_service = get_gemini_service()
        self._pre_generated_questions: Dict[str, Dict[str, str]] = {}

    def start_conversation(self, session_id: str) -> Dict[str, Any]:
        """Start a new conversation session."""
        try:
            session = session_manager.get_session(session_id)
            fields = session["fields"]

            if not fields:
                raise ConversationException("No fields found in form")

            first_field = fields[0]

            # Pre-generate all questions for this session using templates (instant)
            self._pre_generate_questions(session_id, fields)

            # Generate the first question (use AI for first question for better UX)
            first_question = self._generate_greeting_and_question(first_field)

            session_manager.add_to_conversation_history(
                session_id, "assistant", first_question
            )

            return {
                "session_id": session_id,
                "first_question": first_question,
                "field_context": {
                    "current_field": first_field.name,
                    "field_label": first_field.label,
                    "field_type": first_field.type.value,
                    "required": first_field.required
                },
                "progress": f"1/{len(fields)}"
            }

        except SessionNotFoundException:
            raise
        except Exception as e:
            logger.error(f"Failed to start conversation: {str(e)}")
            raise ConversationException(f"Failed to start conversation: {str(e)}")

    def _pre_generate_questions(self, session_id: str, fields: List[FormField]) -> None:
        """Pre-generate questions for all fields using templates (instant)."""
        questions = {}
        for field in fields:
            field_type = field.type.value if hasattr(field.type, 'value') else str(field.type)
            questions[field.name] = self.gemini_service._get_template_question(
                field_type,
                field.label or field.name,
                field.options
            )
        self._pre_generated_questions[session_id] = questions
        logger.info(f"Pre-generated {len(questions)} questions for session {session_id}")

    def _get_question_for_field(self, session_id: str, field: FormField, use_ai: bool = True) -> str:
        """Get question for a field, using pre-generated or AI."""
        # Try pre-generated first
        if session_id in self._pre_generated_questions:
            if field.name in self._pre_generated_questions[session_id]:
                return self._pre_generated_questions[session_id][field.name]

        # Fall back to generating
        field_type = field.type.value if hasattr(field.type, 'value') else str(field.type)
        return self.gemini_service.generate_question(
            field.name,
            field_type,
            field.label or field.name,
            field.required,
            field.options,
            use_ai=use_ai
        )

    def process_user_message(
        self,
        session_id: str,
        user_message: str
    ) -> Dict[str, Any]:
        """Process user's message and generate response.

        Optimized with:
        - Simple extraction for obvious answers (no AI call)
        - Pre-generated questions (no AI call for next question)
        - Reduced token limits
        """
        try:
            session = session_manager.get_session(session_id)

            session_manager.add_to_conversation_history(
                session_id, "user", user_message
            )

            current_index = session["current_field_index"]
            fields = session["fields"]

            if current_index >= len(fields):
                session_manager.mark_completed(session_id)
                return {
                    "confirmation": "Thank you! We've completed the entire form.",
                    "next_question": None,
                    "field_context": None,
                    "progress": f"{len(fields)}/{len(fields)}",
                    "completed": True,
                    "message": "You can now download your completed form."
                }

            current_field = fields[current_index]
            field_type = current_field.type.value if hasattr(current_field.type, 'value') else str(current_field.type)

            # Extract answer (optimized - tries simple extraction first)
            extraction_result = self.gemini_service.extract_answer(
                user_message,
                current_field.name,
                field_type,
                current_field.options
            )

            # Ensure extraction_result has required keys
            if not isinstance(extraction_result, dict):
                extraction_result = {"value": str(extraction_result), "confidence": "low", "needs_clarification": False}

            if "value" not in extraction_result:
                extraction_result["value"] = user_message

            # Check if clarification is needed
            if extraction_result.get("needs_clarification", False):
                clarification_question = extraction_result.get(
                    "clarification_question",
                    "I'm sorry, I didn't quite understand that. Could you please rephrase?"
                )

                session_manager.add_to_conversation_history(
                    session_id, "assistant", clarification_question
                )

                return {
                    "confirmation": None,
                    "next_question": clarification_question,
                    "field_context": {
                        "current_field": current_field.name,
                        "field_label": current_field.label,
                        "field_type": field_type,
                        "required": current_field.required
                    },
                    "progress": f"{current_index + 1}/{len(fields)}",
                    "completed": False
                }

            # Store the extracted value (cleaned)
            extracted_value = extraction_result.get("value", user_message)

            # Clean any JSON artifacts from the value
            extracted_value = self._clean_value(extracted_value)

            session_manager.store_field_data(
                session_id,
                current_field.name,
                extracted_value
            )

            # Generate user-friendly confirmation based on field type
            field_label = current_field.label or current_field.name
            confirmation = self._generate_confirmation(field_type, field_label, extracted_value)

            # Move to next field
            next_index = current_index + 1
            session_manager.update_session(
                session_id,
                {"current_field_index": next_index}
            )

            if next_index >= len(fields):
                session_manager.mark_completed(session_id)

                final_message = f"{confirmation} Thank you! We've completed the entire form. You can now download your filled form."
                session_manager.add_to_conversation_history(
                    session_id, "assistant", final_message
                )

                return {
                    "confirmation": confirmation,
                    "next_question": None,
                    "field_context": None,
                    "progress": f"{len(fields)}/{len(fields)}",
                    "completed": True,
                    "message": "You can now download your completed form."
                }

            # Get next question (use pre-generated for speed)
            next_field = fields[next_index]
            next_field_type = next_field.type.value if hasattr(next_field.type, 'value') else str(next_field.type)

            # Use pre-generated question (instant) or generate with AI
            next_question = self._get_question_for_field(session_id, next_field, use_ai=True)

            combined_message = f"{confirmation} {next_question}"
            session_manager.add_to_conversation_history(
                session_id, "assistant", combined_message
            )

            return {
                "confirmation": confirmation,
                "next_question": next_question,
                "field_context": {
                    "current_field": next_field.name,
                    "field_label": next_field.label,
                    "field_type": next_field_type,
                    "required": next_field.required
                },
                "progress": f"{next_index + 1}/{len(fields)}",
                "completed": False
            }

        except SessionNotFoundException:
            raise
        except Exception as e:
            logger.error(f"Failed to process message: {str(e)}")
            raise ConversationException(f"Failed to process message: {str(e)}")

    async def process_user_message_async(
        self,
        session_id: str,
        user_message: str
    ) -> Dict[str, Any]:
        """Async version of process_user_message for better concurrency."""
        # Run in thread pool to not block event loop
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            lambda: self.process_user_message(session_id, user_message)
        )

    def get_session_status(self, session_id: str) -> Dict[str, Any]:
        """Get current status of a conversation session."""
        session = session_manager.get_session(session_id)

        fields = session["fields"]
        collected_data = session["collected_data"]
        current_index = session["current_field_index"]

        completed_fields = list(collected_data.keys())
        remaining_fields = [field.name for field in fields[current_index:]]

        return {
            "session_id": session_id,
            "progress": f"{len(completed_fields)}/{len(fields)}",
            "completed_fields": completed_fields,
            "remaining_fields": remaining_fields,
            "completed": session["completed"],
            "total_fields": len(fields)
        }

    def _generate_greeting_and_question(self, first_field: FormField) -> str:
        """Generate greeting message and first question."""
        greeting = "Hi! I'm here to help you fill out this form. Let's do this together, one step at a time."

        field_type = first_field.type.value if hasattr(first_field.type, 'value') else str(first_field.type)

        first_question = self.gemini_service.generate_question(
            first_field.name,
            field_type,
            first_field.label or first_field.name,
            first_field.required,
            first_field.options,
            use_ai=True  # Use AI for first question for better UX
        )

        return f"{greeting} {first_question}"

    def cleanup_session(self, session_id: str) -> None:
        """Clean up pre-generated questions for a session."""
        if session_id in self._pre_generated_questions:
            del self._pre_generated_questions[session_id]

    def _clean_value(self, value: Any) -> str:
        """Clean any JSON or formatting artifacts from extracted value."""
        import re
        import json

        if value is None:
            return ""

        value_str = str(value).strip()

        # Remove markdown code blocks
        value_str = re.sub(r'```json\s*', '', value_str)
        value_str = re.sub(r'```\s*', '', value_str)
        value_str = re.sub(r'`', '', value_str)

        # If it looks like JSON, try to extract the value
        if value_str.startswith('{'):
            try:
                data = json.loads(value_str)
                if isinstance(data, dict) and 'value' in data:
                    return str(data['value']).strip()
            except:
                pass

        # Remove any remaining JSON-like patterns
        value_str = re.sub(r'^\{.*"value"\s*:\s*["\']?', '', value_str)
        value_str = re.sub(r'["\']?\s*[,}].*$', '', value_str)

        return value_str.strip()

    def _generate_confirmation(self, field_type: str, field_label: str, value: str) -> str:
        """Generate a user-friendly confirmation message."""
        if field_type == "checkbox":
            if value == "Yes":
                return f"Great! I've checked the box for '{field_label}'."
            else:
                return f"Okay, I've left '{field_label}' unchecked."

        if field_type in ("dropdown", "radio"):
            return f"Perfect! I've selected '{value}' for {field_label}."

        if field_type == "date":
            return f"Got it! I've recorded the date as {value}."

        if field_type == "number":
            return f"Got it! I've entered {value} for {field_label}."

        # Default for text and other types
        return f"Got it! I've recorded your {field_label.lower()} as '{value}'."


# Global conversation manager instance
conversation_manager = ConversationManager()
