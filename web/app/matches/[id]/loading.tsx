export default function Loading() {
  return <div role="status">
    <div className="match-strip skeleton"><h1>Cargando análisis</h1></div>
    <div className="skeleton skeleton-nav" aria-hidden="true" />
    <div className="skeleton skeleton-timeline" aria-hidden="true" />
  </div>;
}
