import {useEffect, useRef, useState} from 'react';
import {Link, useParams} from 'react-router-dom';
import {api, errorText} from '../../data/api';
import InspeccionSecuencial from '../components/InspeccionSecuencial';

/**
 * Pantalla de inspeccion de un lote.
 *  - Manual: una foto (archivo o webcam del navegador) por analisis.
 *  - Secuencial: boton que abre un modal con la estacion edge en vivo.
 * En ambos casos la IA propone y el supervisor confirma en Clasificacion.
 */
export default function ImagenesPage() {
  const {id = ''} = useParams();

  const [archivo, setArchivo] = useState<File | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [msg, setMsg] = useState('');
  const [webcamAbierta, setWebcamAbierta] = useState(false);
  const [guardado, setGuardado] = useState<string | null>(null);

  const video = useRef<HTMLVideoElement>(null);
  const stream = useRef<MediaStream | null>(null);
  const montado = useRef(true);

  /* Al salir de la pagina: marcar como desmontada y apagar la webcam */
  useEffect(() => {
    montado.current = true;
    return () => {
      montado.current = false;
      stream.current?.getTracks().forEach(t => t.stop());
    };
  }, []);

  /* Conectar el stream de la webcam al elemento <video> cuando se muestra */
  useEffect(() => {
    if (webcamAbierta && video.current) video.current.srcObject = stream.current;
  }, [webcamAbierta]);

  /* ---------------- Webcam del navegador ---------------- */
  function cerrarWebcam() {
    stream.current?.getTracks().forEach(t => t.stop());
    stream.current = null;
    setWebcamAbierta(false);
  }

  async function abrirWebcam() {
    try {
      const s = await navigator.mediaDevices.getUserMedia({video: {facingMode: 'environment'}, audio: false});
      if (!montado.current) {
        s.getTracks().forEach(t => t.stop());
        return;
      }
      stream.current = s;
      setWebcamAbierta(true);
    } catch (e) {
      setMsg(errorText(e));
    }
  }

  function capturar() {
    const v = video.current;
    if (!v || !v.videoWidth) return;
    const lienzo = document.createElement('canvas');
    lienzo.width = v.videoWidth;
    lienzo.height = v.videoHeight;
    lienzo.getContext('2d')?.drawImage(v, 0, 0);
    lienzo.toBlob(blob => {
      if (blob) setArchivo(new File([blob], `captura-${Date.now()}.jpg`, {type: 'image/jpeg'}));
    }, 'image/jpeg', 0.92);
    cerrarWebcam();
  }

  /* ---------------- Envio al backend (inspeccion manual) ---------------- */
  async function analizarYGuardar() {
    if (!archivo) return;
    setOcupado(true);
    setGuardado(null);
    setMsg('Analizando… la primera predicción puede tardar más.');
    try {
      const datos = new FormData();
      datos.append('file', archivo);
      const resultado = await api<{id: string}>(`/batches/${id}/inspections`, {method: 'POST', body: datos});
      setArchivo(null);
      setGuardado(resultado.id);
      setMsg('');
    } catch (e) {
      setMsg(errorText(e));
    } finally {
      setOcupado(false);
    }
  }

  return (
    <div className="view">
      <div className="head">
        <h1>Inspección · {id}</h1>
        <p>Una fruta por imagen. La IA propone; el supervisor confirma.</p>
      </div>

      <section className="panel mvp-form">
        <div>
          <h2>Medición opcional del tamaño</h2>
          <p>
            Coloca una palta sobre un fondo blanco mate, junto al marcador AgroIQ de 50 mm. Cámara perpendicular,
            fruta completa y luz uniforme. Sin marcador, la clasificación seguirá funcionando.
          </p>
          <a href={`${import.meta.env.BASE_URL}agroiq-aruco-print.html`} target="_blank" rel="noreferrer">
            Abrir marcador imprimible (50 mm)
          </a>
          <p>
            <small>
              Imprime al 100 % y verifica con una regla que el cuadrado negro mida 5 cm por lado. Mantén el marcador
              separado de la fruta y aproximadamente a la altura de su sección más ancha.
            </small>
          </p>
        </div>

        <label>
          Fotografía (JPEG, PNG o WEBP)
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp"
            disabled={ocupado}
            onChange={e => setArchivo(e.target.files?.[0] ?? null)}
          />
        </label>

        {webcamAbierta ? (
          <>
            <video ref={video} autoPlay muted playsInline style={{maxWidth: '100%'}} />
            <div className="actions">
              <button className="btn" onClick={capturar}>Capturar</button>
              <button className="btn ghost" onClick={cerrarWebcam}>Cerrar cámara</button>
            </div>
          </>
        ) : (
          <div className="actions">
            <button className="btn ghost" disabled={ocupado} onClick={() => void abrirWebcam()}>
              Abrir webcam
            </button>
            <InspeccionSecuencial lote={id} />
          </div>
        )}

        <p>{archivo?.name ?? 'Ninguna imagen seleccionada'}</p>

        <button className="btn" disabled={!archivo || ocupado} onClick={() => void analizarYGuardar()}>
          {ocupado ? 'Procesando…' : 'Analizar y guardar'}
        </button>

        <p role="status">{msg}</p>

        {guardado && (
          <div style={{border: '1px solid var(--line)', borderLeft: '4px solid #82aa55', borderRadius: 8, padding: 12}}>
            <p role="status">
              <strong>✓ Análisis guardado correctamente.</strong>
              <br />
              Los resultados de esta fruta están disponibles para revisión.
            </p>
            <Link className="btn" to={`/lotes/${id}/clasificacion?inspeccion=${encodeURIComponent(guardado)}`}>
              Ver resultado de este análisis →
            </Link>
          </div>
        )}

        <Link to={`/lotes/${id}/clasificacion`}>Ver resultados de clasificación</Link>
      </section>
    </div>
  );
}