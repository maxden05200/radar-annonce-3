"""Genere docs/index.html (page statique, lisible sur mobile)."""
import html
import json
from datetime import datetime
from zoneinfo import ZoneInfo

PAGE = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Radar annonces</title>
<link rel="manifest" href="manifest.json">
<meta name="theme-color" content="#16352a">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="Radar">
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
</style></head><body>
<header><h1>Radar annonces</h1>
<div class="sub">Mis a jour : __UPDATED__ &middot; __COUNT__ annonces</div>
<div class="bar"><button data-f="all" class="on">Tout</button><button data-f="Voiture">Voitures</button>
<button data-f="Moto">Motos</button><button data-f="new">Nouvelles</button><button data-f="fav">&#9733; Favoris</button>
<select id="s"><option value="score">Meilleur rapport</option><option value="price">Prix croissant</option>
<option value="km">Km croissant</option><option value="date">Plus recentes</option></select></div></header>
<main id="list"></main>
<script>
const ADS=__DATA__;let f="all",s="score";
const L=document.getElementById("list");
let FAV=new Set();try{FAV=new Set(JSON.parse(localStorage.getItem("fav")||"[]"))}catch(e){}
function saveFav(){try{localStorage.setItem("fav",JSON.stringify([...FAV]))}catch(e){}}
if("serviceWorker" in navigator){navigator.serviceWorker.register("sw.js").catch(()=>{})}
function draw(){let a=ADS.filter(x=>f=="all"||x.type==f||(f=="new"&&x.is_new)||(f=="fav"&&FAV.has(x.id)));
const k={score:(x,y)=>y.score-x.score,price:(x,y)=>x.price-y.price,km:(x,y)=>(x.km??1e9)-(y.km??1e9),date:(x,y)=>(y.published||"").localeCompare(x.published||"")};
a.sort(k[s]);L.innerHTML=a.map(x=>`<a class="card" href="${x.url}" target="_blank" rel="noopener">
<img loading="lazy" src="${x.image||""}" alt=""><div class="in"><div class="t">${x.title}</div>
<div class="p">${x.price} &euro; <span class="score">${x.score}/100</span>${x.is_new?' <span class="score new">nouveau</span>':''}</div>
<div class="m">${x.km!=null?x.km.toLocaleString("fr-FR")+" km":"km ?"} &middot; ${x.year||"?"} &middot; ${x.type}</div>
<div class="m">${x.city||""} &middot; ${x.source}</div>${x.suspicious?'<div class="warn">Km tres bas : a verifier</div>':''}</div><button class="fav${FAV.has(x.id)?' on':''}" data-id="${x.id}" aria-label="Favori">${FAV.has(x.id)?'\u2605':'\u2606'}</button></a>`).join("")||"<p>Aucune annonce.</p>";
L.querySelectorAll(".fav").forEach(b=>b.onclick=e=>{e.preventDefault();e.stopPropagation();const i=b.dataset.id;FAV.has(i)?FAV.delete(i):FAV.add(i);saveFav();draw()})}
document.querySelectorAll("[data-f]").forEach(b=>b.onclick=()=>{f=b.dataset.f;document.querySelectorAll("[data-f]").forEach(c=>c.classList.toggle("on",c==b));draw()});
document.getElementById("s").onchange=e=>{s=e.target.value;draw()};draw();
</script></body></html>"""


def build(ads, path="docs/index.html"):
    now = datetime.now(ZoneInfo("Europe/Paris")).strftime("%d/%m/%Y %H:%M")
    safe = []
    for a in ads:
        b = dict(a)
        b["title"] = html.escape(b["title"] or "")
        b["city"] = html.escape(b["city"] or "")
        safe.append(b)
    data = json.dumps(safe, ensure_ascii=False).replace("</", "<\\/")
    page = (PAGE.replace("__DATA__", data)
            .replace("__UPDATED__", now).replace("__COUNT__", str(len(ads))))
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(page)
