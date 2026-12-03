import {useCallback, useEffect, useRef, useState} from 'react';
import {token} from '../../data/api';

/* ---------- Tipos del estado que devuelve edge-service (/edge/estado) ---------- */
interface CategoriaEdge {
  clave: string;
  nombre: string;
  codigo_web: string | null;
  es_merma: boolean;
  destino: string;
  color_web: string;
}
interface EventoEdge {
  id: number;
  clave?: string;
  nombre?: string;
  esMerma?: boolean;
  destino?: string;
  confianza?: number;
}
interface EstadoEdge {
  activa: boolean;
  lote: string | null;
  conteo: Record<string, number>;
  total: number;
  merma: number;
  optima: number;
  evento: EventoEdge;
  envio: {enviadas: number; errores: number; ultimoError: string | null; pendientes: number};
  camara: {fuente: string | null; conectada: boolean; fps: number; error: string | null};
  estabilizador: {estado: string; progreso: number};
  presencia: {calibrando: boolean; progresoCalibracion: number; presente: boolean; fraccion: number};
  categorias: CategoriaEdge[];
}

const CLAVE_CAMARA = 'agroiq.edge.camara';
const MS_ILUMINADA = 1500;
const MS_CONSULTA_ABIERTO = 600;    // con el modal abierto: casi en tiempo real
const MS_CONSULTA_CERRADO = 3000;   // con el modal cerrado: solo disponibilidad

function leerCamara() {
  try { return localStorage.getItem(CLAVE_CAMARA) ?? ''; } catch { return ''; }
}
function guardarCamara(valor: string) {
  try { localStorage.setItem(CLAVE_CAMARA, valor); } catch { /* navegador sin almacenamiento */ }
}

/* Peticiones a edge-service a traves de Nginx (/edge/...), con el token de la sesion */
async function edge<T>(ruta: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const auth = token();
  if (auth) headers.set('Authorization', `Bearer ${auth}`);
  if (init.body) headers.set('Content-Type', 'application/json');
  let res: Response;
  try {
    res = await fetch(`/edge${ruta}`, {...init, headers, cache: 'no-store'});
  } catch {
    throw new Error('No se pudo contactar la estación de inspección.');
  }
  if (!res.ok) {
    let mensaje = [502, 503, 504].includes(res.status)
      ? 'Estación de inspección no disponible. Verifica que edge-service esté levantado.'
      : `Error ${res.status}`;
    try {
      const cuerpo = await res.json() as {detail?: unknown};
      if (typeof cuerpo.detail === 'string') mensaje = cuerpo.detail;
    } catch { /* respuesta no JSON del proxy */ }
    throw new Error(mensaje);
  }
  return await res.json() as T;
}

/**
 * Boton "Iniciar inspeccion secuencial" + modal con video en vivo,
 * categorias que se iluminan y resumen de la sesion.
 */
