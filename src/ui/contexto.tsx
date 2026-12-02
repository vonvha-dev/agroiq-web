import {createContext,useContext,useMemo,useState,type ReactNode} from 'react';
import {useAuth} from './auth';
export type Perfil='packing'|'comprador';
interface ContextoApp {perfil:Perfil;loteContexto:string|null;fijarLoteContexto:(id:string|null)=>void;}
const Contexto=createContext<ContextoApp|null>(null);
export function ContextoAppProvider({children}:{children:ReactNode}){const {user}=useAuth();const [loteContexto,fijarLoteContexto]=useState<string|null>(null);const perfil:Perfil=user.role==='COMPRADOR'?'comprador':'packing';const valor=useMemo(()=>({perfil,loteContexto,fijarLoteContexto}),[perfil,loteContexto]);return <Contexto.Provider value={valor}>{children}</Contexto.Provider>;}
export function useContextoApp(){const valor=useContext(Contexto);if(!valor)throw new Error('Falta contexto');return valor;}
