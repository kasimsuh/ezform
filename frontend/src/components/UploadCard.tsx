import { Loader2 } from "lucide-react";

type UploadCardProps = {
  fileInputRef: React.RefObject<HTMLInputElement | null>;
  loading: boolean;
  uploadStatus: string;
  handleFileUpload: (
    event: React.ChangeEvent<HTMLInputElement>,
  ) => Promise<void>;
};

export default function UploadCard({
  fileInputRef,
  loading,
  uploadStatus,
  handleFileUpload,
}: UploadCardProps) {
  return (
    <div className="upload-card">
      <h2>Upload Your PDF Form</h2>
      <input
        ref={fileInputRef}
        type="file"
        accept=".pdf"
        onChange={handleFileUpload}
        style={{ display: "none" }}
      />
      <button
        className="upload-button"
        disabled={loading}
        onClick={() => fileInputRef.current?.click()}
      >
        {loading ? <Loader2 className="animate-spin" /> : "📄 Choose PDF File"}
      </button>
      {uploadStatus && <p className="upload-status">{uploadStatus}</p>}
    </div>
  );
}
