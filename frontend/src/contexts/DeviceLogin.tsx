import { useEffect, useState, type ReactNode } from 'react';

type Result = {state?: string; id?: string; code?: string};
export async function device(action: string, body: object = {}, token?: string): Promise<Result> {
  const res = await fetch('/api/v1/devices/' + action, {
    method: 'POST', credentials: 'same-origin', cache: 'no-store',
    headers: { 'Content-Type': 'application/json', 'X-PathForge': '1',
      ...(token ? { Authorization: 'Bearer ' + token } : {}) },
    body: JSON.stringify(body), signal: AbortSignal.timeout(12000),
  });
  if (!res.ok) throw new Error('Device request failed');
  return res.json();
}

function Panel({children}: {children: ReactNode}) {
  return <main className="min-h-dvh grid place-items-center p-5">
    <section className="neu-card w-full max-w-md p-6 sm:p-9 text-center space-y-5">
      <p className="font-semibold text-sm tracking-wide">PathForge</p>{children}
    </section>
  </main>;
}

function Code({value}: {value:string}) {
  return <div className="neu-inset p-4 text-3xl tracking-widest font-semibold tabular-nums">{value.slice(0,3)} {value.slice(3)}</div>;
}

export function Waiting({code, finish}: {code:string;finish:(id?:string)=>void}) {
  const [expired,setExpired]=useState(false);
  const [retry,setRetry]=useState(false);
  useEffect(() => {
    let active=true, busy=false;
    async function poll() {
      if (busy || !active || document.hidden) return;
      busy=true;
      try {
        const r=await device('status');
        if (!active) return;
        setRetry(false);
        if (r.state==='active' && r.id) finish(r.id);
        else if (r.state!=='waiting' || r.code!==code) {active=false;setExpired(true);}
      } catch { if(active) setRetry(true); }
      finally {busy=false;}
    }
    const interval=window.setInterval(poll,3500);
    document.addEventListener('visibilitychange',poll);
    return () => { active=false;clearInterval(interval);document.removeEventListener('visibilitychange',poll); };
  },[code,finish]);
  async function cancel() {
    try {await device('logout');finish();} catch {setRetry(true);}
  }
  return <Panel>
    <h1 className="text-2xl">{expired?'Request ended':'Check your email'}</h1>
    {expired ? <p>This request expired or was declined. Use a new link to try again.</p> : <>
      <p>Open the newest email link. If you use another device, approve the matching code there.</p>
      <Code value={code}/>
      <p role="status" className="text-sm">{retry?'Reconnecting…':'Waiting for approval. This page will sign in automatically.'}</p>
      <p className="text-sm">Expires in 5 minutes. Keep this tab open.</p>
    </>}
    <button className="neu-btn px-5 py-3 rounded-xl" onClick={expired?()=>finish():cancel}>{expired?'Back to login':'Cancel request'}</button>
  </Panel>;
}

export function Approval({code,token,done}: {code:string;token:string;done:()=>void}) {
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState(false);
  async function decide(approve:boolean) {
    setBusy(true);
    try {await device('decide',{code,approve},token);done();}
    catch {setError(true);setBusy(false);}
  }
  return <Panel>
    <h1 className="text-2xl">Sign in on another device?</h1>
    <p>You’re signed in here. Only approve if you started the request and see this exact code on your other screen.</p>
    <Code value={code}/>
    <p className="text-sm">That browser will have access to your PathForge account for 24 hours.</p>
    {error ? <p role="alert">Approval could not be confirmed. Check the other screen or start again.</p> :
      <button disabled={busy} className="neu-btn w-full rounded-xl py-3 font-semibold" onClick={()=>decide(true)}>Codes match — sign in both</button>}
    <button disabled={busy} className="w-full py-3" onClick={()=>error?done():decide(false)}>{error?'Continue here':'Decline and continue here'}</button>
  </Panel>;
}
