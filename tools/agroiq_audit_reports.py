import sys, glob, zipfile, xml.etree.ElementTree as ET, json, re
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path
NS={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
def read_xlsx(path):
    sections=[]
    with zipfile.ZipFile(path) as z:
        for i,s in enumerate(ET.fromstring(z.read('xl/workbook.xml')).findall('m:sheets/m:sheet',NS),1):
            rows=[]
            for r in ET.fromstring(z.read(f'xl/worksheets/sheet{i}.xml')).findall('m:sheetData/m:row',NS):
                row=[]
                for c in r:
                    v=c.findtext('m:v',namespaces=NS); t=c.findtext('m:is/m:t',namespaces=NS)
                    row.append(float(v) if v is not None else t)
                rows.append(row)
            sections.append({'name':s.attrib['name'],'headers':rows[0],'rows':rows[1:]})
    return sections

def audit(path):
    secs=read_xlsx(path); tab={s['name']:[dict(zip(s['headers'],r)) for r in s['rows']] for s in secs}; info=dict((r['Campo'],r['Valor']) for r in tab['Información']); summary={r['Indicador']:D(str(r['Valor'])) for r in tab['Resumen']}; lots=tab['Lotes']; offers=tab['Ofertas e inventario']; orders=tab['Pedidos']; complete=[o for o in orders if o['Estado']=='Completado']; accepted=[o for o in orders if o['Estado']=='Aceptado']; results=[]
    def check(name,actual,expected):
        ok=actual==expected; results.append((name,ok));
        if not ok: print(f'  ERROR {name}: {actual!r} != {expected!r}')
    def total(rows,key):return sum((D(str(r[key])) for r in rows),D(0))
    def money(x):return x.quantize(D('.01'),rounding=ROUND_HALF_UP)
    rec={'Lotes':len(lots),'Peso de descarte registrado (kg)':total(lots,'Peso descarte (kg)'),'Inspecciones':total(lots,'Inspecciones'),'Revisadas':total(lots,'Revisadas'),'Pendientes':total(lots,'Inspecciones')-total(lots,'Revisadas'),'Stock publicado (kg)':total(offers,'Publicado (kg)'),'Stock disponible (kg)':total(offers,'Disponible (kg)'),'Stock reservado (kg)':total(offers,'Reservado (kg)'),'Stock vendido (kg)':total(offers,'Vendido (kg)'),'Pedidos completados':len(complete),'Ventas brutas completadas (S/)':total(complete,'Bruto (S/)'),'Comisión registrada 4% (S/)':total(complete,'Comisión registrada (S/)'),'Ingreso neto del packing (S/)':total(complete,'Neto registrado (S/)')}
    for k,v in rec.items():check('Resumen '+k,summary[k],v)
    ids={l['Lote'] for l in lots}; check('Ofertas dentro del alcance',all(o['Lote'] in ids for o in offers),True);check('Pedidos dentro del alcance',all(o['Lote'] in ids for o in orders),True)
    check('IDs de lote únicos',len(ids),len(lots));check('Vendidos vs pedidos completados',rec['Stock vendido (kg)'],total(complete,'Cantidad (kg)'));check('Reservados vs aceptados',rec['Stock reservado (kg)'],total(accepted,'Cantidad (kg)'))
    for o in offers:
        check('Balance de oferta '+o['Oferta'],D(str(o['Publicado (kg)'])),sum(D(str(o[k])) for k in ('Disponible (kg)','Reservado (kg)','Vendido (kg)')));check('Stock no negativo',all(o[k]>=0 for k in ('Disponible (kg)','Reservado (kg)','Vendido (kg)')),True)
    for o in orders:
        gross=money(D(str(o['Cantidad (kg)']))*D(str(o['Precio (S/ kg)']))); fee=money(gross*D('.04'));check('Bruto '+o['Pedido'],D(str(o['Bruto (S/)'])),gross)
        if o['Estado']=='Completado':
            check('Comisión '+o['Pedido'],D(str(o['Comisión registrada (S/)'])),fee);check('Neto '+o['Pedido'],D(str(o['Neto registrado (S/)'])),gross-fee)
        else:
            check('Comisión proyectada '+o['Pedido'],D(str(o['Comisión calculada (S/)'])),fee);check('Sin ingresos registrados '+o['Pedido'],o['Comisión registrada (S/)'] is None and o['Neto registrado (S/)'] is None,True)
    if 'Clasificación general' in tab:
        cats=tab['Clasificación general'];check('Conteo categorías',total(cats,'Inspecciones'),rec['Inspecciones']);check('Pendientes por categoría',total([c for c in cats if c['Categoría']=='Pendiente de revisión'],'Inspecciones'),rec['Pendientes'])
    if 'Clasificación' in tab:
        rows=tab['Clasificación'];check('Inspecciones detalle',len(rows),rec['Inspecciones']);check('Revisadas detalle',sum(r['Categoría confirmada']!='Pendiente de revisión' for r in rows),rec['Revisadas'])
    print(info['Empresa'],info['Reporte'],f'{sum(ok for _,ok in results)}/{len(results)} controles OK')
    return info,secs,ids,results,summary
if __name__=='__main__':
    paths=[p for arg in sys.argv[1:] for p in glob.glob(arg)]
    if not paths: raise SystemExit('Uso: python agroiq_audit_reports.py "AgroIQ-*.xlsx"')
    audits=[audit(p) for p in paths]; overall=all(ok for _,_,_,r,_ in audits for _,ok in r)
    for i,(a,_,ids,_,_) in enumerate(audits):
        for b,_,other,_,_ in audits[i+1:]:
            if a['Empresa']!=b['Empresa'] and ids&other:print('ERROR: lotes compartidos entre empresas',ids&other);overall=False
    print('RESULTADO:', 'OK' if overall else 'REVISAR')
    sys.exit(0 if overall else 1)
