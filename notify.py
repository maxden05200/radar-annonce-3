import json, os, tempfile
from pathlib import Path
from datetime import datetime, time
from zoneinfo import ZoneInfo
from src import preferences
STATE=Path('docs/push_state.json')

def main():
    now=datetime.now(ZoneInfo('Europe/Paris'))
    day=now.date().isoformat()
    state=json.loads(STATE.read_text()) if STATE.exists() else {'pending':{},'last':''}
    test=os.getenv('PUSH_TEST')=='true'
    p=preferences.load() if not test else None
    p=p or {'notifications_enabled':True,'notification_frequency':'daily','notification_time':'19:00','notification_price_max':1500,'min_score':80}
    freq=p['notification_frequency']; limit=p['notification_price_max']; minimum=p['min_score']
    def save():
        STATE.write_text(json.dumps(state,ensure_ascii=False))
    def eligible(a):
        return a.get('type') in ('Voiture','Moto') and (a.get('deal_score') or 0)>=minimum and 0<(a.get('price') or 0)<=limit
    if not test:
        if not p['notifications_enabled'] or freq=='off':
            state['pending']={};save();print('Notifications désactivées');return
        ads=json.JSONDecoder().raw_decode(Path('docs/index.html').read_text().split('const ADS=',1)[1])[0]
        state['pending']={k:a for k,a in state['pending'].items() if eligible(a)}
        for a in ads:
            if a.get('is_first_detection', a.get('is_new', False)) and eligible(a):
                state['pending'][a['id']]={k:a.get(k) for k in ('title','type','price','deal_score')}
        save()
        iso=now.isocalendar(); period=f'{iso.year}-W{iso.week:02d}' if freq=='weekly' else day
        due=freq=='instant' or (now.time()>=time.fromisoformat(p['notification_time']) and (freq!='weekly' or now.weekday()==0) and state.get('last')!=period)
        print(f'Alertes : {freq}, plafond {limit} EUR, score {minimum}, {len(state["pending"])} en attente')
        if not due or not state['pending']:return
    sub=os.getenv('PUSH_SUBSCRIPTION');key=os.getenv('VAPID_PRIVATE_KEY');contact=os.getenv('ICLOUD_EMAIL')
    if not all((sub,key,contact)):print('Notifications non configurées');return
    from pywebpush import webpush
    if test:payload={'title':'Radar Auto Moto','body':'Notification de test réussie !','tag':'radar-test'}
    else:
        ads=list(state['pending'].values());best=max(ads,key=lambda a:a['deal_score']);cars=sum(a['type']=='Voiture' for a in ads)
        payload={'title':f'{len(ads)} nouvelles bonnes affaires','body':f'{cars} voitures · {len(ads)-cars} motos. Meilleure : {best["title"]} — {best["price"]} € ({best["deal_score"]}/100)','tag':'radar-'+now.isoformat()}
    try:
        with tempfile.NamedTemporaryFile(mode='w',suffix='.pem') as f:
            f.write(key);f.flush();webpush(subscription_info=json.loads(sub),data=json.dumps(payload),vapid_private_key=f.name,vapid_claims={'sub':'mailto:'+contact},ttl=3600,timeout=20)
    except Exception as exc:
        print('Envoi non abouti :',type(exc).__name__);return
    print('Notification envoyée')
    if not test:state['last']=period;state['pending']={};save()
if __name__=='__main__':main()
