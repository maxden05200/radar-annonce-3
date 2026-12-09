"""Genere docs/index.html (page statique, lisible sur mobile)."""
import html
import json
from datetime import datetime
from zoneinfo import ZoneInfo

PAGE = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Radar Auto Moto</title>
<link rel="manifest" href="manifest.json">
<meta name="theme-color" content="#16352a">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="Radar Auto Moto">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<style>
:root{--bg:#f6f5f2;--card:#fff;--ink:#1d1d1b;--mute:#6b6a65;--acc:#1f6f4a;--bad:#b3382c}
@media(prefers-color-scheme:dark){:root{--bg:#161614;--card:#222220;--ink:#eee;--mute:#9a9992;--acc:#5cc58f;--bad:#e5766a}}
*{box-sizing:border-box}body{margin:0;font:15px/1.4 system-ui,sans-serif;background:var(--bg);color:var(--ink)}
header{padding:16px;padding-top:max(16px,env(safe-area-inset-top));position:sticky;top:0;background:var(--bg);z-index:2;border-bottom:1px solid #8884}
h1{margin:0 0 4px;font-size:20px}.sub{color:var(--mute);font-size:13px}
.bar{display:flex;gap:8px;margin-top:10px;flex-wrap:wrap}
.bar button,.bar select{padding:8px 12px;border-radius:20px;border:1px solid #8886;background:var(--card);color:var(--ink);font:inherit}
.bar button.on{background:var(--acc);color:#fff;border-color:var(--acc)}
main{padding:12px;display:grid;gap:12px;max-width:900px;margin:auto}
.card{display:flex;gap:12px;background:var(--card);border-radius:14px;overflow:hidden;text-decoration:none;color:inherit;border:1px solid #8883}
.card img{width:110px;height:110px;object-fit:cover;flex:none;background:#8883}
.in{padding:10px 10px 10px 0;min-width:0;flex:1}
.t{font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.p{font-size:18px;font-weight:700}.m{color:var(--mute);font-size:13px}
.score{display:inline-block;background:var(--acc);color:#fff;border-radius:10px;padding:1px 8px;font-size:12px;font-weight:600}
.new{background:#d98a00}.fav{border:0;background:none;font-size:24px;line-height:1;padding:8px 10px;color:var(--mute);cursor:pointer;align-self:flex-start}.fav.on{color:#e0a100}.warn{color:var(--bad);font-size:12px}
.filters{margin-top:8px}.filters summary{cursor:pointer;color:var(--acc);font-weight:600}.filters .bar{display:grid;grid-template-columns:repeat(auto-fit,minmax(135px,1fr))}.filters input,.filters select{width:100%;min-width:0;padding:8px;border:1px solid #8886;border-radius:8px;background:var(--card);color:var(--ink);font:inherit}.filters label{font-size:12px;color:var(--mute)}.unknown{background:#777}.count{margin-top:8px;color:var(--mute);font-size:13px}
</style></head><body>
<header><h1>Radar annonces</h1><a href="preferences.html" style="color:var(--acc)">Paramètres V8.2</a> · <a href="personal.html" style="color:var(--acc)">Mon Radar</a>
<div id="offline" class="sub" hidden>Hors connexion — dernières annonces enregistrées</div><div class="sub">Mis a jour : __UPDATED__ &middot; __COUNT__ annonces</div>
<div class="bar"><button data-f="all" class="on">Tout</button><button data-f="Voiture">Voitures</button>
<button data-f="Moto">Motos</button><button data-f="new">Nouvelles (__NEW_COUNT__)</button><button data-f="fav">&#9733; Favoris</button>
<select id="s"><option value="deal">Meilleures affaires</option><option value="score">Meilleur rapport</option><option value="price">Prix croissant</option>
<option value="km">Km croissant</option><option value="date">Plus recentes</option></select></div>
<details class="filters"><summary>Filtres de recherche</summary><div class="bar">
<label>Marque / modèle<input id="q" type="search" placeholder="Ex. Yamaha, Clio"></label>
<label>Site<select id="source"><option value="">Tous les sites</option></select></label>
<label>Prix maximum (€)<input id="budget" type="number" min="0" placeholder="Sans limite"></label>
<label>Kilométrage maximum<input id="maxkm" type="number" min="0" placeholder="Sans limite"></label>
<label>Année minimum<input id="year" type="number" min="1900" placeholder="Sans limite"></label>
<label>Kilométrage<select id="kmstate"><option value="">Tous</option><option value="known">Connu</option><option value="unknown">Inconnu</option></select></label>
<label>Type d’annonce<select id="flag"><option value="">Toutes</option><option value="pieces">Pour pièces</option><option value="lot">Ventes en lot</option><option value="special">Pièces ou lots</option><option value="clean">Sans avertissement détecté</option><option value="warning">Avec avertissement</option></select></label><button id="reset" type="button">Réinitialiser les filtres</button></div></details><div id="count" class="count" aria-live="polite"></div></header>
<div style="padding:12px"><button id="push-enable">Activer les notifications</button><button id="push-copy" hidden>Copier mon abonnement</button><p id="push-status" role="status"></p><textarea id="push-data" readonly hidden></textarea></div><main id="list"></main>
<script>
const ADS=__DATA__;let f="all",s="deal";
const L=document.getElementById("list");
let FAV=new Set();try{FAV=new Set(JSON.parse(localStorage.getItem("fav")||"[]"))}catch(e){}
function saveFav(){try{localStorage.setItem("fav",JSON.stringify([...FAV]))}catch(e){}}
if("serviceWorker" in navigator){navigator.serviceWorker.register("sw.js").catch(()=>{})}
const el=id=>document.getElementById(id);
function connection(){el("offline").hidden=navigator.onLine;}
window.addEventListener("online",connection);window.addEventListener("offline",connection);connection();
const fields=["q","source","budget","maxkm","year","kmstate","flag"];
const norm=v=>String(v??"").normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase();
const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const safeUrl=v=>{try{const u=new URL(v);return ["http:","https:"].includes(u.protocol)?esc(u.href):""}catch(e){return ""}};
[...new Set(ADS.map(x=>x.source).filter(Boolean))].sort().forEach(v=>el("source").add(new Option(v,v)));
function flagMatch(x){const v=el("flag").value, flags=x.flags||[];return !v||(v==="special"?flags.some(z=>["pieces","lot"].includes(z.id)):v==="clean"?!flags.length:v==="warning"?!!flags.length:flags.some(z=>z.id===v));}
function draw(){let a=ADS.filter(x=>(f=="all"||x.type==f||(f=="new"&&x.is_new)||(f=="fav"&&FAV.has(x.id)))
&&norm(x.title).includes(norm(el("q").value.trim()))
&&(!el("source").value||x.source===el("source").value)
&&(!el("budget").value||x.price<=Number(el("budget").value))
&&(!el("maxkm").value||(x.km!=null&&x.km<=Number(el("maxkm").value)))
&&(!el("year").value||(x.year!=null&&x.year>=Number(el("year").value)))
&&(el("kmstate").value!=="known"||x.km!=null)
&&(el("kmstate").value!=="unknown"||x.km==null)&&flagMatch(x));
el("count").textContent=`${a.length} / ${ADS.length} annonces`;
const k={deal:(x,y)=>(y.deal_score??-1)-(x.deal_score??-1),score:(x,y)=>y.score-x.score,price:(x,y)=>x.price-y.price,km:(x,y)=>(x.km??1e9)-(y.km??1e9),date:(x,y)=>(y.published||"").localeCompare(x.published||"")};
a.sort(k[s]);L.innerHTML=a.map(x=>`<a class="card" href="${safeUrl(x.url)}" target="_blank" rel="noopener">
<img loading="lazy" src="${safeUrl(x.image)}" alt=""><div class="in"><div class="t">${esc(x.title)}</div>
<div class="p">${esc(x.price)} &euro; ${x.km==null?'<span class="score unknown">Non noté</span>':`<span class="deal">${esc(s==="deal"?x.deal_score:x.score)}/100</span>`}${x.is_new?' <span class="score new">nouveau</span>':''}</div>
<div class="m">${x.km!=null?x.km.toLocaleString("fr-FR")+" km":"km ?"} &middot; ${esc(x.year||"?")} &middot; ${esc(x.type)}</div>
<div class="m">${x.cost_per_1000km!=null?esc(x.cost_per_1000km)+" € / 1 000 km restants estimés":"Kilométrage non renseigné"}</div><div class="m">${esc(x.city)} &middot; ${esc(x.source)}</div>${(x.flags||[]).map(z=>`<div class="warn">${esc(z.label)}</div>`).join("")}${x.suspicious?'<div class="warn">Km tres bas : a verifier</div>':''}</div><button class="fav${FAV.has(x.id)?' on':''}" data-id="${esc(x.id)}" aria-label="Favori">${FAV.has(x.id)?'\u2605':'\u2606'}</button></a>`).join("")||"<p>Aucune annonce.</p>";
L.querySelectorAll(".fav").forEach(b=>b.onclick=e=>{e.preventDefault();e.stopPropagation();const i=b.dataset.id;FAV.has(i)?FAV.delete(i):FAV.add(i);saveFav();draw()})}
document.querySelectorAll("[data-f]").forEach(b=>b.onclick=()=>{f=b.dataset.f;document.querySelectorAll("[data-f]").forEach(c=>c.classList.toggle("on",c==b));draw()});
fields.forEach(id=>el(id).addEventListener("input",draw));el("reset").onclick=()=>{fields.forEach(id=>el(id).value="");draw()};
document.getElementById("s").onchange=e=>{s=e.target.value;draw()};draw();

const pushKey="BFkfhmCtqIxOKFjkHAYDEmBPaTPwhuIL9RR7KhbzcrC499PHN6cvHmiIewGstfeSERG72c2RytZ9bcPXW7WjuU8";
const pushStatus=document.getElementById("push-status"), pushData=document.getElementById("push-data"), pushCopy=document.getElementById("push-copy");
document.getElementById("push-enable").onclick=async()=>{try{
 if(!("PushManager" in window)||!("serviceWorker" in navigator)) throw Error("Ouvre le radar depuis son icône sur iPhone (iOS 16.4 ou supérieur).");
 const permission=await Notification.requestPermission(); if(permission!=="granted") throw Error("Autorisation non accordée.");
 const reg=await navigator.serviceWorker.ready;
 const key=Uint8Array.from(atob(pushKey.replace(/-/g,"+").replace(/_/g,"/")+"="),c=>c.charCodeAt(0));
 const sub=await reg.pushManager.getSubscription()||await reg.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:key});
 pushData.value=JSON.stringify(sub.toJSON());pushData.hidden=false;pushCopy.hidden=false;pushStatus.textContent="Abonnement créé. Copie-le dans GitHub Secrets, pas dans le chat.";
 }catch(e){pushStatus.textContent=e.message;}};
pushCopy.onclick=async()=>{try{await navigator.clipboard.writeText(pushData.value);pushStatus.textContent="Abonnement copié.";}catch(e){pushData.select();pushStatus.textContent="Copie manuellement le texte sélectionné.";}};
</script></body></html>"""


def build(ads, path="docs/index.html"):
    now = datetime.now(ZoneInfo("Europe/Paris")).strftime("%d/%m/%Y %H:%M")
    safe = []
    for a in ads:
        b = dict(a)
        b["title"] = b.get("title") or ""
        b["city"] = b.get("city") or ""
        safe.append(b)
    data = json.dumps(safe, ensure_ascii=False).replace("</", "<\\/")
    page = (PAGE.replace("__DATA__", data)
            .replace("__UPDATED__", now).replace("__COUNT__", str(len(ads)))
            .replace("__NEW_COUNT__", str(sum(bool(a.get("is_new")) for a in ads))))
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(page)
