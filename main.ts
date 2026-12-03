// Entry point: draw the 3 December 2026 world-news image with the
// Python program shipped beside this file, and write it to
// $MAKEFUN_OUTPUT_DIR/entry.png (or /output/entry.png).
// Standard library only, no network, deterministic output.
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const outDir = process.env.MAKEFUN_OUTPUT_DIR || "/output";
mkdirSync(outDir, { recursive: true });

const run = spawnSync("python3", [join(here, "make_image.py")], {
  cwd: here,
  env: { ...process.env, MAKEFUN_OUTPUT_DIR: outDir },
  encoding: "utf8",
});
if (run.stdout) process.stdout.write(run.stdout);
if (run.stderr) process.stderr.write(run.stderr);
if (run.status !== 0) {
  throw new Error(`make_image.py failed with exit code ${run.status}`);
}
const target = join(outDir, "entry.png");
if (!existsSync(target)) {
  throw new Error(`entry.png was not written to ${target}`);
}
console.log(`entry ready: ${target}`);
