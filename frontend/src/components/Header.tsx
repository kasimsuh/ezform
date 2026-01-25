import logo from "../assets/ez_form.png";

type HeaderProps = {
  resetToUpload: () => void;
};

export default function Header({ resetToUpload }: HeaderProps) {
  return (
    <header className="app-header">
      <img
        src={logo}
        alt="EzForm Logo"
        className="app-logo"
        onClick={resetToUpload}
        style={{ cursor: "pointer" }}
      />
      <p>
        Fill out PDF forms just by chatting - no typing or reading necessary!
      </p>
    </header>
  );
}
