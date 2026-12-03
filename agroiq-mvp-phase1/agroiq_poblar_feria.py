"""Carga inicial de registros ilustrativos por API. Solo en una base nueva de feria."""
import getpass,json,sys,uuid,time
from pathlib import Path
from urllib.request import Request,build_opener,ProxyHandler
from urllib.error import HTTPError,URLError
from datetime import datetime,timedelta,timezone
from decimal import Decimal,ROUND_HALF_UP
BASE='http://backend:8080/api'
ASSETS=Path('/tmp/agroiq-feria-assets')
PASSWORD='AgroIQ-Feria-2026!'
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


ACCOUNTS=[
 ('supervisor.ica','Valeria Torres','Packing AgroIQ Ica','SUPERVISOR'),
 ('operario.ica','Diego Salazar','Packing AgroIQ Ica','OPERARIO'),
 ('supervisor.canete','Mariana Rojas','Packing AgroIQ Cañete','SUPERVISOR'),
 ('operario.canete','Luis Mendoza','Packing AgroIQ Cañete','OPERARIO'),
 ('aceite','Camila Paredes','Procesadora AgroIQ Aceites','COMPRADOR'),
 ('pulpa','Andrés Vega','Procesadora AgroIQ Pulpa','COMPRADOR'),
 ('pendiente','Lucía Flores','Packing AgroIQ Ica','OPERARIO'),
]
# key, packing, origin, kg, days ago, four source classes; empty reception for live capture.
BATCHES=[
 ('ICA-01','ica','Ica · Fundo Los Olivos',760,7,[0,2,0,2]),
 ('ICA-02','ica','Ica · Fundo San Pedro',540,6,[0,2,1,3]),
 ('ICA-03','ica','Ica · Fundo El Sol',680,5,[2,0,2,0]),
 ('ICA-04','ica','Ica · Fundo La Viña',420,4,[0,2,1,3]),
 ('ICA-05','ica','Ica · Fundo Los Pinos',350,3,[2,0,1,3]),
 ('ICA-06','ica','Ica · Fundo Vista Alegre',510,2,[0,2,0,2]),
 ('ICA-07','ica','Ica · Fundo Santa Lucía / comercial',600,1,[0,2,0,2]),
 ('ICA-08','ica','Ica · Fundo Santa Lucía / recepción',400,0,[]),
 ('CAN-01','canete','Cañete · Fundo El Valle',560,6,[0,2,0,2]),
 ('CAN-02','canete','Cañete · Fundo La Esperanza',430,4,[0,2,1,3]),
 ('CAN-03','canete','Cañete · Fundo San Miguel',720,2,[2,0,2,0]),
 ('CAN-04','canete','Cañete · Fundo La Costa',390,0,[0,2,1,3]),
]
# Illustrative quantities, not weights inferred from photos. 
# key -> oil kg, pulp kg, publish oil?
VALUES={'ICA-01':(400,120,True),'ICA-02':(300,100,True),'ICA-03':(350,140,True),'ICA-06':(250,100,False),'ICA-07':(300,150,True),'ICA-08':(240,100,False),'CAN-01':(300,120,True),'CAN-03':(420,180,True)}

def mail(k):return k+'@agroiq.local'
def wait_health():
 for _ in range(30):
  try:
   h=api('/health')
   if h.get('status')=='UP' and h.get('database',{}).get('schemaVersion')=='3' and h.get('ai',{}).get('modelLoaded') is True:return
  except (ApiError,RuntimeError):pass
  time.sleep(2)
 raise RuntimeError('Backend, esquema 3 o modelo no disponible; revisa /api/health.')

def check(condition,message):
 if not condition:raise RuntimeError(message)

