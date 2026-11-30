import { getApp, getApps, initializeApp, type FirebaseOptions } from "firebase/app";
import {
  CustomProvider,
  initializeAppCheck,
  ReCaptchaEnterpriseProvider,
  type AppCheck,
} from "firebase/app-check";
import { getAuth } from "firebase/auth";
import { getFirestore } from "firebase/firestore";

function readFirebaseConfig(): FirebaseOptions | null {
  const apiKey = process.env.NEXT_PUBLIC_FIREBASE_API_KEY;
  const authDomain = process.env.NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN;
  const projectId = process.env.NEXT_PUBLIC_FIREBASE_PROJECT_ID;
  const storageBucket = process.env.NEXT_PUBLIC_FIREBASE_STORAGE_BUCKET;
  const messagingSenderId = process.env.NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID;
  const appId = process.env.NEXT_PUBLIC_FIREBASE_APP_ID;

  if (!apiKey || !authDomain || !projectId || !appId) {
    return null;
  }

  return {
    apiKey,
    authDomain,
    projectId,
    storageBucket,
    messagingSenderId,
    appId,
    measurementId: process.env.NEXT_PUBLIC_FIREBASE_MEASUREMENT_ID,
  };
}

const config = readFirebaseConfig();

export const firebaseConfigured = Boolean(config);
export const firebaseApp = config
  ? getApps().length > 0
    ? getApp()
    : initializeApp(config)
  : null;

export const firebaseAuth = firebaseApp ? getAuth(firebaseApp) : null;
export const firestoreDb = firebaseApp ? getFirestore(firebaseApp) : null;

export interface AppCheckStatus {
  initialized: boolean;
  mode: "debug_provider" | "recaptcha_enterprise" | "not_configured";
  detail: string;
}

let appCheckInstance: AppCheck | null = null;
let appCheckStatus: AppCheckStatus = {
  initialized: false,
  mode: "not_configured",
  detail: "App Check not initialized yet.",
};

/**
 * Initialize Firebase App Check:
 * - On localhost / 127.0.0.1: enables the official App Check Debug Provider
 *   using NEXT_PUBLIC_APP_CHECK_DEBUG_TOKEN (or auto-generated browser debug token
 *   logged to DevTools console when set to `true` via debug mode).
 * - On non-local hosts: requires NEXT_PUBLIC_RECAPTCHA_SITE_KEY with ReCaptchaEnterpriseProvider
 *   and never enables debug mode.
 */
export function ensureAppCheckInitialized(): AppCheckStatus {
  if (typeof window === "undefined" || !firebaseApp) {
    return appCheckStatus;
  }
  if (appCheckInstance) {
    return appCheckStatus;
  }

  const hostname = window.location.hostname;
  const isLocalhost = hostname === "localhost" || hostname === "127.0.0.1";
  const siteKey = process.env.NEXT_PUBLIC_RECAPTCHA_SITE_KEY;
  const envDebugToken = process.env.NEXT_PUBLIC_APP_CHECK_DEBUG_TOKEN;

  if (isLocalhost) {
    (
      window as unknown as { FIREBASE_APPCHECK_DEBUG_TOKEN?: string | boolean }
    ).FIREBASE_APPCHECK_DEBUG_TOKEN =
      envDebugToken && envDebugToken !== "true" ? envDebugToken : true;
  } else if (!siteKey) {
    appCheckStatus = {
      initialized: false,
      mode: "not_configured",
      detail: "Set NEXT_PUBLIC_RECAPTCHA_SITE_KEY for hosted environments.",
    };
    return appCheckStatus;
  }

  try {
    const provider =
      siteKey && !isLocalhost
        ? new ReCaptchaEnterpriseProvider(siteKey)
        : siteKey && isLocalhost
        ? new ReCaptchaEnterpriseProvider(siteKey)
        : new CustomProvider({
            getToken: async () => {
              throw new Error(
                "App Check Debug Provider is active on localhost; register the console debug token in Firebase Console."
              );
            },
          });

    appCheckInstance = initializeAppCheck(firebaseApp, {
      provider,
      isTokenAutoRefreshEnabled: true,
    });

    appCheckStatus = isLocalhost
      ? {
          initialized: true,
          mode: "debug_provider",
          detail: envDebugToken
            ? "App Check Debug Provider active using env token (localhost only)."
            : "App Check Debug Provider active (check browser console for debug token to register in Firebase Console).",
        }
      : {
          initialized: true,
          mode: "recaptcha_enterprise",
          detail: "App Check active with ReCaptchaEnterpriseProvider.",
        };
  } catch (err) {
    appCheckStatus = {
      initialized: false,
      mode: "not_configured",
      detail: err instanceof Error ? err.message : "Failed to initialize App Check.",
    };
  }

  return appCheckStatus;
}

export function getAppCheckStatus(): AppCheckStatus {
  return appCheckStatus;
}
