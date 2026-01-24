import { useState } from 'react';
import { fillPdf } from './PdfHandler';

function App() {
  const [file, setFile] = useState<File | null>(null);

  const handleUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) setFile(e.target.files[0]);
  };

  const handleFill = async () => {
    if (!file) return;
    const blob = await fillPdf(file, { Name: 'John Doe', Age: '25' });
    
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = 'filled.pdf';
    link.click();
  };

  return (
    <div style={{ textAlign: 'center', marginTop: '50px' }}>
      <h1>PDF Form Filler</h1>
      <input type="file" accept="application/pdf" onChange={handleUpload} />
      <button onClick={handleFill} disabled={!file}>Fill PDF</button>
    </div>
  );
}

export default App;