def main():
 wait_health()
 manifest=json.loads((ASSETS/'manifest.json').read_text(encoding='utf-8'))
 pool={i:[] for i in range(4)}
 for item in manifest:
  photo=ASSETS/item['file'];check(photo.is_file(),f'Falta {photo.name}');pool[item['class']].append(photo)
 for i in range(4):check(len(pool[i])>=sum(x[-1].count(i) for x in BATCHES),f'Faltan imágenes clase {i}')
 adminmail=input('Correo administrador [admin@agroiq.local]: ').strip() or 'admin@agroiq.local'
 adminpw=getpass.getpass('Contraseña del administrador configurada en .env: ')
 tokens={}
 try:
  a=api('/auth/login','POST',body={'email':adminmail,'password':adminpw});del adminpw
  tokens['admin']=a['token'];check(a['user']['role']=='ADMIN','Se requiere administrador')
  at=tokens['admin'];check(not api('/admin/registrations',token=at),'La base no está vacía: hay solicitudes previas.')
  for key,name,company,role in ACCOUNTS:
   api('/auth/register','POST',body={'email':mail(key),'name':name,'company':company,'role':role,'password':PASSWORD})
  pending={r['email']:r for r in api('/admin/registrations',token=at)}
  for key,name,company,role in ACCOUNTS:
   if key=='pendiente':continue
   api('/admin/registrations/'+pending[mail(key)]['id']+'/approve','POST',token=at)
   u=api('/auth/login','POST',body={'email':mail(key),'password':PASSWORD});tokens[key]=u['token'];check(u['user']['companyName']==company and u['user']['role']==role,'Identidad no coincide')
  today=datetime.now(timezone(timedelta(hours=-5))).date();ids={};inspected=0;reviewed=0;offers={};supervisors={}
  for key,packing,origin,kg,days,classes in BATCHES:
   op=tokens['operario.'+packing];sup=tokens['supervisor.'+packing]
   b=api('/batches','POST',token=op,body={'origin':origin,'fechaRecepcion':str(today-timedelta(days=days)),'pesoKg':kg,'observaciones':'Palta Hass · registros ilustrativos de recepción y separación por destino.'})
   bid=b['id'];ids[key]=bid;supervisors[key]=sup
   for cls in classes:
    photo=pool[cls].pop(0)
    r=api(f'/batches/{bid}/inspections','POST',token=op,photo=photo);inspected+=1
    if cls in (0,2):
     api(f'/batches/{bid}/inspections/{r["id"]}/review','PATCH',token=sup,body={'category':'dp' if cls==0 else 'dm','note':'Revisión ilustrativa según anotación de la fotografía; requiere confirmación en operación física.'});reviewed+=1
   print(f'{bid} | {origin} | {kg} kg | {len(classes)} inspecciones',flush=True)
  for key,(oil,pulp,publish) in VALUES.items():
   sup=supervisors[key];bid=ids[key];catalog=api('/commerce/catalog',token=sup);dest={d['name']:d for d in catalog['destinations']}
   v=api(f'/batches/{bid}/valuation','PUT',token=sup,body={'mode':'REAL','lines':[{'destinationId':dest['Aceite de palta']['id'],'kg':oil},{'destinationId':dest['Pulpa y guacamole']['id'],'kg':pulp}]})
   check(Decimal(str(v['valuation']['totalKg']))==oil+pulp,'Valorización inconsistente')
   if publish:
    line=next(l for l in v['lines'] if l['destination']=='Aceite de palta');offer=api(f'/batches/{bid}/listings','POST',token=sup,body={'lineId':line['id'],'price':1.10,'pickupDate':str(today+timedelta(days=14)),'notes':'Retiro en almacén, previa coordinación. Registro ilustrativo.','eligible':True});offers[key]=offer['id']
    if key in ('ICA-01','ICA-03','CAN-01'):
     line=next(l for l in v['lines'] if l['destination']=='Pulpa y guacamole');offer=api(f'/batches/{bid}/listings','POST',token=sup,body={'lineId':line['id'],'price':1.60,'pickupDate':str(today+timedelta(days=14)),'notes':'Retiro en almacén, previa coordinación. Registro ilustrativo.','eligible':True});offers[key+'-PULPA']=offer['id'];supervisors[key+'-PULPA']=sup
  # Orders created through the real API. The presentation offer has a single 100 kg pending order.
  scenarios=[('ICA-01','aceite',180,'complete'),('ICA-01','pulpa',50,'accept'),('ICA-02','pulpa',120,'complete'),('ICA-02','aceite',40,'reject'),('ICA-03','aceite',140,'complete'),('ICA-03','pulpa',60,'cancel'),('ICA-07','aceite',100,'pending'),('CAN-01','pulpa',120,'complete'),('CAN-03','aceite',100,'accept'),('ICA-01-PULPA','pulpa',60,'complete'),('CAN-01-PULPA','pulpa',40,'pending')]
  for key,buyer,kg,state in scenarios:
   sup=supervisors[key];order=api('/orders','POST',token=tokens[buyer],body={'listingId':offers[key],'kg':kg});path='/orders/'+order['id']
   if state in ('accept','complete'):api(path+'/accept','POST',token=sup,body={})
   if state=='complete':
    done=api(path+'/complete','POST',token=sup,body={});gross=(Decimal(kg)*Decimal(str(order['price']))).quantize(Decimal('.01'));fee=(gross*Decimal('.04')).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
    check(Decimal(str(done['gross']))==gross and Decimal(str(done['commission']))==fee and Decimal(str(done['net']))==gross-fee,'Comisión inconsistente')
   elif state=='reject':api(path+'/reject','POST',token=sup,body={})
   elif state=='cancel':api(path+'/cancel','POST',token=tokens[buyer],body={})
  for key,oid in offers.items():
   o=api('/listings/'+oid,token=supervisors[key]);check(Decimal(str(o['available']))>=0 and sum(Decimal(str(o[x])) for x in ('available','reserved','sold'))==Decimal(str(o['kg'])),'Inventario inconsistente')
  for packing in ('ica','canete'):
   other='canete' if packing=='ica' else 'ica';sup=tokens['supervisor.'+packing]
   rows=api('/batches',token=sup);expected={ids[k] for k,p,*_ in BATCHES if p==packing};check({r['id'] for r in rows}==expected,'Lotes no coinciden')
   try:api('/batches/'+ids['CAN-01' if other=='canete' else 'ICA-01'],token=sup)
   except ApiError as e:check(e.code==404,'Error de aislamiento inesperado')
   else:raise RuntimeError('Fallo de aislamiento')
  print(f'\nCARGA COMPLETADA: {len(ids)} lotes, {inspected} inspecciones, {reviewed} revisadas, {len(VALUES)} valorizaciones, {len(offers)} ofertas, {len(scenarios)} pedidos.',flush=True)
  print('Recepción para el recorrido:',ids['ICA-08'],'| Pedido para el recorrido:',ids['ICA-07'])
 finally:
  for t in tokens.values():
   try:api('/auth/logout','POST',token=t)
   except Exception:pass
if __name__=='__main__':
 try:main()
 except (ApiError,RuntimeError,ValueError,OSError,KeyError) as e:
  print('ERROR:',e,file=sys.stderr);print('No repitas sobre una carga parcial. Usa un volumen nuevo; la base anterior queda intacta.',file=sys.stderr);sys.exit(1)
