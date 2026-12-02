# AgroIQ – Fase 3A: informes ejecutivos

Aplicar en la raíz `agroiq-web`, encima de Fase 3. Solo reemplaza `src/data/reportFiles.ts` y `src/ui/pages/ReportesPage.tsx`. No cambia backend, Docker, datos ni IA. `tools/agroiq_audit_reports.py` es un verificador opcional de los XLSX exportados, sin dependencias externas.

Desde CMD, en `agroiq-mvp-phase1`:

```cmd
docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml build frontend
docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml up -d --no-deps --no-build frontend
```

Ctrl+F5 en localhost:3000. Ingresar como supervisor. Exportar informe general y por lote, en PDF y XLSX. Comprobar nombre de empresa, alcance, usuario y fecha/hora de Lima. El PDF se enfoca en indicadores, interpretación y recomendaciones; Excel conserva el detalle completo y agrega una hoja de resumen ejecutivo. Los nombres contienen el nombre del usuario autenticado y hora hasta milisegundos.

Auditoría de los 4 Excel y 4 PDF facilitados: 111/111 controles internos Excel, 52/52 indicadores PDF coinciden con Excel, empresas y lotes coinciden, sin lotes compartidos entre los dos packings. Se detectó fecha de recepción futura LT-2026-0008 (8 dic) y se señala como alerta, no se modifica. Los informes no son instantáneas transaccionales únicas. No se contrastaron con PostgreSQL en la laptop. Los datos siguen siendo de demostración.

Verificador opcional de XLSX (Python 3): `python tools/agroiq_audit_reports.py "ruta/AgroIQ-*.xlsx"` o `python tools/agroiq_audit_reports.py "ruta/AgroIQ_*.xlsx"`. Usa los nombres de hojas y campos del exportador de AgroIQ, no hojas arbitrarias. No modifica archivos. Si los reportes provienen de instantes diferentes, los resultados de comparación deben interpretarse en ese contexto. La comparación entre PDF y XLSX originales se realizó adicionalmente mediante extracción de texto PDF, no forma parte del script XLSX incluido.
