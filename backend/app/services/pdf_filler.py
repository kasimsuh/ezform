from fillpdf import fillpdfs
from typing import Dict, Any
import logging
import os
from app.core.exceptions import PDFFillingException

logger = logging.getLogger(__name__)


class PDFFillerService:
    """Service for filling PDF forms with collected data."""

    def __init__(self):
        pass

    def fill_pdf(
        self,
        input_pdf_path: str,
        output_pdf_path: str,
        form_data: Dict[str, Any]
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
            logger.info(f"Form data: {form_data}")

            # Convert form_data values to strings (fillpdf requires string values)
            string_form_data = {
                key: str(value) if value is not None else ""
                for key, value in form_data.items()
            }

            # Fill the PDF using fillpdf
            fillpdfs.write_fillable_pdf(
                input_pdf_path,
                output_pdf_path,
                string_form_data
            )

            # Verify the output file was created
            if not os.path.exists(output_pdf_path):
                raise PDFFillingException("Output PDF was not created")

            logger.info(f"Successfully filled PDF: {output_pdf_path}")
            return output_pdf_path

        except Exception as e:
            logger.error(f"Failed to fill PDF: {str(e)}")
            raise PDFFillingException(f"Failed to fill PDF: {str(e)}")

    def flatten_pdf(self, pdf_path: str, output_path: str) -> str:
        """Flatten a PDF (make fields non-editable).

        Args:
            pdf_path: Path to the PDF to flatten
            output_path: Path for the flattened PDF

        Returns:
            Path to the flattened PDF

        Raises:
            PDFFillingException: If flattening fails
        """
        try:
            # Flatten the PDF to make it non-editable
            fillpdfs.flatten_pdf(pdf_path, output_path)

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
