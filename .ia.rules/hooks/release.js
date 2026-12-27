// GuinalzID · FT-002 · verificação local antes da distribuição
const { execFileSync } = require("node:child_process");
const { readFileSync } = require("node:fs");
const { createHash } = require("node:crypto");
const path = require("node:path");
const root = path.resolve(__dirname, "../..");
const { assets } = require("../../package.json").agentsGovernance.release;

exports.prepare = () => {
  execFileSync(process.platform === "win32" ? "python" : "python3",
    ["-B", "-m", "unittest", "-v"], { cwd: root, stdio: "inherit", timeout: 90000 });
  return { ok: true };
};

exports.verify = ({ payload }) => {
  for (const { name, source } of assets) {
    const hash = createHash("sha256").update(readFileSync(path.join(root, source))).digest("hex");
    if (!payload.assets?.some(a => a.name === name && a.source === source && a.sha256 === hash))
      throw Error("Integridade da distribuição divergente em " + name);
  }
  return { ok: true, arquivos: assets.length };
};
