import os,json,tempfile
from datetime import datetime,time,timezone
from zoneinfo import ZoneInfo
from urllib.parse import urlsplit
import requests
from pywebpush import webpush,WebPushException

def allowed(s):
    u=urlsplit(s['endpoint']); h=u.hostname or ''
    return u.scheme=='https' and not u.username and not u.password and u.port in (None,443) and (h in ('fcm.googleapis.com','updates.push.services.mozilla.com','web.push.apple.com') or h.endswith('.push.apple.com') or h.endswith('.notify.windows.com'))

def plan(p,r,state,now,created,free=False):
    state=dict(state); sent=set(state.get('sent',[])); pending=state.get('pending',{})
    if not p['notifications_enabled'] or p['notification_frequency']=='off':
        state['pending']={}; state['cutoff']=now.timestamp(); return state,False,''
    if any(p.get(k)!=v for k,v in r['criteria'].items()): return state,False,''
    cutoff=max(created,state.get('cutoff',0)); freq=p['notification_frequency']
    def eligible(a): return 0<(a.get('price') or 0)<=p['notification_price_max'] and (free or (a.get('deal_score') is not None and a['deal_score']>=p['min_score']))
    pending={k:a for k,a in pending.items() if eligible(a) and k not in sent}
    for a in r['ads']:
        if a.get('first_seen',0)>cutoff and a['id'] not in sent and eligible(a): pending[a['id']]={k:a.get(k) for k in ('price','deal_score')}
    state['pending']=pending
    iso=now.isocalendar(); period=f'{iso.year}-W{iso.week:02d}' if freq=='weekly' else now.date().isoformat()
    due=freq=='instant' or (now.time()>=time.fromisoformat(p['notification_time']) and state.get('last')!=period and (freq!='weekly' or now.weekday()==0))
    return state,bool(pending and due),period

def activity(outcome,detail):
    try:
        key=os.environ['SUPABASE_SERVICE_ROLE_KEY']
        r=requests.post(os.environ['SUPABASE_URL'].rstrip('/')+'/rest/v1/radar_activity',headers={'apikey':key,'Authorization':'Bearer '+key},json={'kind':'push','outcome':outcome,'detail':detail[:120]},timeout=10)
        if not r.ok: print('Journal activité indisponible:',r.status_code)
    except Exception: print('Journal activité indisponible')

def main():
    base=os.environ['SUPABASE_URL'].rstrip('/')+'/rest/v1/'; key=os.environ['SUPABASE_SERVICE_ROLE_KEY']; h={'apikey':key,'Authorization':'Bearer '+key}
    def call(method,table,params=None,data=None):
        r=requests.request(method,base+table,headers={**h,'Prefer':'resolution=merge-duplicates'},params=params,json=data,timeout=40)
        if not r.ok: raise RuntimeError(f'{table}: HTTP {r.status_code}')
        return r.json() if r.content else None
    prefs={p['user_id']:p for p in call('GET','radar_preferences')}; results={r['user_id']:r for r in call('GET','radar_results')}; states={s['endpoint']:s['state'] for s in call('GET','radar_notification_state')}
    access={a['user_id']:a for a in call('GET','radar_access')}
    now=datetime.now(ZoneInfo('Europe/Paris')); errors=0
    with tempfile.NamedTemporaryFile(mode='w',suffix='.pem') as f:
        f.write(os.environ['VAPID_PRIVATE_KEY']);f.flush()
        for sub in call('GET','radar_push_subscriptions'):
            endpoint=sub['endpoint']; uid=sub['user_id']; p=prefs.get(uid); r=results.get(uid)
            if not p or not r or not access.get(uid,{}).get('active'): continue
            try:
                if not allowed(sub['subscription']): continue
                created=datetime.fromisoformat(sub['created_at'].replace('Z','+00:00')).timestamp()
                state,due,period=plan(p,r,states.get(endpoint,{}),now,created,access[uid]['tier']=='free' and uid!=os.environ.get('SUPABASE_USER_ID'))
                def save(): call('POST','radar_notification_state',{'on_conflict':'endpoint'},{'endpoint':endpoint,'state':state})
                save()
                if not due: continue
                # Generic text prevents personal listing details appearing on a shared lock screen.
                payload={'title':'Mon Radar','body':f'{len(state["pending"])} nouvelles bonnes affaires. Connecte-toi pour les consulter.','tag':'radar-personal','personal':True}
                try: webpush(subscription_info=sub['subscription'],data=json.dumps(payload),vapid_private_key=f.name,vapid_claims={'sub':'mailto:'+os.environ['ICLOUD_EMAIL']},ttl=3600,timeout=20)
                except WebPushException as e:
                    if e.response is not None and e.response.status_code in (404,410): call('DELETE','radar_push_subscriptions',{'endpoint':'eq.'+endpoint});continue
                    raise
                state['sent']=list(set(state.get('sent',[]))|set(state['pending']));state['pending']={};state['last']=period;save();print('Notification personnelle envoyée'); activity('ok','Envoi push accepté')
            except Exception as e: errors+=1;print('Échec notification:',type(e).__name__); activity('error',type(e).__name__)
    if errors: raise SystemExit(1)
if __name__=='__main__':main()
