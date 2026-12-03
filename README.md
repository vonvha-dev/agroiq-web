# AgroIQ | Gestión circular de palta Hass

FIIS–UNI · Gestión de Proyectos 2026-II. Aplicación local con clasificación por visión artificial, revisión humana, valorización de descarte, operaciones B2B e informes ejecutivos. Las empresas, personas, pesos y operaciones de la feria son ilustrativos; las peticiones, persistencia y predicciones YOLO son reales. No procesa pagos ni certifica inocuidad o calibre comercial.

## 1. Acceso rápido (entorno feria)

Abre **http://localhost:3000** una vez iniciados los servicios. Todas las cuentas de operación siguientes tienen contraseña `AgroIQ-Feria-2026!` (solo para la instalación local de feria).

| Rol / empresa | Correo | Usuario |
|---|---|---|
| Supervisor / Packing AgroIQ Ica | `supervisor.ica@agroiq.local` | Valeria Torres |
| Operario / Packing AgroIQ Ica | `operario.ica@agroiq.local` | Diego Salazar |
| Supervisor / Packing AgroIQ Cañete | `supervisor.canete@agroiq.local` | Mariana Rojas |
| Operario / Packing AgroIQ Cañete | `operario.canete@agroiq.local` | Luis Mendoza |
| Comprador / Procesadora AgroIQ Aceites | `aceite@agroiq.local` | Camila Paredes |
| Comprador / Procesadora AgroIQ Pulpa | `pulpa@agroiq.local` | Andrés Vega |
| Solicitud pendiente (sin acceso hasta aprobación) | `pendiente@agroiq.local` | Lucía Flores |

**Administrador:** `admin@agroiq.local` (o el correo configurado en `.env`); su contraseña es `AGROIQ_ADMIN_PASSWORD` definida por el responsable. No se publica la clave privada del administrador. Las cuentas anteriores se crean al ejecutar la preparación. No son credenciales de producción.

## 2. Requisitos e instalación

- Windows 11, Docker Desktop con motor Linux/WSL2, Docker Compose V2 con `--wait`, navegador Chrome/Edge. Git es opcional para ejecutar; recomendado para desarrollo.
- Equipo de referencia: Ryzen 7, 24 GB RAM, NVIDIA RTX 5060 Laptop 8 GB. No son requisitos mínimos certificados. GPU NVIDIA compatible, driver actualizado y acceso GPU en Docker. El modo CPU se puede ejecutar omitiendo `compose.gpu.yaml`, pero no fue validado para la feria; los scripts incluidos emplean GPU.
- No se necesita instalar Java, Python, Maven, Node ni PostgreSQL en Windows: Docker los contiene. Conexión a internet para descargar imágenes y dependencias durante la primera compilación. Después se ejecuta sin internet, con imágenes locales y pesos del modelo.
- **Modelo obligatorio:** copiar el archivo entrenado `avocado.pt` a `agroiq-mvp-phase1/ai-service/models/avocado.pt`. El paquete completo para el equipo incluye el modelo entrenado en esa ruta; el parche de actualización no lo reemplaza. No subir los pesos a Git. No reemplazar por pesos genéricos. Dataset completo opcional para reentrenar; el subconjunto fotográfico de feria viene incluido.
- Antes del primer arranque, dentro de `agroiq-mvp-phase1`, copiar `.env.example` a `.env` si no existe. Configurar `POSTGRES_PASSWORD` y `AGROIQ_ADMIN_PASSWORD` propios (mínimo 12 caracteres para el administrador, máximo 72 bytes). Si ya existe `.env`, conservarlo. Nunca compartirlo ni subirlo a Git.

Si ya tienes la instalación de Fase 4, aplica solo el ZIP de actualización en la raíz y ejecuta `respaldo-feria.cmd` antes de preparar la feria. Si recibiste el paquete completo para el equipo, extráelo en una carpeta nueva y configura tu propio `.env`.

CMD desde la raíz:

```cmd
cd agroiq-mvp-phase1
preparar-feria.cmd
```

El comando solicita escribir `FERIA`, compila las imágenes, detiene el entorno anterior sin borrar volúmenes, crea un volumen separado `agroiq-feria-pgdata`, inicia los servicios, y solicita el correo y contraseña del administrador para cargar registros mediante API. Esperar el mensaje `CARGA COMPLETADA`. Si el volumen ya existe, no vuelve a poblarlo. El arranque normal comprueba que la carga haya finalizado mediante un marcador en el volumen de feria. Usa `iniciar-feria.cmd` para entrar nuevamente. Si hay carga parcial, consulta la sección 6; no borres volúmenes a ciegas.

### Arranque habitual (sin internet)

Abrir Docker Desktop y ejecutar desde `agroiq-mvp-phase1`:

```cmd
iniciar-feria.cmd
```

