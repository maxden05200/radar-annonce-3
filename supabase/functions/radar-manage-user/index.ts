import { createClient } from 'npm:@supabase/supabase-js@2';
const ADMIN='898be2b3-aa1b-4256-a30a-a47ea4927c75';
const cors={'Access-Control-Allow-Origin':'https://maxden05200.github.io','Access-Control-Allow-Headers':'authorization, apikey, content-type, x-client-info','Access-Control-Allow-Methods':'POST, OPTIONS','Cache-Control':'no-store'};
const reply=(status:number,data:object)=>new Response(JSON.stringify(data),{status,headers:{...cors,'Content-Type':'application/json'}});
Deno.serve(async req=>{
 if(req.method==='OPTIONS')return new Response(null,{status:204,headers:cors});
 if(req.method!=='POST')return reply(405,{error:'Méthode interdite'});
 try {
 const token=req.headers.get('Authorization')?.match(/^Bearer (.+)$/i)?.[1];
 if(!token)return reply(401,{error:'Connexion requise'});
 const db=createClient(Deno.env.get('SUPABASE_URL')!,Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!,{auth:{persistSession:false,autoRefreshToken:false}});
 const {data:{user},error:authError}=await db.auth.getUser(token);
 if(authError||!user||user.id!==ADMIN)return reply(403,{error:'Accès interdit'});
 const {data:access,error:ae}=await db.from('radar_access').select('active').eq('user_id',ADMIN).single();
 if(ae||!access?.active)return reply(403,{error:'Accès interdit'});
 const body=await req.json(); const target=body.target; const action=body.action;
 if(typeof target!=='string'||! /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(target)||target.toLowerCase()===ADMIN)return reply(400,{error:'Compte invalide ou protégé'});
 const {data:found,error:fe}=await db.auth.admin.getUserById(target);
 if(fe||!found.user)return reply(404,{error:'Compte introuvable'});
 let result; let label;
 if(action==='email'){
 const email=typeof body.email==='string'?body.email.trim().toLowerCase():'';
 if(email.length>254||!/^\S+@\S+\.\S+$/.test(email))return reply(400,{error:'Adresse invalide'});
 result=await db.auth.admin.updateUserById(target,{email,email_confirm:true});label='Modification email';
 }else if(action==='password'){
 if(typeof body.password!=='string'||body.password.length<12||body.password.length>128)return reply(400,{error:'Mot de passe : 12 à 128 caractères'});
 result=await db.auth.admin.updateUserById(target,{password:body.password});label='Réinitialisation mot de passe';
 }else if(action==='delete'){
 if(body.confirmation!==found.user.email||body.confirmation===undefined)return reply(400,{error:'Confirmation incorrecte'});
 result=await db.auth.admin.deleteUser(target,false);label='Suppression définitive';
 }else return reply(400,{error:'Action inconnue'});
 if(result.error)return reply(400,{error:'Opération refusée par Supabase Auth'});
 const {error:logError}=await db.from('radar_admin_log').insert({target,action:label});
 return reply(200,{ok:true,warning:logError?'Opération effectuée, journal non enregistré.':null});
 }catch{return reply(500,{error:'Erreur serveur. Vérifie le compte avant de réessayer.'});}
});
