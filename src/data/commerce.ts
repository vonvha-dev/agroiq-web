import {api,jsonBody} from './api';
export interface Destination {id:string;name:string;price:number;active:boolean}
export interface Rule {category:string;destinationId:string}
export interface Catalog {destinations:Destination[];rules:Rule[]}
export interface Line {id:string;destinationId:string;destination:string;kg:number;price:number;value:number}
export interface Valuation {weightKg:number;counts:{category:string;total:number}[];catalog:Catalog;locked:boolean;valuation:{mode:'REAL'|'ESTIMATED';sampleCount:number;totalKg:number;gross:number;updatedAt:string}|null;lines:Line[]}
export interface Offer {id:string;batchId:string;lineId:string;sellerId:string;seller:string;destination:string;kg:number;price:number;pickupDate:string;notes:string;reserved:number;sold:number;available:number}
export interface Order {id:string;listingId:string;batchId:string;destination:string;seller:string;buyer:string;kg:number;price:number;gross:number;commission:number;net:number;status:'PENDING'|'ACCEPTED'|'REJECTED'|'CANCELLED'|'COMPLETED';createdAt:string}
export const statusNames:Record<Order['status'],string>={PENDING:'Pendiente',ACCEPTED:'Aceptado',REJECTED:'Rechazado',CANCELLED:'Cancelado',COMPLETED:'Completado'};
export const soles=(n:number)=>new Intl.NumberFormat('es-PE',{style:'currency',currency:'PEN'}).format(n);
export const kg=(n:number)=>`${new Intl.NumberFormat('es-PE',{maximumFractionDigits:3}).format(n)} kg`;
export const today=()=>new Intl.DateTimeFormat('en-CA',{timeZone:'America/Lima',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());
export function write<T>(path:string,body:unknown,method='POST'){return api<T>(path,{method,body:jsonBody(body)});}