Verificación manual del backend: `curl.exe -f http://localhost:8080/api/health` (estado UP, esquema 3, modelLoaded true). React: `http://localhost:3000`. Swagger de IA: `http://localhost:8000/docs`.

## 3. Manual rápido por rol

### Administrador

| Botón o módulo | Qué hace |
|---|---|
| Crear cuenta (login) | Envía solicitud de acceso con empresa y rol. |
| Aprobaciones | Revisa solicitudes; aprobar habilita acceso, rechazar lo bloquea. Verificar pertenencia a la empresa antes de aprobar. |
| Salir | Cierra la sesión. |

### Operario

| Botón o módulo | Qué hace |
|---|---|
| Lotes / Registrar lote | Registra procedencia, fecha y **solo peso del descarte**. |
| Inspeccionar fruta | Selecciona una foto o abre webcam; una fruta por imagen. |
| Analizar y guardar | Ejecuta YOLO local y guarda imagen/predicción; muestra enlace a ese resultado. |
| Ver clasificación | Consulta detecciones, confianza, dimensiones opcionales y revisión. No permite confirmar categorías. |
| Dashboard | Consulta indicadores de su empresa. |
| Volver a todos los lotes | Limpia el contexto y vuelve al listado. |

### Supervisor

Incluye las operaciones del operario, más:

| Botón o módulo | Qué hace |
|---|---|
| Clasificación / Guardar revisión | Confirma o corrige la categoría y registra motivo. IA no sustituye revisión. |
| Configuración | Modifica destinos, precios de referencia y reglas de categoría/destino. |
| Valorización / Calcular y guardar | Peso real separado: cantidades físicas pesadas. Estimación: proyección a partir de muestra revisada, no es inventario vendible. |
| Publicación B2B / Publicar oferta | Publica una fracción de peso real confirmada; precio y retiro. No certifica aptitud alimentaria. |
| Pedidos B2B / Aceptar y reservar | Reserva stock si alcanza; si no, aviso informativo. |
| Rechazar / Cancelar y liberar stock | Rechaza pendiente o libera reserva aceptada, respectivamente. |
| Completar entrega | Registra venta, descuenta 4% del bruto y actualiza stock vendido; no mueve dinero. |
| Reportes | General o por lote; PDF ejecutivo y Excel detallado, con empresa, usuario y fecha en el nombre. |
| Recorrido guiado | Guía de exposición de Ica; Siguiente abre la próxima pantalla. |

### Comprador

| Botón o módulo | Qué hace |
|---|---|
| Marketplace | Filtra ofertas por destino y revisa cantidad, precio y retiro. |
| Ver y solicitar | Abre detalle y permite solicitar kg disponibles. |
| Mis pedidos | Consulta estados; una solicitud pendiente no reserva inventario. |
| Cancelar solicitud | Cancela pedido pendiente. |

### Para todos

El botón junto al logotipo contrae la barra lateral y conserva iconos; al pulsarlo otra vez se expande. Claro/Oscuro cambia el tema. Salir finaliza la sesión. Los permisos también se comprueban en el backend; un packing no accede a los lotes privados de otro.

## 4. Recorrido para la feria (3–5 minutos)

Antes de exponer: inicia los servicios, verifica `/api/health`, inicia sesión como supervisor Ica, confirma permiso de cámara y localiza `agroiq-mvp-phase1/feria-assets/foto-inspeccion.jpg`. Si vas a usar webcam, consigue una palta. El marcador ArUco imprimible está en la pantalla de inspección; debe medir 50 mm por lado. Sin fruta disponible, usa la foto y muestra el funcionamiento de la cámara sin declarar una detección física exitosa; `referencia-geometrica.png` sirve para validar dimensiones sintéticas, no YOLO.

Pulsa **Iniciar recorrido**. El botón **Siguiente** lleva a la siguiente pantalla, sin ejecutar operaciones ni cambiar de rol a escondidas.

| Tiempo | Paso | Acción y frase |
|---|---|---|
| 0:00–0:25 | Dashboard | «El packing registra su descarte, no toda su producción; aquí vemos revisión, inventario e ingresos». |
| 0:25–1:55 | Inspección | Carga foto desde PC, analiza, abre resultado. Si hay palta, vuelve a inspección, abre webcam, captura y analiza. |
| 1:55–2:30 | Clasificación | Confirma o corrige una categoría y escribe motivo. «IA propone, supervisor confirma». |
| 2:30–3:00 | Valorización | Muestra distribución guardada de 240 kg para aceite y 100 kg para pulpa en un lote de 400 kg. Bruto S/424; comisión potencial S/16,96; neto S/407,04. Pesos ilustrativos. |
| 3:00–3:45 | Pedidos B2B | Oferta de 300 kg a S/1,10; pedido pendiente de 100 kg. Aceptar y reservar; completar. Stock restante 200 kg, bruto S/110, comisión S/4,40, neto S/105,60. |
| 3:45–4:10 | Reportes | Descarga PDF general y muestra resumen ejecutivo. |

