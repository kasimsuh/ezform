import { PDFDocument } from 'pdf-lib';

export async function fillPdf(file: File, formData: { [key: string]: string }) {
  const arrayBuffer = await file.arrayBuffer();
  const pdfDoc = await PDFDocument.load(arrayBuffer);

  const form = pdfDoc.getForm();
  
  // Fill each field from formData
  for (const key in formData) {
    try {
      const field = form.getTextField(key);
      field.setText(formData[key]);
    } catch {
      console.warn(`Field ${key} not found in PDF`);
    }
  }

  const pdfBytes = await pdfDoc.save();
  return new Blob([pdfBytes], { type: 'application/pdf' });
}
