export const CREDITO_IMAGENES =
  "Imágenes de palta Hass: “'Hass' Avocado Ripening Photographic Dataset” (Xavier, Rodrigues y Silva, 2024, Mendeley Data, doi:10.17632/3xd9n945v8.1), licencia CC BY 4.0, recortadas y redimensionadas.";

export function Pie() {
  return (
    <footer className="note">
      AgroIQ · Prototipo funcional (FIIS-UNI, Gestión de Proyectos 2026-II). Inferencia local real con revisión humana; valorización y operaciones B2B pendientes de integración.{' '}
      {CREDITO_IMAGENES}
    </footer>
  );
}
