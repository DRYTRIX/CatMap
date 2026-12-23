import { isNativePlatform } from "./platform";

let gisPromise = null;

function loadGoogleIdentityServices() {
  if (gisPromise) return gisPromise;
  gisPromise = new Promise((resolve, reject) => {
    if (window.google?.accounts?.id) {
      resolve(window.google.accounts.id);
      return;
    }
    const existing = document.querySelector("script[data-gis]");
    if (existing) {
      existing.addEventListener("load", () => resolve(window.google.accounts.id));
      existing.addEventListener("error", reject);
      return;
    }
    const script = document.createElement("script");
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.defer = true;
    script.dataset.gis = "1";
    script.onload = () => resolve(window.google.accounts.id);
    script.onerror = () => reject(new Error("Failed to load Google Identity Services"));
    document.head.appendChild(script);
  });
  return gisPromise;
}

/**
 * Render a Google Sign-In button into `container` and call onCredential with
 * the ID token. `locale` keeps the button in the app's language; without it
 * Google guesses from the browser or location.
 */
export async function signInWithGoogleWeb(container, clientId, onCredential, locale) {
  if (!clientId || !container) return;
  const accounts = await loadGoogleIdentityServices();
  accounts.initialize({
    client_id: clientId,
    callback: (response) => {
      if (response?.credential) onCredential(response.credential);
    },
  });
  container.innerHTML = "";
  accounts.renderButton(container, {
    theme: "outline",
    size: "large",
    width: Math.min(320, container.clientWidth || 280),
    text: "continue_with",
    ...(locale ? { locale } : {}),
  });
}

/** Thrown when the user dismisses the native Google account picker. */
export class GoogleSignInCancelled extends Error {
  constructor() {
    super("Google sign-in was cancelled.");
    this.name = "GoogleSignInCancelled";
  }
}

// Android (Credential Manager: "activity is cancelled by the user") and iOS
// (GoogleSignIn: "The user canceled the sign-in flow") share no error code.
const CANCEL_PATTERN = /cancel/i;

/**
 * Native Google sign-in via Capacitor Firebase Authentication.
 * Returns the Google ID token for POST /api/auth/google. The plugin runs with
 * `skipNativeAuth`, so no Firebase session is created; the backend verifies the
 * Google token itself.
 */
export async function signInWithGoogleNative() {
  if (!isNativePlatform()) {
    throw new Error("Native Google sign-in is only available in the app.");
  }
  const { FirebaseAuthentication } = await import("@capacitor-firebase/authentication");
  let result;
  try {
    result = await FirebaseAuthentication.signInWithGoogle();
  } catch (err) {
    if (CANCEL_PATTERN.test(`${err?.code ?? ""} ${err?.message ?? ""}`)) {
      throw new GoogleSignInCancelled();
    }
    throw err;
  }
  const token = result?.credential?.idToken;
  if (!token) throw new Error("No ID token from Google sign-in.");
  return token;
}
