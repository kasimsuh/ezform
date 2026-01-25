type ResetBtnProps = {
  onClick: () => void;
};

export default function ResetBtn({ onClick }: ResetBtnProps) {
  return (
    <button className="reset-button" onClick={() => onClick()}>
      🔄 Start Over
    </button>
  );
}
