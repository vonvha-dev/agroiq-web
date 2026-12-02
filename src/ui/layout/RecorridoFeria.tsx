import {useEffect,useState} from 'react';
import {useNavigate} from 'react-router-dom';
import {api,errorText,type Batch} from '../../data/api';
import {useAuth} from '../auth';

export function RecorridoFeria(){
 const {user}=useAuth();const navigate=useNavigate();
 const [lots,setLots]=useState<{capture:Batch;commercial:Batch}|null>(null),[step,setStep]=useState(-1),[error,setError]=useState('');
 useEffect(()=>{let alive=true;api<Batch[]>('/batches').then(rows=>{if(!alive)return;const capture=rows.find(b=>b.origin==='Ica · Fundo Santa Lucía / recepción'),commercial=rows.find(b=>b.origin==='Ica · Fundo Santa Lucía / comercial');if(capture&&commercial)setLots({capture,commercial});}).catch(e=>{if(alive)setError(errorText(e))});return()=>{alive=false};},[user.id]);
 if(!lots)return error?<small role="status">No se pudo cargar el recorrido: {error}</small>:null;
 const id=lots.capture.id, commerce=lots.commercial.id;
 const steps=[
  {title:'1 · Panorama ejecutivo',time:'25 s',path:'/dashboard',tip:'Presenta el descarte, las revisiones, el inventario y el ingreso neto acumulado.'},
  {title:'2 · Inspección con IA',time:'60–90 s',path:`/lotes/${id}/imagenes`,tip:'Selecciona una foto de palta de tu PC, analiza y abre su resultado. Regresa a inspección y, si tienes una fruta, abre webcam, captura y analiza. La cámara requiere permiso.'},
  {title:'3 · Revisión humana',time:'35 s',path:`/lotes/${id}/clasificacion`,tip:'Muestra la detección, confianza y dimensiones si están disponibles. Confirma o corrige una categoría con un motivo.'},
  {title:'4 · Valorización económica',time:'30 s',path:`/lotes/${id}/valorizacion`,tip:'Explica los pesos registrados y la proyección económica. Las estimaciones no constituyen stock comercial.'},
  {title:'5 · Pedido e inventario',time:'45 s',path:`/marketplace?lote=${encodeURIComponent(commerce)}`,tip:'Localiza el pedido pendiente de 100 kg. Acepta y reserva, luego completa la entrega si corresponde al ensayo. Observa el stock y la comisión del 4 %.'},
  {title:'6 · Reporte de gestión',time:'25 s',path:'/reportes',tip:'Descarga el PDF general. Muestra sus indicadores y recomendaciones; finaliza con el beneficio para el packing.'},
 ];
 function go(i:number){if(i>=steps.length){setStep(-1);return;}const s=steps[i];if(!s)return;setStep(i);navigate(s.path);}
 const current=steps[step];
 return <section className="feria-guide" aria-label="Recorrido guiado">{current?<><div className="guide-copy"><strong>{current.title} · {step+1}/{steps.length}</strong><small> · {current.time}</small><p>{current.tip}</p></div><div className="guide-actions"><button type="button" className="btn ghost" onClick={()=>go(step)}>Ir a este paso</button><button type="button" className="btn" onClick={()=>go(step+1)}>{step===steps.length-1?'Finalizar':'Siguiente →'}</button><button type="button" className="btn ghost" onClick={()=>setStep(-1)}>Salir del recorrido</button></div></>:<><div><strong>Recorrido guiado</strong><p>Presentación de las operaciones principales · 3–5 min</p></div><button type="button" className="btn ghost" onClick={()=>go(0)}>Iniciar recorrido →</button></>}</section>;
}
