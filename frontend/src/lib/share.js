import { Share } from "@capacitor/share";
import { isNativePlatform } from "./platform";

/**
 * Share a sighting link (and optional photo file) via native share sheet or Web Share API.
 * Returns the method used: "native_with_photo" | "native" | "clipboard" | "manual".
 */
export async function shareSighting({ title, url, file }) {
  if (isNativePlatform()) {
    await Share.share({
      title,
      text: title,
      url,
      dialogTitle: title,
    });
    return file ? "native_with_photo" : "native";
  }

  const shareData = { title, url };
  if (file && navigator.canShare?.({ files: [file] })) {
    shareData.files = [file];
  }

  if (navigator.share) {
    await navigator.share(shareData);
    return shareData.files ? "native_with_photo" : "native";
  }

  throw new Error("share_unavailable");
}

/**
 * Share a link, attaching a photo when the platform allows it, and fall back
 * to copying the link. Returns the method used, "copied", "manual" (the caller
 * should show the URL), or null when the user cancelled the share sheet.
 */
export async function shareLink({ title, url, photoUrl, fileName = "cat.jpg" }) {
  let file;
  if (photoUrl) {
    try {
      const blob = await (await fetch(photoUrl)).blob();
      file = new File([blob], fileName, { type: blob.type || "image/jpeg" });
    } catch {
      /* share link/title only */
    }
  }
  try {
    return await shareSighting({ title, url, file });
  } catch (e) {
    if (e?.name === "AbortError") return null;
    try {
      await navigator.clipboard.writeText(url);
      return "copied";
    } catch {
      return "manual";
    }
  }
}
