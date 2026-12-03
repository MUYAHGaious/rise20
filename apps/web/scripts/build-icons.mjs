/**
 * One-time favicon build: renders src/app/icon.svg with Playwright's Chromium
 * into icon.png (512), apple-icon.png (180) and a multi-size favicon.ico
 * (16/32/48, PNG-compressed entries). Run: node scripts/build-icons.mjs
 */
import { readFileSync, writeFileSync } from "node:fs";
import { chromium } from "@playwright/test";

const svg = readFileSync(new URL("../src/app/icon.svg", import.meta.url), "utf8");

async function renderPng(size) {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: size, height: size } });
  await page.setContent(
    `<body style="margin:0"><img src="data:image/svg+xml;base64,${Buffer.from(svg).toString("base64")}" width="${size}" height="${size}"></body>`,
  );
  const data = await page.evaluate(
    (s) => {
      const img = document.querySelector("img");
      const c = document.createElement("canvas");
      c.width = s;
      c.height = s;
      c.getContext("2d").drawImage(img, 0, 0, s, s);
      return c.toDataURL("image/png");
    },
    size,
  );
  await browser.close();
  return Buffer.from(data.split(",")[1], "base64");
}

function ico(entries) {
  // ICO header + directory; each entry is a PNG (supported since IE11/2013).
  const header = Buffer.alloc(6);
  header.writeUInt16LE(0, 0);
  header.writeUInt16LE(1, 2);
  header.writeUInt16LE(entries.length, 4);
  const dir = Buffer.alloc(16 * entries.length);
  let offset = 6 + 16 * entries.length;
  entries.forEach(([size, png], i) => {
    const p = i * 16;
    dir.writeUInt8(size === 256 ? 0 : size, p);
    dir.writeUInt8(size === 256 ? 0 : size, p + 1);
    dir.writeUInt16LE(1, p + 4); // planes
    dir.writeUInt16LE(32, p + 6); // bpp
    dir.writeUInt32LE(png.length, p + 8);
    dir.writeUInt32LE(offset, p + 12);
    offset += png.length;
  });
  return Buffer.concat([header, dir, ...entries.map((e) => e[1])]);
}

const [p16, p32, p48, p180, p512] = await Promise.all([
  renderPng(16),
  renderPng(32),
  renderPng(48),
  renderPng(180),
  renderPng(512),
]);
const here = new URL("../src/app/", import.meta.url);
writeFileSync(new URL("icon.png", here), p512);
writeFileSync(new URL("apple-icon.png", here), p180);
writeFileSync(new URL("favicon.ico", here), ico([[16, p16], [32, p32], [48, p48]]));
console.log("wrote icon.png, apple-icon.png, favicon.ico");
