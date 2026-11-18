import concurrently from "concurrently";
import { fileURLToPath } from "node:url";
import { join } from "node:path";
import {
  ensurePortAvailable,
  pythonPath,
  requireFile,
  run,
  shellQuote,
} from "./dev-utils.mjs";

const root = fileURLToPath(new URL("../", import.meta.url));
const controller = new AbortController();
const abortStartup = () => controller.abort();
process.once("SIGINT", abortStartup);
process.once("SIGTERM", abortStartup);

try {
  const python = pythonPath(root);
  const next = join(
    root,
    "frontend",
    "node_modules",
    "next",
    "dist",
    "bin",
    "next",
  );
  await requireFile(
    python,
    "Backend virtual environment missing. Follow first-time setup in README.md; npm run dev never installs or downloads Python.",
  );
  await requireFile(
    next,
    "Frontend dependencies missing. Run npm --prefix frontend ci first.",
  );
  await requireFile(
    join(root, ".env"),
    "Private V3 .env missing. Copy .env.example to .env once and review local settings. Existing files must not be overwritten.",
  );
  await Promise.all([ensurePortAvailable(3000), ensurePortAvailable(8000)]);
  console.log(
    "[dev] Starting PostgreSQL and Mailpit; waiting up to 90 seconds for Compose health checks.",
  );
  await run(
    "docker",
    [
      "compose",
      "up",
      "-d",
      "--wait",
      "--wait-timeout",
      "90",
      "postgres",
      "mailpit",
    ],
    { cwd: root, signal: controller.signal },
  );
  if (controller.signal.aborted) throw new Error("Startup cancelled.");
  // Reuse the existing backend configuration and verify the actual configured DB, not just pg_isready.
  await run(
    python,
    [
      "-c",
      "from sqlalchemy import text; from app.core.db import session_factory; db=session_factory()(); db.execute(text('SELECT 1')); db.close(); print('[dev] Configured PostgreSQL connection verified.')",
    ],
    { cwd: join(root, "backend"), signal: controller.signal },
  );
  if (controller.signal.aborted) throw new Error("Startup cancelled.");
  console.log(
    "[dev] App http://localhost:3000 | API http://127.0.0.1:8000 | Mail http://localhost:8025",
  );
  console.log(
    "[dev] Ctrl+C stops both native servers. Docker services and database data remain; npm run services:stop stops containers.",
  );
  process.removeListener("SIGINT", abortStartup);
  process.removeListener("SIGTERM", abortStartup);
  const { result } = concurrently(
    [
      {
        name: "api",
        cwd: join(root, "backend"),
        command: `${shellQuote(python)} ${shellQuote(join(root, "scripts", "run_backend.py"))}`,
        prefixColor: "cyan",
      },
      {
        name: "web",
        cwd: join(root, "frontend"),
        command: `${shellQuote(process.execPath)} ${shellQuote(next)} dev --hostname 127.0.0.1 --port 3000`,
        prefixColor: "green",
      },
    ],
    {
      shell: process.platform === "win32" ? "cmd.exe" : "/bin/sh",
      prefix: "name",
      killOthersOn: ["success", "failure"],
      killSignal: "SIGTERM",
      killTimeout: 5000,
      successCondition: "all",
    },
  );
  try {
    await result;
  } catch {
    process.exitCode = 1;
  }
} catch (error) {
  if (controller.signal.aborted)
    console.log(
      "[dev] Startup cancelled. Docker services may still be running; stop them with npm run services:stop.",
    );
  else
    console.error(
      `[dev] Startup failed: ${error.message}\n[dev] Check Docker is running, ports are available, and follow README.md troubleshooting. No dependencies or migrations were installed automatically.`,
    );
  process.exitCode = controller.signal.aborted ? 130 : 1;
} finally {
  process.removeListener("SIGINT", abortStartup);
  process.removeListener("SIGTERM", abortStartup);
}
