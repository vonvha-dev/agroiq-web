export type Role = 'ADMIN' | 'SUPERVISOR' | 'OPERARIO' | 'COMPRADOR';
export interface User { id: string; email: string; name: string; role: Role; companyId: string | null; companyName: string | null }
export interface Batch { id: string; packing: string; origin: string; fechaRecepcion: string; pesoKg: number; observaciones: string; responsable: string; creadoEn: string; total: number; revisadas: number }
export interface Detection { label: string; confidence: number; bbox: number[] }
export type Measurement = { status: 'NOT_MEASURED'; reason: string } | { status: 'ESTIMATED'; method: string; markerId: number; markerMm: number; diameterMm: number; lengthMm: number; fruitBox: number[][]; markerCorners: number[][]; note: string };
export interface Prediction { modelVersion: string; device: string; imageWidth: number; imageHeight: number; detections: Detection[]; suggestedCategory: string | null; inferenceTimeMs: number; measurement?: Measurement }
export interface Inspection { id: string; filename: string; category: string | null; note: string | null; prediction: Prediction; fecha: string; reviewedAt: string | null }
const KEY = 'agroiq.auth.v2';
export function token() { return sessionStorage.getItem(KEY); }
export function setToken(value: string | null) { if(value) sessionStorage.setItem(KEY,value); else sessionStorage.removeItem(KEY); }
async function request(path: string, init: RequestInit = {}) {
  const headers = new Headers(init.headers); const auth=token(); if(auth) headers.set('Authorization',`Bearer ${auth}`);
  if(init.body && !(init.body instanceof FormData)) headers.set('Content-Type','application/json');
  const response=await fetch(`/api${path}`,{...init,headers});
  if(!response.ok){let message=`Error ${response.status}`;try { const body=await response.json(); if(body.message) message=body.message; }catch { /* non-JSON proxy errors */ }
    if(response.status===401 && auth && path!=='/auth/login'){setToken(null);window.dispatchEvent(new Event('agroiq:logout'));} throw new Error(message);}
  return response;
}
export async function api<T>(path:string,init:RequestInit={}):Promise<T>{const res=await request(path,init);return (res.status===204?undefined:await res.json()) as T;}
export async function imageBlob(path:string){return (await request(path)).blob();}
export const jsonBody=(value:unknown)=>JSON.stringify(value);
export const errorText=(e:unknown)=>e instanceof Error?e.message:String(e);
