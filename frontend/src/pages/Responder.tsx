import {useState} from 'react';
import {useQuery} from '@tanstack/react-query';
import {api} from '../api/client';

type Grant={grant_id:string;event_id:string;expires_at:string;identity_hash:string};
type Released={grant_id:string;event_id:string;expires_at:string;identity_hash:string;integrity_verified:boolean;decryption_key:string;nonce:string;ciphertext:string;associated_data:string};

const b64=(s:string)=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));

// The smart contract releases the tourist's data key; decryption happens here in the browser.
async function decrypt(r:Released){
  const key=await crypto.subtle.importKey('raw',b64(r.decryption_key),'AES-GCM',false,['decrypt']);
  const plain=await crypto.subtle.decrypt({name:'AES-GCM',iv:b64(r.nonce),additionalData:new TextEncoder().encode(r.associated_data)},key,b64(r.ciphertext));
  return JSON.parse(new TextDecoder().decode(plain)) as Record<string,string>;
}

const LABELS:Record<string,string>={full_name:'Name',date_of_birth:'Date of birth',nationality:'Nationality',passport_or_id_number:'Passport / ID',blood_group:'Blood group',allergies:'Allergies',medical_conditions:'Medical conditions',medications:'Medications',emergency_notes:'Notes'};

export default function Responder(){
  const {data,isLoading,error}=useQuery<any[]>({queryKey:['active-emergencies'],queryFn:()=>api('/identity/emergencies/active'),refetchInterval:10000});
  const [grants,setGrants]=useState<Record<string,Grant>>({});
  const [records,setRecords]=useState<Record<string,{record:Record<string,string>;released:Released}>>({});
  const [msg,setMsg]=useState<Record<string,string>>({});
  const note=(e:string,m:string)=>setMsg(x=>({...x,[e]:m}));

  const request=async(eventId:string)=>{try{const g=await api(`/identity/emergencies/${eventId}/access`,{method:'POST'});setGrants(x=>({...x,[eventId]:g}));note(eventId,'Access granted by smart contract');}catch(e){note(eventId,`Denied: ${e instanceof Error?e.message:e}`);}};
  const release=async(eventId:string)=>{const g=grants[eventId];if(!g)return;try{const r:Released=await api(`/identity/grants/${g.grant_id}/release`);const record=await decrypt(r);setRecords(x=>({...x,[eventId]:{record,released:r}}));note(eventId,'Decrypted locally with released key');}catch(e){note(eventId,`Release refused: ${e instanceof Error?e.message:e}`);}};
  const revoke=async(eventId:string)=>{const g=grants[eventId];if(!g)return;await api(`/identity/grants/${g.grant_id}/revoke`,{method:'POST'});setRecords(x=>{const y={...x};delete y[eventId];return y;});setGrants(x=>{const y={...x};delete y[eventId];return y;});note(eventId,'Access revoked');};

  return <>
    <div className="topbar"><div><h1>Emergency Access</h1><div className="muted">Identity records open only for active emergencies. Every grant, release and revocation is written to the ledger.</div></div></div>
    {error&&<div className="error">{String(error)}</div>}
    <div className="grid">
      {isLoading?<div className="card">Loading...</div>:data?.length===0?<div className="card muted">No active emergencies.</div>:data?.map((e:any)=>{const rec=records[e.event_id_public];return <div className="card" key={e.event_id_public}>
        <div className="topbar" style={{marginBottom:10}}>
          <div><b>{e.event_id_public}</b> <span className="badge">{e.trigger_source}</span> <span className="badge">{e.status}</span>
            <div className="muted">{new Date(e.created_at).toLocaleString()} · <a style={{color:'#67e8f9'}} href={`https://maps.google.com/?q=${e.lat},${e.lon}`} target="_blank" rel="noreferrer">{Number(e.lat).toFixed(5)}, {Number(e.lon).toFixed(5)}</a> · risk {Number(e.risk_score??0).toFixed(0)}</div></div>
          <div style={{display:'flex',gap:8}}>
            {!grants[e.event_id_public]&&<button className="btn" onClick={()=>request(e.event_id_public)}>Request identity access</button>}
            {grants[e.event_id_public]&&!rec&&<button className="btn" onClick={()=>release(e.event_id_public)}>Release & decrypt</button>}
            {grants[e.event_id_public]&&<button className="btn secondary" onClick={()=>revoke(e.event_id_public)}>Revoke</button>}
          </div>
        </div>
        {msg[e.event_id_public]&&<div className={msg[e.event_id_public].startsWith('Denied')||msg[e.event_id_public].startsWith('Release refused')?'error':'success'}>{msg[e.event_id_public]}</div>}
        {rec&&<div style={{marginTop:12}}>
          <table className="table"><tbody>{Object.entries(LABELS).filter(([k])=>rec.record[k]).map(([k,l])=><tr key={k}><th style={{width:200}}>{l}</th><td>{rec.record[k]}</td></tr>)}</tbody></table>
          <div className="muted" style={{marginTop:8,fontSize:12}}>Ledger hash {rec.released.identity_hash.slice(0,24)}… {rec.released.integrity_verified?'✔ integrity verified':'✖ integrity failed'} · grant expires {new Date(rec.released.expires_at).toLocaleTimeString()}</div>
        </div>}
      </div>})}
    </div>
  </>;
}
