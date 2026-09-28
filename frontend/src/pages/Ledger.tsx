import {useQuery} from '@tanstack/react-query';
import {api} from '../api/client';

export default function Ledger(){
  const verify=useQuery<any>({queryKey:['ledger-verify'],queryFn:()=>api('/ledger/verify'),refetchInterval:15000});
  const blocks=useQuery<any[]>({queryKey:['ledger-blocks'],queryFn:()=>api('/ledger/blocks?limit=200'),refetchInterval:15000});
  const key=useQuery<any>({queryKey:['ledger-key'],queryFn:()=>api('/ledger/public-key')});
  const v=verify.data;
  return <>
    <div className="topbar"><div><h1>Identity Ledger</h1><div className="muted">Hash-linked, Ed25519-signed blocks: identity hashes, emergencies, responder verification, access grants and revocations.</div></div></div>
    <div className="grid grid-2" style={{marginBottom:16}}>
      <div className="card"><div className="muted">Chain integrity</div><div className="metric">{v?(v.valid?'Valid':'BROKEN'):'…'}</div>{v&&<div className="muted">{v.blocks} blocks{v.valid?` · head ${String(v.head_hash).slice(0,16)}…`:` · ${v.error} at block ${v.at_index}`}</div>}</div>
      <div className="card"><div className="muted">Node public key ({key.data?.algorithm})</div><div style={{wordBreak:'break-all',marginTop:8,fontFamily:'monospace',fontSize:13}}>{key.data?.public_key}</div></div>
    </div>
    <div className="card" style={{overflowX:'auto'}}><table className="table"><thead><tr><th>#</th><th>Type</th><th>Data</th><th>Hash</th><th>Time</th></tr></thead><tbody>
      {blocks.isLoading?<tr><td colSpan={5}>Loading...</td></tr>:blocks.data?.map((b:any)=><tr key={b.index}><td>{b.index}</td><td><span className="badge">{b.tx.type}</span></td><td style={{fontSize:12,fontFamily:'monospace'}}>{Object.entries(b.tx.data).map(([k,val])=><div key={k}>{k}: {String(val).length>40?String(val).slice(0,40)+'…':String(val)}</div>)}</td><td style={{fontFamily:'monospace',fontSize:12}}>{String(b.hash).slice(0,16)}…</td><td>{new Date(b.timestamp).toLocaleString()}</td></tr>)}
    </tbody></table></div>
  </>;
}
