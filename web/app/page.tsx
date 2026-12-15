import { Upload } from "../components/upload";

export default function Home() {
  return (
    <div className="upload-page">
      <header className="page-heading">
        <h1>Analizar grabación</h1>
        <p>Sube una o varias grabaciones de partidas terminadas para consultar sus edades, órdenes e Idle TC.</p>
      </header>
      <Upload />
    </div>
  );
}
