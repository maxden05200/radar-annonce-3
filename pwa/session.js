async function radarSession(){
 const storage='radar_session_v853'; let s;try{s=JSON.parse(localStorage.getItem(storage)||'null')}catch(e){return null}if(!s?.access_token)return null;
 if(Number(s.expires_at||0)>Date.now()/1000+90)return s;
 if(!s.refresh_token)return null;
 const r=await fetch('https://wixmftjexaeylwivgoia.supabase.co/auth/v1/token?grant_type=refresh_token',{method:'POST',headers:{apikey:'sb_publishable_lscl30Gxsm0nMuU8X7y1ww_FwvobAHi','Content-Type':'application/json'},body:JSON.stringify({refresh_token:s.refresh_token}),cache:'no-store'});
 if(!r.ok){localStorage.removeItem(storage);sessionStorage.removeItem('radar_personal_token');return null;}s=await r.json();localStorage.setItem(storage,JSON.stringify(s));return s;
}
