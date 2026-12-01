/**
 * Presentasi — latar dekoratif berlapis (aurora + grid + noise).
 * Murni CSS agar tidak membebani thread utama.
 */

export function Aurora() {
  return (
    <>
      <div className="aurora" aria-hidden="true">
        <span className="aurora__blob aurora__blob--one" />
        <span className="aurora__blob aurora__blob--two" />
        <span className="aurora__blob aurora__blob--three" />
      </div>
      <div className="grid-veil" aria-hidden="true" />
      <div className="noise-veil" aria-hidden="true" />
    </>
  );
}
