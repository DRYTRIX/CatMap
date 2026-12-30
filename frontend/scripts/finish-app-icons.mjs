// Runs after capacitor-assets (npm run cap:assets), which rewrites the
// adaptive icon XML and makes a smaller dark-mode splash logo.
// - Puts back the <monochrome> layer (Android 13+ themed icons).
// - Uses the light splash for dark mode too: both are navy, so the logo
//   should be the same size.
import { copyFileSync, existsSync, readFileSync, writeFileSync } from "node:fs";

const RES = new URL("../android/app/src/main/res/", import.meta.url);
const MONO = `    <monochrome>
        <inset android:drawable="@drawable/ic_launcher_monochrome" android:inset="0%" />
    </monochrome>
</adaptive-icon>`;

for (const name of ["ic_launcher.xml", "ic_launcher_round.xml"]) {
  const file = new URL(`mipmap-anydpi-v26/${name}`, RES);
  const xml = readFileSync(file, "utf8");
  if (!xml.includes("<monochrome>")) writeFileSync(file, xml.replace("</adaptive-icon>", MONO));
}

const dirs = ["drawable"];
for (const o of ["port", "land"]) {
  for (const d of ["ldpi", "mdpi", "hdpi", "xhdpi", "xxhdpi", "xxxhdpi"]) dirs.push(`drawable-${o}-${d}`);
}
for (const dir of dirs) {
  const from = new URL(`${dir}/splash.png`, RES);
  const night = dir === "drawable" ? "drawable-night" : dir.replace(/-(port|land)-/, "-$1-night-");
  const to = new URL(`${night}/splash.png`, RES);
  if (existsSync(from) && existsSync(to)) copyFileSync(from, to);
}
console.log("App icons finished: monochrome layer, dark splash.");
