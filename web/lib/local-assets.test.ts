import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import test from "node:test";

test("la web no importa assets raster ni carga scripts o fuentes externas", () => {
  for (const directory of ["app", "components", "lib"]) {
    const root = new URL(`../${directory}/`, import.meta.url);
    for (const file of readdirSync(root, { recursive: true, encoding: "utf8" }).filter((name) =>
      /\.(ts|tsx|css|svg)$/.test(name) && !name.endsWith(".test.ts"))) {
      const body = readFileSync(new URL(file.replaceAll("\\", "/"), root), "utf8");
      assert.doesNotMatch(body, /(?:^|['"(])[^'"\n]*(?:\bassets\/|\.(?:png|jpe?g)(?=['")]))/im, file);
      assert.doesNotMatch(body, /(?:next\/font\/google|@font-face|<script|(?:src|url)\s*[=(]\s*["']?https?:)/i, file);
    }
  }
});
