import { spawn } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = dirname(fileURLToPath(import.meta.url));
const projectRoot = dirname(root);
const runtimeRoot = join(projectRoot, "runtime");
const npm = process.platform === "win32" ? "npm.cmd" : "npm";

const children = [
  spawn(npm, ["run", "dev:vite"], { cwd: projectRoot, stdio: "inherit" }),
  spawn(npm, ["run", "dev"], { cwd: runtimeRoot, stdio: "inherit" }),
];

let shuttingDown = false;

const stopAll = (signal = "SIGTERM") => {
  if (shuttingDown) return;
  shuttingDown = true;
  for (const child of children) {
    if (!child.killed) child.kill(signal);
  }
};

for (const signal of ["SIGINT", "SIGTERM"]) {
  process.on(signal, () => {
    stopAll(signal);
    process.exit(0);
  });
}

for (const child of children) {
  child.on("exit", (code, signal) => {
    if (shuttingDown) return;
    stopAll();
    process.exit(code ?? (signal ? 1 : 0));
  });
}
