"""Integration smoke test. Creates a NEW synthetic 400 kg lot per run; no deletion.
Run inside ai-service using the existing approved demo accounts. No external network.
"""
import json
import urllib.request
import urllib.error
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

BASE = 'http://backend:8080/api'
PASSWORD = 'AgroIQ-Demo-2026!'
TOKENS = []

def call(path, method='GET', body=None, token=None, expected=None):
    headers = {'Accept': 'application/json'}
    if token: headers['Authorization'] = 'Bearer ' + token
    if body is not None: headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(BASE+path, data=None if body is None else json.dumps(body).encode(), headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            raw = r.read(); status = r.status
    except urllib.error.HTTPError as e:
        status = e.code; raw = e.read()
    if expected is not None:
        if status not in expected: raise RuntimeError(f'{method} {path}: esperaba {expected}, recibí {status}: {raw[:500]!r}')
    elif not 200 <= status < 300:
        raise RuntimeError(f'{method} {path}: HTTP {status}: {raw[:500]!r}')
    return json.loads(raw) if raw else None

def login(name):
    r = call('/auth/login','POST',{'email':name+'@demo.agroiq.local','password':PASSWORD})
    TOKENS.append(r['token']); return r['token']

def check(cond, text):
    if not cond: raise AssertionError(text)
    print('[OK]',text,flush=True)

def equals(n, expected): return Decimal(str(n)) == Decimal(str(expected))

def main():
    s=login('supervisor.ica'); op=login('operario.ica'); other=login('supervisor.canete'); buyer=login('aceite'); buyer2=login('pulpa')
    now=datetime.now(timezone(timedelta(hours=-5))).date()
    catalog=call('/commerce/catalog',token=s)
    active=[d for d in catalog['destinations'] if d['active']]
    if not active: raise RuntimeError('Activa un destino en Configuración antes de probar.')
    dest=next((d for d in active if d['name']=='Aceite de palta'),active[0])
    b=call('/batches','POST',{'origin':'PRUEBA B2B '+uuid4().hex[:8],'fechaRecepcion':str(now),'pesoKg':400,'observaciones':'Datos sintéticos para pruebas de integración; no representa producto real.'},s)
    bid=b['id']; path='/batches/'+bid; print('Lote de prueba:',bid,flush=True)
    body={'mode':'REAL','lines':[{'destinationId':dest['id'],'kg':300}]}
    call(path+'/valuation','PUT',body,op,{403}); check(True,'Operario no puede valorizar')
    call(path+'/valuation',token=other,expected={404}); check(True,'Otro packing no puede consultar valorización')
    call(path+'/valuation','PUT',{'mode':'ESTIMATED','lines':[]},s,{400}); check(True,'No estima si no hay inspecciones')
    call(path+'/valuation','PUT',{'mode':'REAL','lines':[{'destinationId':dest['id'],'kg':401}]},s,{400}); check(True,'No admite distribuir más de 400 kg')
    v=call(path+'/valuation','PUT',body,s);check(equals(v['valuation']['totalKg'],300),'Valorización de 300 kg guardada')
    pub={'lineId':v['lines'][0]['id'],'price':1.10,'pickupDate':str(now+timedelta(days=7)),'notes':'Oferta sintética generada por prueba de integración','eligible':True}
    call(path+'/listings','POST',{**pub,'eligible':False},s,{400});check(True,'No publica sin confirmación de aptitud')
    offer=call(path+'/listings','POST',pub,s); oid=offer['id']; check(equals(offer['available'],300),'Oferta con 300 kg disponibles')
    call(path+'/valuation','PUT',body,s,{409});check(True,'Valorización bloqueada después de publicar')
    call(path+'/listings','POST',pub,s,{409});check(True,'No duplica una oferta')
    check(any(x['id']==oid for x in call('/listings',token=buyer)),'Comprador encuentra la oferta')
    call(path+'/valuation',token=buyer,expected={403});check(True,'Comprador no accede a datos privados')
    a=call('/orders','POST',{'listingId':oid,'kg':200},buyer)
    b2=call('/orders','POST',{'listingId':oid,'kg':150},buyer2)
    check(equals(call('/listings/'+oid,token=s)['available'],300),'Pendiente no reserva stock')
    call('/orders/'+a['id']+'/accept','POST',{},buyer,{403});check(True,'Comprador no puede aceptar su pedido')
    call('/orders/'+a['id']+'/accept','POST',{},s);o=call('/listings/'+oid,token=s)
    check(equals(o['reserved'],200) and equals(o['available'],100),'Aceptación reserva 200 kg')
    call('/orders/'+b2['id']+'/accept','POST',{},s,{409});check(True,'No permite sobreventa al aceptar segundo pedido')
    call('/orders/'+b2['id']+'/reject','POST',{},s)
    c=call('/orders','POST',{'listingId':oid,'kg':50},buyer2);call('/orders/'+c['id']+'/accept','POST',{},s);call('/orders/'+c['id']+'/cancel','POST',{},s)
    check(equals(call('/listings/'+oid,token=s)['available'],100),'Cancelar aceptado libera 50 kg')
    call('/orders/'+a['id']+'/complete','POST',{},other,{404});check(True,'Otro packing no puede completar un pedido')
    final=call('/orders/'+a['id']+'/complete','POST',{},s);o=call('/listings/'+oid,token=s)
    check(final['status']=='COMPLETED' and equals(final['gross'],220) and equals(final['commission'],8.80) and equals(final['net'],211.20),'Venta demo S/220; comisión S/8.80; neto S/211.20')
    check(equals(o['sold'],200) and equals(o['reserved'],0) and equals(o['available'],100),'Stock final: 200 vendidos, 0 reservados, 100 disponibles')
    call('/orders/'+a['id']+'/complete','POST',{},s,{409});check(True,'No permite completar dos veces')
    print('PRUEBAS B2B COMPLETADAS. Lote:',bid,flush=True)

if __name__=='__main__':
    try: main()
    finally:
        for t in TOKENS:
            try: call('/auth/logout','POST',{},t)
            except Exception: pass
