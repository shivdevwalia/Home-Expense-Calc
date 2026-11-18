import { fileURLToPath } from "node:url";
import { join } from "node:path";
import { pythonPath, requireFile, run } from "./dev-utils.mjs";

const root = fileURLToPath(new URL("../", import.meta.url));
try {
  const python = pythonPath(root);
  await requireFile(
    python,
    "Existing backend virtual environment not found. Follow the first-time setup in README.md.",
  );
  await run(python, process.argv.slice(2), { cwd: join(root, "backend") });
} catch (error) {
  console.error(`[python] ${error.message}`);
  process.exitCode = 1;
}
