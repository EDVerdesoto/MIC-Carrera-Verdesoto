/**
 * Header — Top bar matching Figma exactly.
 * Height: 64px, border-bottom #E2E8F0
 * Title: 16px/600 #334155
 */
export default function Header({ title, children }) {
  return (
    <header
      className="w-full bg-white flex items-center justify-between flex-shrink-0"
      style={{
        height: '64px',
        padding: '0 32px',
        borderBottom: '1px solid #E2E8F0',
      }}
    >
      <h1
        data-testid="page-title"
        style={{
          fontFamily: 'Inter',
          fontSize: '16px',
          fontWeight: 600,
          color: '#334155',
          lineHeight: '28px',
        }}
      >
        {title}
      </h1>
      {children && (
        <div className="flex items-center gap-3">{children}</div>
      )}
    </header>
  );
}