Si el tiempo es menor, omite webcam y deja el PDF preparado: prioriza IA + revisión + valorización + pedido. Para enseñar al comprador, abre ventana incógnita con `aceite@agroiq.local`, antes de iniciar el recorrido, sin cerrar sesión del supervisor. No es necesario mostrar registro de usuarios ni todos los módulos en vivo.

**Importante:** completar el pedido consume ese estado pendiente. Si ensayaste antes, conserva ese resultado y muestra el inventario final o utiliza un nuevo volumen para repetir desde cero (sección 6). No hagas un reset inmediatamente antes de exponer sin verificarlo.

## 5. Arquitectura y ejecución manual

| Servicio | Tecnología | Puerto |
|---|---|---|
| frontend | React, TypeScript, Vite, Nginx | localhost:3000 |
| backend | Java 21, Spring Boot, JDBC, Flyway | localhost:8080 |
| ai-service | Python, FastAPI, PyTorch CUDA, YOLO11n, OpenCV/ArUco | localhost:8000 |
| postgres | PostgreSQL 17 | red interna Docker |

Frontend y API se comunican a través de Nginx; los servicios quedan vinculados a loopback. Migraciones V1–V3 crean esquemas y registros. Las imágenes de Docker y el modelo deben estar disponibles antes de desconectar internet.

Desde `agroiq-mvp-phase1`:

```cmd
docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml build backend frontend ai-service
docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml -f compose.feria.yaml up -d --no-build --pull never
docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml -f compose.feria.yaml ps
```

Para detener los servicios (conserva datos):

```cmd
docker compose -f compose.yaml -f compose.gpu.yaml -f compose.vision.yaml -f compose.phase2.yaml -f compose.feria.yaml stop
```

## 6. Datos, reinicio y respaldo

Carga inicial prevista: 4 empresas, 6 usuarios operativos aprobados + 1 solicitud pendiente + administrador; 12 lotes (8 Ica, 4 Cañete), 6360 kg, 44 inspecciones de fotos seleccionadas del dataset, 34 revisiones ilustrativas, 8 valorizaciones, 9 ofertas y 11 pedidos en distintos estados. La carga valida inventario, comisión y separación de empresas por API. El volumen original `agroiq-mvp_pgdata` no se elimina.

- `respaldo-feria.cmd`: exporta PostgreSQL activo en formato pg_dump y copia `avocado.pt` a `backups/agroiq-...`. Verifica listado de archivo con pg_restore, no ejecuta una restauración de prueba. Guarda una copia en USB. No incluye `.env`; conservarlo por separado de forma segura.
- `volver-datos-anteriores.cmd`: detiene contenedores sin borrar volúmenes y vuelve al volumen original. Exige confirmar `VOLVER` y verifica que el volumen original exista.
- Para un segundo ensayo completamente limpio, desde **el mismo CMD**: `set AGROIQ_FERIA_VOLUME=agroiq-feria-ensayo2` y luego `preparar-feria.cmd`. Para volver a ese ensayo posteriormente, establecer el mismo nombre antes de `iniciar-feria.cmd`. Sin variable, los comandos apuntan a `agroiq-feria-pgdata`. No usar nombres de volúmenes ajenos. No ejecutar `down -v`, `docker volume prune` ni borrar el modelo.
- Si se interrumpe la carga, el script no es idempotente: no repitas sobre el mismo volumen. Prepara otro volumen, conserva el parcial para diagnóstico.

## 7. Límites y validación técnica

Modelo local evaluado en 35 imágenes de test: precisión 86,9 %, recall 80,1 %, mAP50 82,3 %. No significa 97,9 % de exactitud global cuando se muestra una confianza individual. ArUco medido con imágenes sintéticas; falta validar error con fruta física. Los pesos no se infieren a partir de la fotografía. Los datos de feria son ilustrativos y las operaciones no realizan pagos reales. Los tests históricos del frontend corresponden a versiones anteriores y no sustituyen las pruebas de aceptación actuales. Antes de la feria, validar el recorrido en Docker, probar descarga y cámara, y comprobar funcionamiento offline. No usar las credenciales de feria fuera de localhost.

Fotografías: Avocado Defect Detection, difamuflih, Roboflow Universe v1, CC BY 4.0. https://universe.roboflow.com/difamuflih/avocado-defect-detection-k0vvs/dataset/1 — selección y renombrado para la feria. Detalle en `agroiq-mvp-phase1/feria-assets/ORIGEN.md`. Otros recursos de palta del proyecto: Hass Avocado Ripening Photographic Dataset, Mendeley Data, CC BY 4.0. Código histórico y documentación de sprints permanecen como evidencia, no como guía de arranque vigente.
