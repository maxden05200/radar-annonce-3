"""Private beta snapshots. Never write personal data to Git or Pages."""
import copy, json, os, time
from datetime import datetime, timezone
import requests, yaml
from src import preferences, generic, score

KEYS=('vehicle_type','price_min','price_max','city','postal_code','radius_km','mileage_max','year_min','include_parts','include_lots','sources')
PUBLIC=('id','source','type','title','price','km','year','city','url','image','published','score','deal_score','cost_per_1000km','flags','suspicious','is_new','first_seen')

def criteria(p): return {k:p[k] for k in KEYS}

def collect(cfg,p,cache):
    cfg=preferences.apply(copy.deepcopy(cfg),p)
    notes=['Rayon appliqué par AutoScout24 et ParuVendu ; distance exacte non vérifiée.']
    owner = bool(os.environ.get('SUPABASE_USER_ID')) and p['user_id'] == os.environ['SUPABASE_USER_ID']
    mail_enabled = owner and 'leboncoin' in p['sources']
    cfg['leboncoin_mail']['enabled']=False
    if mail_enabled: notes.append('Leboncoin : alertes mail existantes, zone fixe.')
    if owner and 'motostation' in p['sources']: notes.append('Motostation : zone historique fixe.')
    raw=[]
    for src in cfg['sources']:
        if src['name'].strip().lower()=='motostation' and not owner: continue
        key=(src['name'],src['url'])
        if key not in cache:
            one=copy.deepcopy(cfg);one['sources']=[src]
            cache[key]=generic.fetch(one)
        raw.extend(copy.deepcopy(cache[key]))
    if mail_enabled:
        from src import leboncoin_mail
        raw.extend(leboncoin_mail.fetch(cfg))
    for a in raw: a['type']='Moto' if a['type'].lower()=='moto' else 'Voiture'
    ads=score.enrich(list({a['id']:a for a in raw}.values()),cfg)
    return [a for a in ads if preferences.matches(a,p)][:cfg['top_n']], ' '.join(notes)

def snapshot(ads,old,now):
    seen=dict(old.get('seen',{})); initialized=bool(old)
    for a in ads:
        first=seen.setdefault(a['id'],now if initialized else 0)
        a['first_seen']=first; a['is_new']=0<first<=now and now-first<86400
    return [{k:a.get(k) for k in PUBLIC} for a in ads],seen

def activity(outcome,detail):
    try:
        key=os.environ['SUPABASE_SERVICE_ROLE_KEY']
        r=requests.post(os.environ['SUPABASE_URL'].rstrip('/')+'/rest/v1/radar_activity',headers={'apikey':key,'Authorization':'Bearer '+key},json={'kind':'scan','outcome':outcome,'detail':detail[:120]},timeout=10)
        if not r.ok: print('Journal activité indisponible:',r.status_code)
    except Exception: print('Journal activité indisponible')

def main():
    base=os.environ['SUPABASE_URL'].rstrip('/')+'/rest/v1/'
    key=os.environ['SUPABASE_SERVICE_ROLE_KEY']; h={'apikey':key,'Authorization':'Bearer '+key}
    def call(method,table,**kw):
        r=requests.request(method,base+table,headers=h,timeout=40,**kw)
        if not r.ok: raise RuntimeError(f'Supabase {table}: HTTP {r.status_code}')
        return r.json() if r.content else None
    rows=call('GET','radar_preferences',params={'select':'*','order':'user_id','limit':11})
    access={a['user_id']:a for a in call('GET','radar_access')}
    rows=[p for p in rows if access.get(p['user_id'],{}).get('active')]
    if len(rows)>10: raise RuntimeError('Beta limitée à 10 comptes')
    cfg=yaml.safe_load(open('config.yaml'));cache={};errors=0
    for i,p in enumerate(rows,1):
        try:
            old=call('GET','radar_results',params={'user_id':'eq.'+p['user_id'],'select':'seen,updated_at,criteria'})
            effective={**p,'sources':[s for s in p['sources'] if s in access[p['user_id']]['sources']]}
            free=access[p['user_id']]['tier']=='free' and p['user_id']!=os.environ.get('SUPABASE_USER_ID')
            if free and old and old[0].get('updated_at') and time.time()-datetime.fromisoformat(old[0]['updated_at'].replace('Z','+00:00')).timestamp()<21600:
                print(f'Compte {i}: collecte Free différée'); continue
            ads,notes=collect(cfg,effective,cache); now=time.time()
            ads,seen=snapshot(ads,old[0] if old else {},now)
            payload=dict(user_id=p['user_id'],ads=ads,seen=seen,criteria=criteria(p),notes=notes,updated_at=datetime.now(timezone.utc).isoformat())
            r=requests.post(base+'radar_results',headers={**h,'Prefer':'resolution=merge-duplicates'},params={'on_conflict':'user_id'},json=payload,timeout=40)
            if not r.ok: raise RuntimeError(f'Ecriture HTTP {r.status_code}')
            favorites=call('GET','radar_favorites',params={'user_id':'eq.'+p['user_id'],'select':'ad_id,ad,history'})
            current={a['id']:a for a in ads}
            for fav in favorites:
                ad=current.get(fav['ad_id'])
                if not ad: continue
                history=fav['history'] or []
                if not history or history[-1]['price']!=ad['price']:
                    history.append({'price':ad['price'],'at':datetime.now(timezone.utc).isoformat()})
                call('PATCH','radar_favorites',params={'user_id':'eq.'+p['user_id'],'ad_id':'eq.'+fav['ad_id']},json={'ad':ad,'history':history})
            print(f'Compte {i}: {len(ads)} annonces'); activity('ok',f'{len(ads)} annonces')
        except Exception as e:
            errors+=1;print(f'Compte {i}: échec ({type(e).__name__})'); activity('error',type(e).__name__)
    if errors: raise SystemExit(1)
if __name__=='__main__':main()
