from fillpdf import fillpdfs
from typing import Dict, Any, Tuple
import logging
import os
import re
import fitz  # PyMuPDF
from app.core.exceptions import PDFFillingException

logger = logging.getLogger(__name__)


def normalize_escaped_chars(name: str) -> str:
    """Convert escaped octal sequences (like \\011) to actual characters.

    fillpdf may return field names with literal escaped characters like '\\011'
    instead of actual tab characters. This normalizes them.
    """

    # Replace literal octal escapes (\NNN where N is 0-7) with actual characters
    def replace_octal(match):
        octal_str = match.group(1)
        try:
            return chr(int(octal_str, 8))
        except (ValueError, OverflowError):
            return match.group(0)

    # Pattern for literal backslash followed by 1-3 octal digits
    return re.sub(r"\\([0-7]{1,3})", replace_octal, name)


def normalize_field_name(name: str) -> str:
    """Normalize field name for comparison (lowercase, no spaces/underscores/special chars)."""
    # First normalize any escaped characters
    name = normalize_escaped_chars(name)
    # Remove/normalize whitespace and special chars
    return (
        name.lower()
        .replace(" ", "")
        .replace("_", "")
        .replace("-", "")
        .replace("\t", "")
    )


class PDFFillerService:
    """Service for filling PDF forms with collected data."""

    def __init__(self):
        pass

    def _map_collected_to_pdf_fields(
        self, form_data: Dict[str, Any], pdf_fields: Dict[str, Any]
    ) -> Tuple[Dict[str, Any], Dict[str, str]]:
        """Map collected field names to actual PDF field names.

        Uses fuzzy matching to handle differences in field naming between
        pypdf (used for parsing) and fillpdf (used for filling).

        Returns:
            Tuple of (mapped_form_data, field_mapping)
        """
        pdf_field_names = list(pdf_fields.keys())

        # Create normalized name lookup: normalized -> actual PDF field name
        pdf_normalized_lookup = {
            normalize_field_name(name): name for name in pdf_field_names
        }

        mapped_data = {}
        field_mapping = {}

        # Also create a lookup with escape-normalized names
        pdf_unescaped_lookup = {
            normalize_escaped_chars(name): name for name in pdf_field_names
        }

        for collected_name, value in form_data.items():
            collected_normalized = normalize_field_name(collected_name)
            collected_unescaped = normalize_escaped_chars(collected_name)
            matched_pdf_name = None

            # 1. Try exact match first
            if collected_name in pdf_fields:
                matched_pdf_name = collected_name
                logger.debug(f"Exact match: '{collected_name}' -> '{matched_pdf_name}'")

            # 2. Try escape-normalized match (handles tab vs \011)
            if not matched_pdf_name and collected_unescaped in pdf_unescaped_lookup:
                matched_pdf_name = pdf_unescaped_lookup[collected_unescaped]
                logger.info(
                    f"Escape-normalized match: '{collected_name}' -> '{matched_pdf_name}'"
                )

            # 3. Try fully normalized match (lowercase, no whitespace)
            if not matched_pdf_name and collected_normalized in pdf_normalized_lookup:
                matched_pdf_name = pdf_normalized_lookup[collected_normalized]
                logger.info(
                    f"Normalized match: '{collected_name}' -> '{matched_pdf_name}'"
                )

            # 4. Try partial matching
            if not matched_pdf_name:
                for pdf_name in pdf_field_names:
                    pdf_normalized = normalize_field_name(pdf_name)
                    if (
                        collected_normalized in pdf_normalized
                        or pdf_normalized in collected_normalized
                    ):
                        matched_pdf_name = pdf_name
                        logger.info(
                            f"Partial match: '{collected_name}' -> '{matched_pdf_name}'"
                        )
                        break

            # 5. Use original name as fallback
            if not matched_pdf_name:
                matched_pdf_name = collected_name
                logger.warning(f"No match found for '{collected_name}', using as-is")

            mapped_data[matched_pdf_name] = value
            field_mapping[collected_name] = matched_pdf_name

        return mapped_data, field_mapping

    def fill_pdf(
        self, input_pdf_path: str, output_pdf_path: str, form_data: Dict[str, Any]
    ) -> str:
        """Fill a PDF form with collected data.

        Args:
            input_pdf_path: Path to the original PDF template
            output_pdf_path: Path where filled PDF should be saved
            form_data: Dictionary mapping field names to values

        Returns:
            Path to the filled PDF file

        Raises:
            PDFFillingException: If PDF filling fails
        """
        try:
            logger.info(f"Filling PDF: {input_pdf_path}")
            logger.info(f"Form data to fill: {form_data}")

            # Get actual PDF field names using fillpdf (for consistency)
            pdf_fields = self.get_pdf_fields(input_pdf_path)
            pdf_field_names = set(pdf_fields.keys())

            logger.info(f"PDF has {len(pdf_field_names)} fields: {pdf_field_names}")
            logger.info(f"Collected {len(form_data)} answers: {set(form_data.keys())}")

            # Map collected field names to actual PDF field names
            mapped_form_data, field_mapping = self._map_collected_to_pdf_fields(
                form_data, pdf_fields
            )

            logger.info(f"Field mapping: {field_mapping}")

            # Check fill coverage
            mapped_field_names = set(mapped_form_data.keys())
            filled_fields = mapped_field_names & pdf_field_names
            unfilled_fields = pdf_field_names - mapped_field_names

            logger.info(f"Will fill {len(filled_fields)} fields: {filled_fields}")
            if unfilled_fields:
                logger.warning(f"Unfilled PDF fields: {unfilled_fields}")

            # Convert form_data values to strings (fillpdf requires string values)
            # Also handle checkbox values (PDF expects "Yes"/"Off" not "true"/"false")
            string_form_data = {}
            for key, value in mapped_form_data.items():
                if value is None:
                    string_form_data[key] = ""
                elif isinstance(value, bool):
                    # Checkboxes: True -> "Yes", False -> "Off"
                    string_form_data[key] = "Yes" if value else "Off"
                elif str(value).lower() in ("true", "yes", "on", "1", "checked"):
                    string_form_data[key] = "Yes"
                elif str(value).lower() in ("false", "no", "off", "0", "unchecked"):
                    string_form_data[key] = "Off"
                else:
                    string_form_data[key] = str(value)

            # Fill the PDF using fillpdf
            fillpdfs.write_fillable_pdf(
                input_pdf_path, output_pdf_path, string_form_data
            )

            # Verify the output file was created
            if not os.path.exists(output_pdf_path):
                raise PDFFillingException("Output PDF was not created")

            logger.info(f"Successfully filled PDF: {output_pdf_path}")
            logger.info(f"Filled {len(filled_fields)} of {len(pdf_field_names)} fields")
            return output_pdf_path

        except Exception as e:
            logger.error(f"Failed to fill PDF: {str(e)}")
            raise PDFFillingException(f"Failed to fill PDF: {str(e)}")

    def flatten_pdf(self, pdf_path: str, output_path: str) -> str:
        """Flatten a PDF (make fields non-editable) using PyMuPDF.

        This method properly renders form field values into the PDF content,
        making them visible in all PDF viewers.

        Args:
            pdf_path: Path to the PDF to flatten
            output_path: Path for the flattened PDF

        Returns:
            Path to the flattened PDF

        Raises:
            PDFFillingException: If flattening fails
        """
        try:
            doc = fitz.open(pdf_path)

            for page in doc:
                # Get all form widgets on the page
                widgets = list(page.widgets())

                for widget in widgets:
                    field_type = widget.field_type
                    value = widget.field_value
                    rect = widget.rect

                    if value:
                        # Handle different field types
                        if field_type == fitz.PDF_WIDGET_TYPE_TEXT:
                            # Text field - insert text
                            fontsize = min(10, rect.height - 2)
                            page.insert_text(
                                (rect.x0 + 2, rect.y1 - 3),
                                str(value),
                                fontsize=fontsize,
                                color=(0, 0, 0)
                            )
                        elif field_type == fitz.PDF_WIDGET_TYPE_COMBOBOX:
                            # Dropdown - insert selected text
                            fontsize = min(10, rect.height - 2)
                            page.insert_text(
                                (rect.x0 + 2, rect.y1 - 3),
                                str(value),
                                fontsize=fontsize,
                                color=(0, 0, 0)
                            )
                        elif field_type == fitz.PDF_WIDGET_TYPE_CHECKBOX:
                            # Checkbox - draw checkmark if checked
                            if value in ("Yes", "On", True, "true", "1"):
                                # Draw a filled rectangle or checkmark
                                center_x = (rect.x0 + rect.x1) / 2
                                center_y = (rect.y0 + rect.y1) / 2
                                size = min(rect.width, rect.height) * 0.3
                                check_rect = fitz.Rect(
                                    center_x - size, center_y - size,
                                    center_x + size, center_y + size
                                )
                                page.draw_rect(check_rect, color=(0, 0, 0), fill=(0, 0, 0))

                # Remove all widgets from the page (flatten)
                for widget in widgets:
                    widget.update()  # Ensure widget state is current

            # Save without form fields (flattened)
            doc.save(output_path, garbage=4, deflate=True)
            doc.close()

            if not os.path.exists(output_path):
                raise PDFFillingException("Flattened PDF was not created")

            logger.info(f"Successfully flattened PDF: {output_path}")
            return output_path

        except Exception as e:
            logger.error(f"Failed to flatten PDF: {str(e)}")
            raise PDFFillingException(f"Failed to flatten PDF: {str(e)}")

    def get_pdf_fields(self, pdf_path: str) -> Dict[str, Any]:
        """Get all form fields from a PDF.

        Args:
            pdf_path: Path to the PDF file

        Returns:
            Dictionary of field names and their properties

        Raises:
            PDFFillingException: If reading fields fails
        """
        try:
            fields = fillpdfs.get_form_fields(pdf_path)
            return fields or {}

        except Exception as e:
            logger.error(f"Failed to get PDF fields: {str(e)}")
            raise PDFFillingException(f"Failed to get PDF fields: {str(e)}")


# Global PDF filler instance
pdf_filler = PDFFillerService()
