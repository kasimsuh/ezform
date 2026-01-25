type DownloadBtnProps = {
  onClick: () => void;
  enabled: boolean;
};

export default function DownloadBtn({ onClick, enabled }: DownloadBtnProps) {
  return (
    <button className="download-button" onClick={onClick} disabled={!enabled}>
      📥 Download Filled PDF
    </button>
  );
}
