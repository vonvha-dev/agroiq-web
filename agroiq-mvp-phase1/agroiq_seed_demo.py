"""AgroIQ Fase 2A: seed local por REST, sin SQL ni migraciones.
Ejecutar dentro de ai-service, con backend activo y dataset montado.
Datos ficticios; predicciones reales. No usar en produccion.
"""
import argparse
import getpass
import json
import sys
import uuid
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler
from urllib.error import HTTPError, URLError
from datetime import date, timedelta

BASE = 'http://backend:8080/api'
DATA = Path('/app/datasets/avocado/valid')
DEMO_PASSWORD = 'AgroIQ-Demo-2026!'
ACCOUNTS = [
    ('supervisor.ica','Supervisor Demo Ica','Packing Demo Ica','SUPERVISOR'),
    ('operario.ica','Operario Demo Ica','Packing Demo Ica','OPERARIO'),
    ('supervisor.canete','Supervisor Demo Cañete','Packing Demo Cañete','SUPERVISOR'),
    ('operario.canete','Operario Demo Cañete','Packing Demo Cañete','OPERARIO'),
    ('aceite','Comprador Demo Aceite','Aceites Demo Perú','COMPRADOR'),
    ('pulpa','Comprador Demo Pulpa','Pulpa Demo Perú','COMPRADOR'),
    ('pendiente','Operario Demo Pendiente','Packing Demo Ica','OPERARIO'),
]
# key, creator, supervisor, origin, kg, days ago, classes from dataset
BATCHES = [
    ('ICA-01','operario.ica','supervisor.ica','Ica - Fundo Demo Norte',500,2,[2,0,1]),
    ('ICA-02','supervisor.ica','supervisor.ica','Ica - Fundo Demo Sur',320,1,[2,0,3]),
    ('ICA-03','operario.ica','supervisor.ica','Ica - Fundo Demo Centro',180,0,[]),
    ('CAN-01','operario.canete','supervisor.canete','Cañete - Fundo Demo Valle',450,2,[2,1,0]),
    ('CAN-02','supervisor.canete','supervisor.canete','Cañete - Fundo Demo Costa',250,0,[0,2,3]),
]
OPENER = build_opener(ProxyHandler({}))
class ApiError(Exception):
    def __init__(self, code, message):
        self.code = code
        super().__init__(f'HTTP {code}: {message}')

