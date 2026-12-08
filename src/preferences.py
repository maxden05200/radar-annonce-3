"""Preferences privees, session utilisateur a droits limites."""
import os
import requests
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

NAMES={'autoscout24':'AutoScout24','paruvendu_auto':'ParuVendu-auto','paruvendu_moto':'ParuVendu-moto','motostation':'motostation'}
def load():
    url=os.getenv('SUPABASE_URL','').rstrip('/')
    if not url: return None
    key=os.environ['SUPABASE_PUBLISHABLE_KEY']
    h={'apikey':key}
    r=requests.post(url+'/auth/v1/token?grant_type=password',headers=h,json={'email':os.environ['SUPABASE_EMAIL'],'password':os.environ['SUPABASE_PASSWORD']},timeout=20)
    r.raise_for_status(); session=r.json()
    uid=os.environ['SUPABASE_USER_ID']
    if session['user']['id']!=uid: raise ValueError('Compte Supabase inattendu')
    h['Authorization']='Bearer '+session['access_token']
    r=requests.get(url+'/rest/v1/radar_preferences',headers=h,params={'user_id':'eq.'+uid,'select':'*'},timeout=20);r.raise_for_status()
    rows=r.json()
    if len(rows)!=1: raise ValueError('Preferences introuvables')
    return rows[0]

def apply(cfg,p):
    if not p: return cfg
    lo,hi=int(p['price_min']),int(p['price_max']); radius=int(p['radius_km']); postal=p['postal_code']
    if not 0<=lo<=hi or not 1<=radius<=500: raise ValueError('Budget ou rayon invalide')
    cfg['price']={'min':lo,'max':hi}
    cfg['home'].update(city=p['city'],zipcode=postal,radius_km=radius)
    selected=set(p['sources']); kind=p['vehicle_type']; sources=[]
    for s in cfg['sources']:
        name=s['name'].strip(); k=next((k for k,v in NAMES.items() if v==name),None)
        if k not in selected or (kind!='all' and (s['type'].lower()=='moto')!=(kind=='moto')): continue
        u=urlsplit(s['url']); q=dict(parse_qsl(u.query))
        if k=='autoscout24': q.update(pricefrom=lo,priceto=hi,zip=postal,zipr=radius)
        elif k.startswith('paruvendu'):
            if postal!='05200':
                r=requests.get('https://geo.api.gouv.fr/communes',params={'codePostal':postal,'fields':'nom,code'},timeout=15);r.raise_for_status()
                matches=[x for x in r.json() if x['nom'].casefold()==p['city'].strip().casefold()]
                if len(matches)!=1: raise ValueError('Commune ParuVendu non resolue')
                q['codeINSEE']=matches[0]['code']+',,'
            elif p['city'].strip().casefold()!='embrun': raise ValueError('Ville et code postal incoherents')
            q.update(px0=lo,px1=hi,ray=radius)
        else: q.update(price_max=hi) # zone historique, pas de rayon arbitraire
        s['url']=urlunsplit(u._replace(query=urlencode(q)));sources.append(s)
    cfg['sources']=sources;cfg['leboncoin_mail']['enabled']='leboncoin' in selected
    return cfg

def matches(a,p):
    if not p:return True
    kind=p['vehicle_type']; flags={f['id'] for f in a.get('flags',[])}
    return (kind=='all' or (a['type'].lower()=='moto')==(kind=='moto')) and p['price_min']<=a['price']<=p['price_max'] and (p['mileage_max'] is None or a.get('km') is not None and a['km']<=p['mileage_max']) and (p['year_min'] is None or a.get('year') is not None and a['year']>=p['year_min']) and (p['include_parts'] or 'pieces' not in flags) and (p['include_lots'] or 'lot' not in flags)
