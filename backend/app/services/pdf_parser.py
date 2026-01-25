from pypdf import PdfReader
from typing import List, Dict, Any, Optional
import logging
from app.core.exceptions import PDFParsingException
from app.models.schemas import FormField, FieldType

logger = logging.getLogger(__name__)


class PDFParserService:
    """Service for parsing PDF forms and extracting fillable fields."""

    def __init__(self):
        pass

    def parse_pdf(self, pdf_path: str) -> List[FormField]:
        """Parse a PDF file and extract all fillable form fields.

        Args:
            pdf_path: Path to the PDF file

        Returns:
            List of FormField objects

        Raises:
            PDFParsingException: If PDF parsing fails
        """
        try:
            reader = PdfReader(pdf_path)

            # Check if PDF has form fields
            if reader.get_fields() is None:
                logger.warning(f"No form fields found in PDF: {pdf_path}")
                return []

            fields = reader.get_fields()
            form_fields = []

            for field_name, field_data in fields.items():
                try:
                    form_field = self._convert_to_form_field(field_name, field_data)
                    if form_field:
                        form_fields.append(form_field)
                except Exception as e:
                    logger.error(f"Error parsing field {field_name}: {str(e)}")
                    continue

            logger.info(f"Parsed {len(form_fields)} fields from PDF: {pdf_path}")
            return form_fields

        except Exception as e:
            logger.error(f"Failed to parse PDF {pdf_path}: {str(e)}")
            raise PDFParsingException(f"Failed to parse PDF: {str(e)}")

    def _convert_to_form_field(
        self,
        field_name: str,
        field_data: Dict[str, Any]
    ) -> Optional[FormField]:
        """Convert PDF field data to FormField model.

        Args:
            field_name: Name of the field
            field_data: Raw field data from PDF

        Returns:
            FormField object or None if conversion fails
        """
        try:
            # Extract field type
            field_type = self._determine_field_type(field_data)

            # Extract field properties
            required = self._is_field_required(field_data)
            options = self._extract_field_options(field_data)
            default_value = self._extract_default_value(field_data)

            # Create human-readable label from field name
            label = self._create_label(field_name)

            return FormField(
                name=field_name,
                type=field_type,
                label=label,
                required=required,
                options=options,
                default_value=default_value,
                constraints=self._extract_constraints(field_data)
            )

        except Exception as e:
            logger.error(f"Failed to convert field {field_name}: {str(e)}")
            return None

    def _determine_field_type(self, field_data: Dict[str, Any]) -> FieldType:
        """Determine the type of a PDF form field.

        Args:
            field_data: Raw field data from PDF

        Returns:
            FieldType enum value
        """
        # PDF field type mapping
        field_type_str = field_data.get("/FT", "")

        if field_type_str == "/Tx":  # Text field
            return FieldType.TEXT
        elif field_type_str == "/Btn":  # Button (checkbox or radio)
            # Check if it's a checkbox or radio button
            field_flags = field_data.get("/Ff", 0)
            if field_flags & 32768:  # Radio button flag
                return FieldType.RADIO
            else:
                return FieldType.CHECKBOX
        elif field_type_str == "/Ch":  # Choice field (dropdown)
            return FieldType.DROPDOWN
        elif field_type_str == "/Sig":  # Signature field
            return FieldType.SIGNATURE
        else:
            # Default to text if unknown
            return FieldType.TEXT

    def _is_field_required(self, field_data: Dict[str, Any]) -> bool:
        """Check if a field is required.

        Args:
            field_data: Raw field data from PDF

        Returns:
            True if field is required, False otherwise
        """
        # Check field flags for required flag (bit 1)
        field_flags = field_data.get("/Ff", 0)
        return bool(field_flags & 2)

    def _extract_field_options(
        self,
        field_data: Dict[str, Any]
    ) -> Optional[List[str]]:
        """Extract options for dropdown or radio fields.

        Args:
            field_data: Raw field data from PDF

        Returns:
            List of options or None
        """
        # Check for options in choice fields (dropdowns)
        options = field_data.get("/Opt")
        if options:
            # Options can be a list of strings or tuples (export_value, display_value)
            result = []
            for opt in options:
                if isinstance(opt, tuple) and len(opt) >= 2:
                    result.append(str(opt[1]))
                else:
                    result.append(str(opt))
            return result

        # For radio buttons, extract options from appearance states or kids
        field_type_str = field_data.get("/FT", "")
        if field_type_str == "/Btn":
            options_set = set()

            # Check /Kids for radio button children
            kids = field_data.get("/Kids", [])
            for kid in kids:
                if hasattr(kid, 'get_object'):
                    kid_obj = kid.get_object()
                else:
                    kid_obj = kid

                # Get appearance states from child
                ap = kid_obj.get("/AP", {})
                if hasattr(ap, 'get_object'):
                    ap = ap.get_object()

                normal_ap = ap.get("/N", {})
                if hasattr(normal_ap, 'get_object'):
                    normal_ap = normal_ap.get_object()

                if isinstance(normal_ap, dict):
                    for state in normal_ap.keys():
                        state_str = str(state).lstrip("/")
                        if state_str.lower() != "off":
                            options_set.add(state_str)

            # Also check the field's own appearance states
            ap = field_data.get("/AP", {})
            if hasattr(ap, 'get_object'):
                ap = ap.get_object()

            normal_ap = ap.get("/N", {}) if isinstance(ap, dict) else {}
            if hasattr(normal_ap, 'get_object'):
                normal_ap = normal_ap.get_object()

            if isinstance(normal_ap, dict):
                for state in normal_ap.keys():
                    state_str = str(state).lstrip("/")
                    if state_str.lower() != "off":
                        options_set.add(state_str)

            if options_set:
                return list(options_set)

        return None

    def _extract_default_value(
        self,
        field_data: Dict[str, Any]
    ) -> Optional[str]:
        """Extract default value for a field.

        Args:
            field_data: Raw field data from PDF

        Returns:
            Default value or None
        """
        default_value = field_data.get("/DV") or field_data.get("/V")
        return str(default_value) if default_value else None

    def _extract_constraints(
        self,
        field_data: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Extract field constraints (max length, format, etc.).

        Args:
            field_data: Raw field data from PDF

        Returns:
            Dictionary of constraints or None
        """
        constraints = {}

        # Max length for text fields
        max_len = field_data.get("/MaxLen")
        if max_len:
            constraints["max_length"] = int(max_len)

        # Read-only flag
        field_flags = field_data.get("/Ff", 0)
        if field_flags & 1:  # Read-only flag
            constraints["read_only"] = True

        # Multiline flag for text fields
        if field_flags & 4096:
            constraints["multiline"] = True

        return constraints if constraints else None

    def _create_label(self, field_name: str) -> str:
        """Create a human-readable label from field name.

        Args:
            field_name: Raw field name

        Returns:
            Human-readable label
        """
        # Replace underscores and camelCase with spaces
        label = field_name.replace("_", " ").replace("-", " ")

        # Add spaces before capital letters in camelCase
        result = []
        for i, char in enumerate(label):
            if char.isupper() and i > 0 and label[i - 1].islower():
                result.append(" ")
            result.append(char)

        label = "".join(result)

        # Capitalize first letter of each word
        label = " ".join(word.capitalize() for word in label.split())

        return label

    def get_field_summary(self, fields: List[FormField]) -> Dict[str, Any]:
        """Generate a summary of form fields.

        Args:
            fields: List of FormField objects

        Returns:
            Dictionary with field statistics
        """
        field_types = set(field.type.value for field in fields)
        required_count = sum(1 for field in fields if field.required)

        return {
            "total_fields": len(fields),
            "required_fields": required_count,
            "optional_fields": len(fields) - required_count,
            "field_types": list(field_types)
        }
