import { createContext, useContext, useEffect, useState, useCallback, type ReactNode } from 'react';
import { Approval, Waiting, device } from './DeviceLogin';
import { createClient } from '@supabase/supabase-js';
import type { User, Session } from '@supabase/supabase-js';

const supabaseUrl = import.meta.env.VITE_SUPABASE_URL;
const supabaseAnonKey = import.meta.env.VITE_SUPABASE_ANON_KEY;

// Capture callback intent before Supabase consumes the fragment.
const callback = [new URLSearchParams(location.search), new URLSearchParams(location.hash.slice(1))];
const fromEmail = callback.some(params =>
  ['access_token', 'refresh_token', 'error', 'error_code', 'code'].some(key => params.has(key))
);
export const supabase = createClient(supabaseUrl, supabaseAnonKey, {
  auth: { detectSessionInUrl: true, persistSession: true, flowType: 'implicit' }
});

interface AuthContextType {
  user: Pick<User,'id'|'email'> | null;
  waitForDevice: (code:string) => void;
  session: Session | null;
  loading: boolean;
  signOut: () => Promise<void>;
  supabase: typeof supabase;
}

const AuthContext = createContext<AuthContextType>({
  user: null,
  waitForDevice: () => {},
  session: null,
  loading: true,
  signOut: async () => {},
  supabase,
});

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [session, setSession] = useState<Session | null>(null);
  const [loading, setLoading] = useState(true);

  const [linked,setLinked] = useState<string>();
  const [waiting,setWaiting] = useState<string>();
  const [approval,setApproval] = useState<string>();
  const finish = useCallback((id?:string) => {
    setWaiting(undefined);
    setLinked(id);
  }, []);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let active = true;
    const timer = window.setTimeout(() => {
      if (active) { setFailed(true); setLoading(false); }
    }, 20000);
    let revision = 0;
    let initialized = false;
    async function restore(next: Session | null, n: number) {
      try {
        if (import.meta.env.PROD && next && fromEmail) {
          const pending = await device('pending',{},next.access_token);
          if (active && n === revision) setApproval(pending.code || undefined);
          await device('logout');
        } else if (import.meta.env.PROD && !next && !fromEmail) {
          const result = await device('status');
          if (active && n === revision) {
            if (result.state === 'active') setLinked(result.id);
            if (result.state === 'waiting') setWaiting(result.code);
          }
        }
      } catch {
        // Device pairing is optional. Preserve ordinary Supabase sign-in.
      } finally {
        if (active && n === revision) {
          window.clearTimeout(timer);
          setLoading(false);
        }
      }
    }
    const { data: { subscription } } = supabase.auth.onAuthStateChange((event, next) => {
      if (!active) return;
      setSession(next);
      setUser(next?.user ?? null);
      if (next) {
        setLinked(undefined);
        setWaiting(undefined);
        setFailed(false);
      }
      if (event === 'SIGNED_OUT') {
        revision++;
        window.clearTimeout(timer);
        setApproval(undefined);
        setLinked(undefined);
        setWaiting(undefined);
        setLoading(false);
      } else if (!initialized && (event === 'INITIAL_SESSION' || next)) {
        initialized = true;
        if (fromEmail) window.history.replaceState(null, '', location.pathname);
        setFailed(fromEmail && !next);
        void restore(next, ++revision);
      } else if (next && !fromEmail && event === 'SIGNED_IN') {
        revision++;
        window.clearTimeout(timer);
        setLoading(false);

      }
    });
    return () => {
      active = false;
      window.clearTimeout(timer);
      subscription.unsubscribe();
    };
  }, []);

  if (loading) return <p className="p-8 text-center" role="status">Checking your session…</p>;
  if (failed) return (
    <main className="max-w-md mx-auto p-8 text-center">
      <h1 className="text-2xl mb-4">Sign-in couldn’t finish</h1>
      <p role="alert">The link may have expired or already been used. Request a new link and open it in the browser where you want to stay signed in.</p>
      <a className="neu-btn inline-block mt-6 px-6 py-3 rounded-full" href="/onboarding?login=1">Return to login</a>
    </main>
  );

  if (session && approval) return <Approval code={approval} token={session.access_token} done={()=>setApproval(undefined)} />;
  if (!session && waiting) return <Waiting code={waiting} finish={finish}/>;
  const signOut = async () => {
    if (import.meta.env.PROD) await device('logout');
    setLinked(undefined);
    const { error } = await supabase.auth.signOut({ scope: 'local' });
    if (error) throw error;
  };

  return (
    <AuthContext.Provider value={{ user: user ?? (linked ? {id:linked} : null), session, loading, signOut, supabase, waitForDevice:setWaiting }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);

