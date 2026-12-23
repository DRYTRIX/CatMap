import { beforeEach, describe, expect, it, vi } from "vitest";

const signInWithGoogle = vi.fn();
let native = true;

vi.mock("./platform", () => ({ isNativePlatform: () => native }));
vi.mock("@capacitor-firebase/authentication", () => ({
  FirebaseAuthentication: { signInWithGoogle: (...a) => signInWithGoogle(...a) },
}));

const { signInWithGoogleNative, GoogleSignInCancelled } = await import("./googleSignIn");

describe("signInWithGoogleNative", () => {
  beforeEach(() => {
    native = true;
    signInWithGoogle.mockReset();
  });

  it("returns the Google ID token from the plugin credential", async () => {
    signInWithGoogle.mockResolvedValue({ credential: { idToken: "google-id-token" } });
    await expect(signInWithGoogleNative()).resolves.toBe("google-id-token");
  });

  it("rejects when the plugin returns no Google ID token", async () => {
    signInWithGoogle.mockResolvedValue({ user: { uid: "x" }, credential: null });
    await expect(signInWithGoogleNative()).rejects.toThrow("No ID token");
  });

  it.each(["activity is cancelled by the user.", "The user canceled the sign-in flow."])(
    "maps a dismissed picker (%s) to GoogleSignInCancelled",
    async (message) => {
      signInWithGoogle.mockRejectedValue(new Error(message));
      await expect(signInWithGoogleNative()).rejects.toBeInstanceOf(GoogleSignInCancelled);
    }
  );

  it("passes other plugin errors through", async () => {
    signInWithGoogle.mockRejectedValue(new Error("Developer console is not set up correctly."));
    await expect(signInWithGoogleNative()).rejects.toThrow("Developer console");
  });

  it("refuses to run outside the native app", async () => {
    native = false;
    await expect(signInWithGoogleNative()).rejects.toThrow("only available in the app");
    expect(signInWithGoogle).not.toHaveBeenCalled();
  });
});

describe("signInWithGoogleWeb", () => {
  it("renders the button in the app's language, not Google's guess", async () => {
    const renderButton = vi.fn();
    window.google = { accounts: { id: { initialize: vi.fn(), renderButton } } };
    const { signInWithGoogleWeb } = await import("./googleSignIn");
    const container = document.createElement("div");

    await signInWithGoogleWeb(container, "client-id", () => {}, "fr");
    expect(renderButton).toHaveBeenCalledWith(container, expect.objectContaining({ locale: "fr" }));
    delete window.google;
  });
});
