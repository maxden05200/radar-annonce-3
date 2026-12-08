import json, os, re, tempfile
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

STATE=Path("docs/push_state.json")
def main():
    now=datetime.now(ZoneInfo("Europe/Paris"))
    day=now.date().isoformat()
    state=json.loads(STATE.read_text()) if STATE.exists() else {"pending":{},"last":""}
    page=Path("docs/index.html").read_text()
    match=re.search(r"const ADS=(.*?);let f=",page,re.S)
    if not match: raise ValueError("Annonces introuvables")
    for ad in json.loads(match[1]):
        if ad.get("is_new") and ad.get("type") in ("Voiture","Moto") and (ad.get("deal_score") or 0)>=80 and 0<ad.get("price",0)<=1500:
            state["pending"][ad["id"]]={k:ad.get(k) for k in ("title","type","price","deal_score")}
    def save():
        STATE.write_text(json.dumps(state,ensure_ascii=False))
    save()
    test=os.getenv("PUSH_TEST")=="true"
    if not test and (now.hour<19 or state["last"]==day or not state["pending"]): return
    sub=os.getenv("PUSH_SUBSCRIPTION"); key=os.getenv("VAPID_PRIVATE_KEY"); contact=os.getenv("ICLOUD_EMAIL")
    if not all((sub,key,contact)): print("Notifications non configurées"); return
    from pywebpush import webpush
    ads=list(state["pending"].values())
    if test: payload={"title":"Radar Auto Moto","body":"Notification de test réussie !","tag":"radar-test"}
    else:
        best=max(ads,key=lambda a:a["deal_score"])
        cars=sum(a["type"]=="Voiture" for a in ads)
        payload={"title":f"{len(ads)} nouvelles bonnes affaires","body":f"{cars} voitures · {len(ads)-cars} motos. Meilleure : {best['title']} — {best['price']} € ({best['deal_score']}/100)","tag":"radar-"+day}
    try:
        with tempfile.NamedTemporaryFile(mode="w",suffix=".pem") as f:
            f.write(key); f.flush()
            webpush(subscription_info=json.loads(sub),data=json.dumps(payload),vapid_private_key=f.name,vapid_claims={"sub":"mailto:"+contact},ttl=3600,timeout=20)
    except Exception as exc:
        print("Envoi non abouti :",type(exc).__name__); return
    print("Notification envoyée")
    if not test:
        state["last"]=day;state["pending"]={};save()
if __name__=="__main__": main()
