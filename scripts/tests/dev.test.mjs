import { test } from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:net";
import { join } from "node:path";
import {
  pythonPath,
  shellQuote,
  ensurePortAvailable,
  run,
} from "../dev-utils.mjs";

test("uses the existing platform-specific virtual environment", () => {
  assert.equal(
    pythonPath("/project", "win32"),
    join("/project", "backend", ".venv", "Scripts", "python.exe"),
  );
  for (const platform of ["darwin", "linux"])
    assert.equal(
      pythonPath("/project", platform),
      join("/project", "backend", ".venv", "bin", "python"),
    );
});
test("quotes paths with spaces for the platform shell", () => {
  assert.equal(
    shellQuote("C:\\Project folder\\python.exe", "win32"),
    '"C:\\Project folder\\python.exe"',
  );
  assert.equal(
    shellQuote("/project's folder/python", "linux"),
    "'/project'\\''s folder/python'",
  );
  assert.throws(() => shellQuote("C:\\%USERNAME%\\python.exe", "win32"));
});
test("refuses occupied ports without killing their listener", async () => {
  const server = createServer();
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  try {
    await assert.rejects(
      ensurePortAvailable(server.address().port),
      /already in use/,
    );
    assert.equal(server.listening, true);
  } finally {
    await new Promise((resolve) => server.close(resolve));
  }
});
test("reports child startup and nonzero-exit failures", async () => {
  await assert.rejects(
    run("nonexistent-v3-test-command", []),
    /Could not start/,
  );
  await assert.rejects(
    run(process.execPath, ["-e", "process.exit(7)"]),
    /code 7/,
  );
});
