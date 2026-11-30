"use client";

import React, { useEffect, useState } from "react";
import {
  createUserWithEmailAndPassword,
  onAuthStateChanged,
  signInWithEmailAndPassword,
  signOut,
  type User,
} from "firebase/auth";
import { Cpu, Lock, ShieldCheck, Terminal } from "lucide-react";
import { ensureAppCheckInitialized, firebaseAuth, firebaseConfigured } from "@/lib/firebase";
import type { ActorHeaders } from "@/lib/api";
import { OnboardingFlow } from "@/components/OnboardingFlow";
import { ControlCenter } from "@/components/ControlCenter";

export default function HomePage() {
  const [user, setUser] = useState<User | null>(null);
  const [authReady, setAuthReady] = useState(!firebaseConfigured);
  const [demoModeEnabled, setDemoModeEnabled] = useState(false);
  const [activeCompanyId, setActiveCompanyId] = useState<string | null>(null);
  const [role, setRole] = useState<string>("operations_director");

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [authError, setAuthError] = useState<string | null>(null);
  const [authBusy, setAuthBusy] = useState(false);

  useEffect(() => {
    ensureAppCheckInitialized();
    if (!firebaseAuth) return;
    const unsub = onAuthStateChanged(firebaseAuth, (u) => {
      setUser(u);
      setAuthReady(true);
    });
    return unsub;
  }, []);

  const actor: ActorHeaders = {
    uid: user?.uid || (role === "analyst" ? "demo-analyst" : "demo-ops-director"),
    role,
  };

  async function handleSubmitAuth(e: React.FormEvent) {
    e.preventDefault();
    if (!firebaseAuth) {
      setAuthError("Firebase Authentication is not configured in frontend/.env.local.");
      return;
    }
    setAuthBusy(true);
    setAuthError(null);
    try {
      if (authMode === "login") {
        await signInWithEmailAndPassword(firebaseAuth, email, password);
      } else {
        await createUserWithEmailAndPassword(firebaseAuth, email, password);
      }
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setAuthBusy(false);
    }
  }

  if (!authReady) {
    return (
      <div className="min-h-screen flex items-center justify-center text-cyan-300 text-sm">
        Initializing GOSQR AI Security & Firebase Authentication...
      </div>
    );
  }

  // Enterprise Login Gate (no silent bypass in normal flow; explicit Dev/Demo mode toggle only)
  if (!user && !demoModeEnabled) {
    return (
      <div className="min-h-screen flex items-center justify-center p-6">
        <div className="w-full max-w-4xl grid grid-cols-1 lg:grid-cols-5 cmd-panel rounded-2xl overflow-hidden">
          <div className="lg:col-span-2 bg-slate-950/70 p-8 border-b lg:border-b-0 lg:border-r border-cyan-500/20 flex flex-col justify-between">
            <div className="space-y-4">
              <div className="inline-flex items-center gap-2 rounded-full border border-cyan-500/30 bg-cyan-500/10 px-3 py-1 text-[11px] font-semibold tracking-wider text-cyan-300">
                <Cpu className="h-3.5 w-3.5" /> GOSQR AI COMMAND CENTER
              </div>
              <h1 className="text-2xl font-bold text-white leading-tight">
                Enterprise Hybrid Decision Intelligence
              </h1>
              <p className="text-xs text-slate-400 leading-relaxed">
                Unify Finance, Infrastructure, Procurement, AI Research, and Customer Operations
                with Firebase AI Logic hybrid inference, deterministic optimization, and
                human-governed recovery execution.
              </p>
            </div>

            <div className="space-y-2.5 pt-6 text-xs text-slate-300">
              <div className="flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 text-emerald-400 shrink-0" />
                <span>Company-level tenant isolation (`grosqr-ai`)</span>
              </div>
              <div className="flex items-center gap-2">
                <Lock className="h-4 w-4 text-cyan-400 shrink-0" />
                <span>Firebase Auth + App Check protection</span>
              </div>
              <div className="flex items-center gap-2">
                <Terminal className="h-4 w-4 text-indigo-400 shrink-0" />
                <span>On-Device Gemini Nano + Cloud Gemini</span>
              </div>
            </div>
          </div>

          <div className="lg:col-span-3 p-8 flex flex-col justify-center space-y-5">
            <div>
              <h2 className="text-lg font-bold text-white">
                {authMode === "login" ? "Sign In to Enterprise Workspace" : "Create Operator Account"}
              </h2>
              <p className="text-xs text-slate-400 mt-1">
                Authenticate via Firebase Authentication (Email/Password).
              </p>
            </div>

            {authError && (
              <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-300">
                {authError}
              </div>
            )}

            <form onSubmit={handleSubmitAuth} className="space-y-3.5">
              <div>
                <label className="block text-[11px] uppercase tracking-wider text-slate-400 mb-1">
                  Enterprise Email
                </label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="operator@company.com"
                  className="w-full rounded-lg border border-slate-700 bg-slate-950/90 px-3.5 py-2.5 text-sm text-white focus:border-cyan-400 focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-[11px] uppercase tracking-wider text-slate-400 mb-1">
                  Password
                </label>
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full rounded-lg border border-slate-700 bg-slate-950/90 px-3.5 py-2.5 text-sm text-white focus:border-cyan-400 focus:outline-none"
                />
              </div>
              <button
                type="submit"
                disabled={authBusy}
                className="w-full rounded-lg bg-cyan-600 py-2.5 text-sm font-semibold text-white hover:bg-cyan-500 transition disabled:opacity-50"
              >
                {authBusy
                  ? "Authenticating..."
                  : authMode === "login"
                  ? "Sign In with Firebase Auth"
                  : "Register Account"}
              </button>
            </form>

            <div className="flex items-center justify-between text-xs pt-1">
              <button
                type="button"
                onClick={() => setAuthMode(authMode === "login" ? "register" : "login")}
                className="text-cyan-400 hover:underline"
              >
                {authMode === "login" ? "Need an account? Register" : "Already registered? Sign In"}
              </button>
            </div>

            <div className="border-t border-slate-800 pt-4">
              <button
                type="button"
                onClick={() => setDemoModeEnabled(true)}
                className="w-full rounded-lg border border-amber-500/35 bg-amber-500/10 py-2 text-xs font-medium text-amber-200 hover:bg-amber-500/20 transition"
              >
                Enter Explicitly Labelled Development / Demo Mode (Nexus Technologies)
              </button>
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col">
      <div className="bg-slate-950/90 border-b border-cyan-500/20 px-4 py-1.5 text-[11px] flex flex-wrap justify-between items-center text-slate-400">
        <div className="flex items-center gap-2">
          <span
            className={`h-2 w-2 rounded-full ${user ? "bg-emerald-400" : "bg-amber-400"}`}
          />
          <span>
            {user
              ? `Authenticated Operator: ${user.email}`
              : "DEVELOPMENT / DEMO MODE ACTIVE (Unauthenticated local demo session)"}
          </span>
        </div>
        <div className="flex items-center gap-3">
          {user ? (
            <button
              type="button"
              onClick={() => firebaseAuth && signOut(firebaseAuth)}
              className="text-cyan-400 hover:underline"
            >
              Sign Out
            </button>
          ) : (
            <button
              type="button"
              onClick={() => setDemoModeEnabled(false)}
              className="text-cyan-400 hover:underline"
            >
              Return to Firebase Login
            </button>
          )}
        </div>
      </div>

      {!activeCompanyId ? (
        <OnboardingFlow actor={actor} onComplete={(cid) => setActiveCompanyId(cid)} />
      ) : (
        <ControlCenter
          companyId={activeCompanyId}
          actor={actor}
          isAuthenticated={Boolean(user)}
          onActorRoleChange={setRole}
          onSwitchWorkspace={() => setActiveCompanyId(null)}
        />
      )}
    </div>
  );
}
