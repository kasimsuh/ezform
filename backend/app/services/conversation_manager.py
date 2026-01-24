from typing import Dict, Any, List, Optional
import logging
from app.models.schemas import FormField
from app.services.gemini_service import GeminiService
from app.core.session import session_manager
from app.core.exceptions import ConversationException, SessionNotFoundException

logger = logging.getLogger(__name__)


class ConversationManager:
    """Orchestrates the conversation flow for form filling."""

    def __init__(self):
        self.gemini_service = GeminiService()

    def start_conversation(self, session_id: str) -> Dict[str, Any]:
        """Start a new conversation session.

        Args:
            session_id: Session identifier

        Returns:
            Dictionary with first question and context

        Raises:
            SessionNotFoundException: If session doesn't exist
            ConversationException: If conversation start fails
        """
        try:
            session = session_manager.get_session(session_id)
            fields = session["fields"]

            if not fields:
                raise ConversationException("No fields found in form")

            # Get the first field
            first_field = fields[0]

            # Generate the first question
            first_question = self._generate_greeting_and_question(first_field)

            # Add to conversation history
            session_manager.add_to_conversation_history(
                session_id,
                "assistant",
                first_question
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

    def process_user_message(
        self,
        session_id: str,
        user_message: str
    ) -> Dict[str, Any]:
        """Process user's message and generate response.

        Args:
            session_id: Session identifier
            user_message: User's message

        Returns:
            Dictionary with response and next steps

        Raises:
            SessionNotFoundException: If session doesn't exist
            ConversationException: If message processing fails
        """
        try:
            session = session_manager.get_session(session_id)

            # Add user message to conversation history
            session_manager.add_to_conversation_history(
                session_id,
                "user",
                user_message
            )

            # Get current field
            current_index = session["current_field_index"]
            fields = session["fields"]

            if current_index >= len(fields):
                # All fields completed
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

            # Extract answer from user message
            extraction_result = self.gemini_service.extract_answer(
                user_message,
                current_field.name,
                current_field.type.value,
                current_field.options
            )

            # Check if clarification is needed
            if extraction_result.get("needs_clarification", False):
                clarification_question = extraction_result.get(
                    "clarification_question",
                    "I'm sorry, I didn't quite understand that. Could you please rephrase?"
                )

                session_manager.add_to_conversation_history(
                    session_id,
                    "assistant",
                    clarification_question
                )

                return {
                    "confirmation": None,
                    "next_question": clarification_question,
                    "field_context": {
                        "current_field": current_field.name,
                        "field_label": current_field.label,
                        "field_type": current_field.type.value,
                        "required": current_field.required
                    },
                    "progress": f"{current_index + 1}/{len(fields)}",
                    "completed": False
                }

            # Store the extracted value
            extracted_value = extraction_result["value"]
            session_manager.store_field_data(
                session_id,
                current_field.name,
                extracted_value
            )

            # Generate confirmation
            confirmation = self.gemini_service.generate_confirmation(
                current_field.name,
                current_field.label or current_field.name,
                extracted_value
            )

            # Move to next field
            next_index = current_index + 1
            session_manager.update_session(
                session_id,
                {"current_field_index": next_index}
            )

            if next_index >= len(fields):
                # This was the last field
                session_manager.mark_completed(session_id)

                final_message = f"{confirmation} Thank you! We've completed the entire form. You can now download your filled form."

                session_manager.add_to_conversation_history(
                    session_id,
                    "assistant",
                    final_message
                )

                return {
                    "confirmation": confirmation,
                    "next_question": None,
                    "field_context": None,
                    "progress": f"{len(fields)}/{len(fields)}",
                    "completed": True,
                    "message": "You can now download your completed form."
                }

            # Generate next question
            next_field = fields[next_index]
            next_question = self.gemini_service.generate_question(
                next_field.name,
                next_field.type.value,
                next_field.label or next_field.name,
                next_field.required,
                next_field.options,
                session["conversation_history"]
            )

            combined_message = f"{confirmation} {next_question}"

            session_manager.add_to_conversation_history(
                session_id,
                "assistant",
                combined_message
            )

            return {
                "confirmation": confirmation,
                "next_question": next_question,
                "field_context": {
                    "current_field": next_field.name,
                    "field_label": next_field.label,
                    "field_type": next_field.type.value,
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

    def get_session_status(self, session_id: str) -> Dict[str, Any]:
        """Get current status of a conversation session.

        Args:
            session_id: Session identifier

        Returns:
            Dictionary with session status

        Raises:
            SessionNotFoundException: If session doesn't exist
        """
        session = session_manager.get_session(session_id)

        fields = session["fields"]
        collected_data = session["collected_data"]
        current_index = session["current_field_index"]

        completed_fields = list(collected_data.keys())
        remaining_fields = [
            field.name for field in fields[current_index:]
        ]

        return {
            "session_id": session_id,
            "progress": f"{len(completed_fields)}/{len(fields)}",
            "completed_fields": completed_fields,
            "remaining_fields": remaining_fields,
            "completed": session["completed"],
            "total_fields": len(fields)
        }

    def _generate_greeting_and_question(self, first_field: FormField) -> str:
        """Generate greeting message and first question.

        Args:
            first_field: First form field

        Returns:
            Combined greeting and question
        """
        greeting = "Hi! I'm here to help you fill out this form. Let's do this together, one step at a time."

        first_question = self.gemini_service.generate_question(
            first_field.name,
            first_field.type.value,
            first_field.label or first_field.name,
            first_field.required,
            first_field.options
        )

        return f"{greeting} {first_question}"


# Global conversation manager instance
conversation_manager = ConversationManager()
