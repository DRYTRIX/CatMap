#!/usr/bin/env node
/**
 * Generate the app icons from public/favicon.svg (the brand mark):
 * - resources/icon.png + splash.png for @capacitor/assets (Android/iOS),
 * - public/icon-192.png + icon-512.png for the PWA manifest and link previews.
 * PNG icons are full-bleed squares: the OS rounds or masks them itself.
 * Requires: npm i -D sharp (devDependency).
 */
import { readFileSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import sharp from "sharp";

const __dirname = dirname(fileURLToPath(import.meta.url));
const root = join(__dirname, "..");
// Square corners for the PNGs (the favicon keeps its rounded tile).
const svg = Buffer.from(
  readFileSync(join(root, "public/favicon.svg"), "utf8").replace(/ rx="\d+"/, ""),
);

const resources = join(root, "resources");
mkdirSync(resources, { recursive: true });

const icon = await sharp(svg).resize(1024, 1024).png().toBuffer();
await sharp(icon).toFile(join(resources, "icon.png"));

// Splash: dark background with centered icon
const splashBg = await sharp({
  create: {
    width: 2732,
    height: 2732,
    channels: 4,
    background: { r: 27, g: 36, b: 64, alpha: 1 },
  },
})
  .png()
  .toBuffer();

const iconSmall = await sharp(icon).resize(512, 512).png().toBuffer();
await sharp(splashBg)
  .composite([{ input: iconSmall, gravity: "center" }])
  .png()
  .toFile(join(resources, "splash.png"));

for (const size of [192, 512]) {
  await sharp(icon).resize(size, size).png().toFile(join(root, `public/icon-${size}.png`));
}

console.log("Wrote resources/icon.png, resources/splash.png and public/icon-{192,512}.png");