def api(path, method='GET', token=None, body=None, photo=None):
    headers = {'Accept':'application/json'}
    data = None
    if token: headers['Authorization'] = 'Bearer '+token
    if body is not None:
        headers['Content-Type']='application/json'
        data=json.dumps(body,ensure_ascii=False).encode('utf-8')
    if photo is not None:
        boundary = uuid.uuid4().hex
        headers['Content-Type']='multipart/form-data; boundary='+boundary
        data=(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{photo.name}"\r\nContent-Type: image/jpeg\r\n\r\n'.encode() + photo.read_bytes() + f'\r\n--{boundary}--\r\n'.encode())
    try:
        with OPENER.open(Request(BASE+path,data=data,headers=headers,method=method),timeout=115) as response:
            raw=response.read()
            return json.loads(raw) if raw else None
    except HTTPError as exc:
        raw=exc.read().decode('utf-8','replace')
        try: message=json.loads(raw).get('message',raw)
        except (ValueError,AttributeError): message=raw
        raise ApiError(exc.code,str(message)[:300]) from None
    except URLError as exc:
        raise RuntimeError(f'No se pudo conectar a {BASE}: {exc.reason}') from None

def email(key): return key+'@demo.agroiq.local'
def login(mail,pw): return api('/auth/login','POST',body={'email':mail,'password':pw})
def expect_denied(path,token,codes,description):
    try: api(path,token=token)
    except ApiError as exc:
        if exc.code in codes:
            print(f'[OK] {description}: HTTP {exc.code}'); return
        raise
    raise RuntimeError('FALLO DE PERMISOS: '+description)

def image_pool():
    pools={i:[] for i in range(4)}
    for label in sorted((DATA/'labels').glob('*.txt')):
        lines=[line.split() for line in label.read_text().splitlines() if line.strip()]
        # Solo ejemplos de una instancia para respetar una fruta por inspeccion.
        if len(lines)!=1 or len(lines[0])!=5: continue
        cls=int(lines[0][0]); image=DATA/'images'/(label.stem+'.jpg')
        if cls in pools and image.is_file(): pools[cls].append(image)
    required={i:sum(classes.count(i) for *_,classes in BATCHES) for i in range(4)}
    for cls,n in required.items():
        if len(pools[cls])<n: raise RuntimeError(f'Faltan imagenes de clase {cls} en {DATA}: {len(pools[cls])}/{n}. Usa el dataset adaptado de Fase 1B.')
    return pools

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--solo-usuarios',action='store_true',help='Crea cuentas sin lotes ni fotos')
    args=parser.parse_args()
    print('AGROIQ DEMO LOCAL | no borra datos ni modifica contrasenas existentes.')
    print('Las cuentas demo tienen una contrasena conocida: no exponer el entorno a Internet.')
    admin_mail=input('Correo administrador [admin@agroiq.local]: ').strip() or 'admin@agroiq.local'
    admin_pw=getpass.getpass('Contrasena actual del administrador (no se muestra): ')
    pools=None if args.solo_usuarios else image_pool()
    tokens={}
    try:
        admin=login(admin_mail,admin_pw); del admin_pw
        tokens['admin']=admin['token']
        if admin['user']['role']!='ADMIN': raise RuntimeError('La cuenta ingresada no tiene rol ADMIN.')
        at=tokens['admin']
        for key,name,company,role in ACCOUNTS:
            try:
                api('/auth/register','POST',body={'email':email(key),'name':name,'company':company,'role':role,'password':DEMO_PASSWORD})
                print('[CREADA]',email(key))
            except ApiError as exc:
                if exc.code!=409: raise
                print('[EXISTE]',email(key))
        pending={row['email']:row for row in api('/admin/registrations',token=at)}
        for key,name,company,role in ACCOUNTS:
            row=pending.get(email(key))
            if row and (row['name'],row['company'],row['role'])!=(name,company,role):
                raise RuntimeError('Cuenta demo existente con identidad distinta: '+email(key))
            if key=='pendiente':
                if row:
                    try: login(email(key),DEMO_PASSWORD)
                    except ApiError as exc:
                        if exc.code!=403: raise
                        print('[OK] Cuenta pendiente bloqueada (403).')
                    else: raise RuntimeError('Cuenta pendiente pudo iniciar sesion.')
                else: print('[INFO] Cuenta pendiente ya fue procesada; no se cambia su estado.')
                continue
            if row:
                api('/admin/registrations/'+row['id']+'/approve','POST',token=at)
            session=login(email(key),DEMO_PASSWORD); tokens[key]=session['token']
            u=session['user']
            if (u['role'],u['companyName'])!=(role,company): raise RuntimeError('Rol o empresa no coincide: '+email(key))
            print('[ACTIVA]',email(key),role,company)
        if args.solo_usuarios: return
        assert pools is not None
        offsets={i:0 for i in range(4)}; ids={}
        for key,creator,supervisor,origin,kg,days,classes in BATCHES:
            ct=tokens[creator]; st=tokens[supervisor]
            marker='[AGROIQ DEMO V1 '+key+']'
            existing=[b for b in api('/batches',token=ct) if b['observaciones'].startswith(marker)]
            if len(existing)>1: raise RuntimeError('Lotes demo duplicados para '+key)
            if existing: batch=existing[0]
            else: batch=api('/batches','POST',token=ct,body={'origin':origin,'fechaRecepcion':str(date.today()-timedelta(days=days)),'pesoKg':kg,'observaciones':marker+' Datos ficticios. Imagenes de validacion del dataset CC BY 4.0; solo demostracion.'})
            bid=batch['id']; ids[key]=bid
            print('\n[LOTE]',key,bid,kg,'kg')
            rows={i['filename']:i for i in api(f'/batches/{bid}/inspections',token=ct)}
            for cls in classes:
                photo=pools[cls][offsets[cls]]; offsets[cls]+=1
                item=rows.get(photo.name)
                if item is None:
                    result=api(f'/batches/{bid}/inspections','POST',token=ct,photo=photo)
                    item={'id':result['id'],'category':None,'prediction':result['prediction']}
                    print('  [IA REAL]',photo.name,[(d['label'],round(d['confidence']*100,1)) for d in item['prediction']['detections']])
                else: print('  [EXISTE]',photo.name)
                # Simular decision del supervisor usando etiqueta publica, no certificar inocuidad ni calibre.
                if cls in (0,2) and item['category'] is None:
                    category='dp' if cls==0 else 'dm'
                    api(f'/batches/{bid}/inspections/{item["id"]}/review','PATCH',token=st,body={'category':category,'note':'DEMO: revision simulada segun etiqueta del dataset publico; no es certificacion de calidad ni inocuidad.'})
                    print('  [REVISION DEMO]',category)
                elif item['category'] is None: print('  [PENDIENTE] Requiere evidencia adicional.')
                else: print('  [REVISADA] Se conserva decision previa.')
        print('\nPRUEBAS DE PERMISOS')
        expect_denied('/batches/'+ids['ICA-01'],tokens['supervisor.canete'],{404,403},'Cañete no accede al lote Ica')
        expect_denied('/batches/'+ids['CAN-01'],tokens['supervisor.ica'],{404,403},'Ica no accede al lote Cañete')
        expect_denied('/admin/registrations',tokens['operario.ica'],{403},'Operario no accede a aprobaciones')
        expect_denied('/batches',tokens['aceite'],{403},'Comprador no accede a lotes privados')
        for key in ('supervisor.ica','supervisor.canete'):
            print('\n[DASHBOARD]',key,json.dumps(api('/dashboard',token=tokens[key]),ensure_ascii=False))
        print('\nLISTO. Abre http://localhost:3000 y usa las cuentas demo.')
    finally:
        for token in tokens.values():
            try: api('/auth/logout','POST',token=token)
            except Exception: pass

if __name__=='__main__':
    try: main()
    except (ApiError,RuntimeError,ValueError,OSError) as exc:
        print('\nERROR:',exc,file=sys.stderr)
        print('Puedes repetir el script: reutiliza las cuentas y lotes demo existentes.',file=sys.stderr)
        sys.exit(1)
