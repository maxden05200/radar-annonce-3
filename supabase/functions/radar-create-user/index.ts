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
 const body=await req.json(); const email=typeof body.email==='string'?body.email.trim().toLowerCase():'';const password=body.password;const tier=body.tier??'free';
 if(email.length>254||!/^\S+@\S+\.\S+$/.test(email)||typeof password!=='string'||password.length<12||password.length>128||!['free','premium'].includes(tier))return reply(400,{error:'Vérifie les champs (mot de passe de 12 caractères minimum).'});
 const {data,error}=await db.auth.admin.createUser({email,password,email_confirm:true,app_metadata:{radar_created:true,radar_initial_tier:tier}});
 if(error||!data.user)return reply(400,{error:'Création refusée : adresse déjà utilisée, limite bêta atteinte ou erreur Auth.'});
 return reply(201,{id:data.user.id});
 }catch{return reply(500,{error:'Erreur serveur. Vérifie la liste des comptes avant de réessayer.'});}
});
