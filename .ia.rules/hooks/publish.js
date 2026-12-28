// GuinalzID · FT-002 · transporte único, sem lógica de versão
const { execFileSync } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");

module.exports = context => {
  require("./publish.pre")(context);
  const { rootDir, args } = context;
  const instalado = path.join(rootDir, ".github/guinalzid/mirroring-from-free-to-paid/mirror.py");
  const programa = fs.existsSync(instalado) ? instalado : path.join(rootDir, "workflows/mirror.py");
  const comando = args.includes("--check")
    ? ["-c", "import ast,sys,pathlib; ast.parse(pathlib.Path(sys.argv[1]).read_bytes())", programa]
    : [programa];
  execFileSync(process.platform === "win32" ? "python" : "python3", ["-I", "-B", ...comando],
    { cwd: rootDir, stdio: "inherit", timeout: 1440000 });
  return { ok: true };
};
