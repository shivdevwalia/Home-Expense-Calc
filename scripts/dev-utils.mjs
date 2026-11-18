import { access } from "node:fs/promises";
import { constants } from "node:fs";
import { createServer } from "node:net";
import { join } from "node:path";
import { spawn } from "node:child_process";

export function pythonPath(root, platform = process.platform) {
  return join(
    root,
    "backend",
    ".venv",
    platform === "win32" ? "Scripts" : "bin",
    platform === "win32" ? "python.exe" : "python",
  );
}

export async function requireFile(path, message) {
  try {
    await access(path, constants.R_OK);
  } catch {
    throw new Error(message);
  }
}

export function shellQuote(value, platform = process.platform) {
  // concurrently runs commands through the platform shell. Quote executable paths, never env values.
  if (platform === "win32") {
    if (/["%\r\n]/.test(value))
      throw new Error(
        "The project/runtime path contains unsupported shell characters. Move it to a path without quotes or percent signs.",
      );
    return `"${value}"`;
  }
  return `'${value.replaceAll("'", "'\\''")}'`;
}

export function ensurePortAvailable(port) {
  return new Promise((resolve, reject) => {
    const server = createServer();
    server.once("error", () =>
      reject(
        new Error(
          `Port ${port} is already in use. Stop the existing V3 process or other listener, then retry. No process was killed.`,
        ),
      ),
    );
    server.listen(port, "127.0.0.1", () => server.close(resolve));
  });
}

export function run(command, args, options = {}) {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, {
      stdio: "inherit",
      shell: false,
      ...options,
    });
    child.once("error", (error) =>
      reject(
        new Error(
          `Could not start ${command}: ${error.code || "launch failed"}. Check that it is installed and available on PATH.`,
        ),
      ),
    );
    child.once("exit", (code, signal) =>
      code === 0
        ? resolve()
        : reject(
            new Error(
              `${command} exited ${signal ? `after ${signal}` : `with code ${code}`}.`,
            ),
          ),
    );
  });
}
