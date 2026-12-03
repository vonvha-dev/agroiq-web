import {createContext,useContext,useEffect,useState,type ReactNode,type FormEvent} from 'react';
import {api,errorText,jsonBody,setToken,token,type User} from '../data/api';
const Auth=createContext<{user:User;logout:()=>void}|null>(null);
export function useAuth(){const a=useContext(Auth);if(!a)throw new Error('Sin sesión');return a;}
export function AuthGate({children}:{children:ReactNode}){
  const [user,setUser]=useState<User|null>(null),[loading,setLoading]=useState(Boolean(token()));
  useEffect(()=>{let active=true;const expired=()=>setUser(null);window.addEventListener('agroiq:logout',expired);if(token())api<User>('/auth/me').then(u=>{if(active)setUser(u);}).catch(()=>{if(active)setToken(null);}).finally(()=>{if(active)setLoading(false);});return()=>{active=false;window.removeEventListener('agroiq:logout',expired);};},[]);
  const logout=()=>{void api('/auth/logout',{method:'POST'}).catch(()=>{}).finally(()=>{setToken(null);setUser(null);});};
  if(loading)return <main className="wrap view">Comprobando sesión…</main>;
  if(!user)return <LoginPage onLogin={setUser}/>;
  return <Auth.Provider value={{user,logout}}>{children}</Auth.Provider>;
}
function LoginPage({onLogin}:{onLogin:(u:User)=>void}){
  const [register,setRegister]=useState(false),[message,setMessage]=useState(''),[busy,setBusy]=useState(false);
  async function submit(e:FormEvent<HTMLFormElement>){e.preventDefault();const fields=Object.fromEntries(new FormData(e.currentTarget));setBusy(true);setMessage('');try{
    if(register){await api('/auth/register',{method:'POST',body:jsonBody(fields)});setRegister(false);setMessage('Solicitud enviada. El administrador debe verificar tu empresa y aprobar tu acceso.');}
    else{const result=await api<{token:string;user:User}>('/auth/login',{method:'POST',body:jsonBody(fields)});setToken(result.token);onLogin(result.user);}
  }catch(err){setMessage(errorText(err));}finally{setBusy(false);}}
  return <main className="login-shell"><section className="login-intro"><div className="eyebrow">AGROIQ / FIIS-UNI</div><h1>Del descarte a nuevas oportunidades.</h1><p>Gestiona, clasifica y valoriza la palta Hass con visión artificial y trazabilidad de cada operación.</p><div className="login-features"><span>01 · Inspección inteligente con revisión humana</span><span>02 · Valorización y comercio B2B</span><span>03 · Indicadores y reportes de gestión</span></div></section><div className="login-form-area"><h1 className="brand" style={{fontSize:36}}>Agro<span>IQ</span></h1><section className="panel"><h2>{register?'Solicitar una cuenta':'Iniciar sesión'}</h2><form className="mvp-form" onSubmit={submit} key={String(register)}>{register&&<><label>Nombre<input name="name" required maxLength={150}/></label><label>Empresa<input name="company" required maxLength={180}/></label><label>Rol solicitado<select name="role"><option value="SUPERVISOR">Supervisor de packing</option><option value="OPERARIO">Operario</option><option value="COMPRADOR">Comprador</option></select></label></>}<label>Correo<input name="email" type="email" required autoComplete="username"/></label><label>Contraseña<input name="password" type="password" minLength={register?12:1} required autoComplete={register?'new-password':'current-password'}/></label><button className="btn" disabled={busy}>{busy?'Procesando…':register?'Enviar solicitud':'Ingresar'}</button></form><p role="status">{message}</p><button className="btn ghost" onClick={()=>{setRegister(!register);setMessage('');}}>{register?'Volver al inicio de sesión':'Crear cuenta'}</button></section><p>Entorno local · acceso sujeto a aprobación administrativa.</p></div></main>;
}