export default function InspeccionSecuencial({lote}: {lote: string}) {
  const [abierto, setAbierto] = useState(false);
  const [estado, setEstado] = useState<EstadoEdge | null>(null);
  const [disponible, setDisponible] = useState<boolean | null>(null);
  const [camara, setCamara] = useState(leerCamara);
  const [ocupado, setOcupado] = useState(false);
  const [msg, setMsg] = useState('');
  const [iluminada, setIluminada] = useState<string | null>(null);
  const [sesionVideo, setSesionVideo] = useState(0);
  const ultimoEvento = useRef<number | null>(null);
  const temporizador = useRef<number | undefined>(undefined);

  const activaAqui = Boolean(estado?.activa && estado.lote === lote);
  const activaOtro = Boolean(estado?.activa && estado.lote !== lote);

  /* ---------------- Consulta periodica del estado ---------------- */
  const consultar = useCallback(async () => {
    try {
      const e = await edge<EstadoEdge>('/estado');
      setEstado(e);
      setDisponible(true);
      const id = e.evento.id;
      if (ultimoEvento.current !== null && id > ultimoEvento.current && e.evento.clave) {
        setIluminada(e.evento.clave);
        window.clearTimeout(temporizador.current);
        temporizador.current = window.setTimeout(() => setIluminada(null), MS_ILUMINADA);
      }
      ultimoEvento.current = id;
    } catch {
      setDisponible(false);
    }
  }, []);

  useEffect(() => {
    let vivo = true;
    let enCurso = false;
    const tick = async () => {
      if (enCurso || !vivo) return;
      enCurso = true;
      await consultar();
      enCurso = false;
    };
    void tick();
    const intervalo = window.setInterval(() => void tick(), abierto ? MS_CONSULTA_ABIERTO : MS_CONSULTA_CERRADO);
    return () => {
      vivo = false;
      window.clearInterval(intervalo);
    };
  }, [consultar, abierto]);

  useEffect(() => () => window.clearTimeout(temporizador.current), []);

  /* ---------------- Acciones ---------------- */
  async function iniciar() {
    const fuente = camara.trim();
    if (!fuente) {
      setMsg('Escribe la URL de la cámara (IP Webcam), por ejemplo http://192.168.0.9:8080/video');
      return;
    }
    setOcupado(true);
    setMsg('Conectando con la estación…');
    try {
      guardarCamara(fuente);
      const e = await edge<EstadoEdge>('/iniciar', {method: 'POST', body: JSON.stringify({lote, camara: fuente})});
      setEstado(e);
      ultimoEvento.current = e.evento.id;
      setSesionVideo(Date.now());
      setMsg('');
    } catch (err) {
      setMsg(err instanceof Error ? err.message : String(err));
    } finally {
      setOcupado(false);
    }
  }

  async function detener() {
    setOcupado(true);
    try {
      const e = await edge<EstadoEdge>('/detener', {method: 'POST'});
      setEstado(e);
      setMsg('');
      return true;
    } catch (err) {
      setMsg(err instanceof Error ? err.message : String(err));
      return false;
    } finally {
      setOcupado(false);
    }
  }

  async function recalibrar() {
    setOcupado(true);
    try {
      const e = await edge<EstadoEdge>('/recalibrar', {method: 'POST'});
      setEstado(e);
      setMsg('');
    } catch (err) {
      setMsg(err instanceof Error ? err.message : String(err));
    } finally {
      setOcupado(false);
    }
  }

  /* Abrir: si ya hay camara guardada y nada en curso, inicia de inmediato */
  function abrir() {
    setMsg('');
    setAbierto(true);
    if (!estado?.activa && camara.trim()) void iniciar();
  }

  /* Cerrar: si la inspeccion de este lote esta activa, se detiene primero */
  const cerrar = useCallback(async () => {
    if (ocupado) return;
    if (activaAqui && !(await detener())) return;
    setAbierto(false);
    setMsg('');
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ocupado, activaAqui]);

  /* Tecla Esc para cerrar y bloqueo del scroll de la pagina */
  useEffect(() => {
    if (!abierto) return;
    const alPresionar = (e: KeyboardEvent) => { if (e.key === 'Escape') void cerrar(); };
    const overflowPrevio = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    window.addEventListener('keydown', alPresionar);
    return () => {
      window.removeEventListener('keydown', alPresionar);
      document.body.style.overflow = overflowPrevio;
    };
  }, [abierto, cerrar]);

  const pctMerma = estado && estado.total > 0 ? Math.round((estado.merma / estado.total) * 100) : 0;

  return (
    <>
      {/* ---------- Boton (al lado de "Abrir webcam") ---------- */}
      <button
        className="btn"
        disabled={disponible === false}
        title={disponible === false ? 'Estación de inspección no conectada' : undefined}
        onClick={abrir}
      >
        {activaAqui ? 'Ver inspección en curso' : 'Iniciar inspección secuencial'}
      </button>

      {/* ---------- Modal ---------- */}
      {abierto && (
        <div
          onClick={() => void cerrar()}
          style={{
            position: 'fixed', inset: 0, zIndex: 1000,
            background: 'rgba(0, 0, 0, .6)',
            display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 16,
          }}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="titulo-inspeccion-secuencial"
            onClick={e => e.stopPropagation()}
            style={{
              background: 'var(--surface)', color: 'var(--ink)',
              borderRadius: 14, boxShadow: '0 20px 60px rgba(0, 0, 0, .35)',
              width: 'min(1100px, 100%)', maxHeight: '92vh', overflowY: 'auto',
              padding: 20,
            }}
          >
            {/* Cabecera */}
            <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, marginBottom: 12}}>
              <h2 id="titulo-inspeccion-secuencial" style={{margin: 0}}>Inspección secuencial · {lote}</h2>
              <button
                type="button"
                aria-label="Cerrar"
                disabled={ocupado}
                onClick={() => void cerrar()}
                style={{background: 'none', border: 0, fontSize: 26, lineHeight: 1, cursor: 'pointer', color: 'inherit'}}
              >
                ×
              </button>
            </div>

            {disponible === false && (
              <p role="status" style={{color: 'var(--danger)'}}>
                La estación de inspección (edge-service) no está conectada.
              </p>
            )}

            {/* Sin inspeccion en curso: configurar camara e iniciar */}
            {disponible !== false && !estado?.activa && (
              <div style={{display: 'grid', gap: 10}}>
                <p style={{color: 'var(--muted)', margin: 0}}>
                  La estación clasifica cada palta que pasa por el recuadro y la guarda en este lote como inspección pendiente de revisión.
                </p>
                <label>
                  URL de la cámara (IP Webcam)
                  <input
                    type="url"
                    value={camara}
                    placeholder="http://192.168.0.9:8080/video"
                    disabled={ocupado}
                    onChange={e => setCamara(e.target.value)}
                    onKeyDown={e => { if (e.key === 'Enter') void iniciar(); }}
                  />
                </label>
                <div className="actions">
                  <button className="btn" disabled={ocupado} onClick={() => void iniciar()}>
                    {ocupado ? 'Iniciando…' : 'Iniciar'}
                  </button>
                </div>
              </div>
            )}

            {/* Inspeccion en curso en otro lote */}
            {activaOtro && (
              <div>
                <p role="status">
                  Hay una inspección secuencial en curso en el lote <strong>{estado?.lote}</strong>. Detenla para iniciar una en este lote.
                </p>
                <button className="btn ghost" disabled={ocupado} onClick={() => void detener()}>Detener inspección</button>
              </div>
            )}

            {/* Inspeccion en curso en este lote */}
            {activaAqui && estado && (
              <div>
                <div style={{display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'flex-start'}}>
                  {/* Video en vivo */}
                  <div style={{flex: '2 1 460px', minWidth: 0}}>
                    <img
                      src={`/edge/video?s=${sesionVideo}`}
                      alt="Video en vivo de la estación de inspección"
                      style={{width: '100%', borderRadius: 10, background: '#111', display: 'block'}}
                    />
                    <p style={{fontSize: 13, color: estado.camara.conectada ? 'var(--muted)' : 'var(--danger)', marginTop: 6}}>
                      {estado.camara.conectada
                        ? `Cámara conectada · ${estado.camara.fps} FPS`
                        : estado.camara.error ?? 'Conectando a la cámara…'}
                    </p>
                    {estado.presencia.calibrando && estado.camara.conectada && (
                      <p role="status" style={{fontSize: 13, color: '#1f7ae0', marginTop: 4}}>
                        Calibrando fondo ({Math.round(estado.presencia.progresoCalibracion * 100)} %): deja el recuadro vacío.
                      </p>
                    )}
                  </div>

                  {/* Categorias: se ilumina la de cada palta confirmada */}
                  <div style={{flex: '1 1 260px', display: 'grid', gap: 10}}>
                    {estado.categorias.map(cat => {
                      const encendida = iluminada === cat.clave;
                      return (
                        <div
                          key={cat.clave}
                          style={{
                            border: `2px solid ${encendida ? cat.color_web : 'var(--line)'}`,
                            borderLeft: `8px solid ${cat.color_web}`,
                            borderRadius: 10,
                            padding: '12px 14px',
                            background: encendida ? `${cat.color_web}33` : 'transparent',
                            boxShadow: encendida ? `0 0 0 4px ${cat.color_web}55` : 'none',
                            transform: encendida ? 'scale(1.03)' : 'none',
                            transition: 'all .2s ease',
                          }}
                        >
                          <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', gap: 8}}>
                            <strong>{cat.nombre}</strong>
                            <span style={{fontSize: 26, fontWeight: 700}}>{estado.conteo[cat.clave] ?? 0}</span>
                          </div>
                          <div style={{fontSize: 12, color: 'var(--muted)'}}>
                            {cat.es_merma ? 'Merma' : 'Óptima'} → {cat.destino}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>

                {/* Resumen de la sesion */}
                <div style={{display: 'flex', flexWrap: 'wrap', gap: '6px 20px', marginTop: 14, fontSize: 14}}>
                  <span><strong>Total:</strong> {estado.total}</span>
                  <span><strong>Merma:</strong> {estado.merma} ({pctMerma} %)</span>
                  <span><strong>Óptima:</strong> {estado.optima}</span>
                  {estado.evento.nombre && (
                    <span>
                      <strong>Última:</strong> {estado.evento.nombre}
                      {typeof estado.evento.confianza === 'number' && ` (${Math.round(estado.evento.confianza * 100)} %)`}
                    </span>
                  )}
                </div>
                <p style={{fontSize: 13, color: estado.envio.errores > 0 ? 'var(--danger)' : 'var(--muted)', marginTop: 6}}>
                  Guardadas en el lote: {estado.envio.enviadas} · En cola: {estado.envio.pendientes} · Errores: {estado.envio.errores}
                  {estado.envio.ultimoError && ` · ${estado.envio.ultimoError}`}
                </p>

                <div className="actions" style={{marginTop: 12, justifyContent: 'flex-end'}}>
                  <button
                    className="btn ghost"
                    disabled={ocupado || estado.presencia.calibrando}
                    title="Vacía el recuadro antes de recalibrar"
                    onClick={() => void recalibrar()}
                  >
                    Recalibrar fondo
                  </button>
                  <button className="btn ghost" disabled={ocupado} onClick={() => void cerrar()}>
                    {ocupado ? 'Deteniendo…' : 'Detener y cerrar'}
                  </button>
                </div>
              </div>
            )}

            {msg && <p role="status" style={{marginTop: 10}}>{msg}</p>}
          </div>
        </div>
      )}
    </>
  );
}