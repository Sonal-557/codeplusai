export default function Brand() {
  return (
    <a className="brand" href="/" aria-label="CodePulse AI home">
      <span className="brand-mark" aria-hidden="true">
        <svg viewBox="0 0 32 32" fill="none">
          <path
            d="M4 17h6l3.2-8 5.1 15 3.2-7H28"
            stroke="currentColor"
            strokeWidth="2.4"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      </span>
      <span>codepulse<span className="brand-ai">.ai</span></span>
    </a>
  );
}
