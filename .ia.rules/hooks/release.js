// GuinalzID · FT-002 · verificação local antes da distribuição
const { execFileSync } = require("node:child_process");
const { readFileSync, mkdirSync, writeFileSync } = require("node:fs");
const { createHash } = require("node:crypto");
const path = require("node:path");
const root = path.resolve(__dirname, "../..");
const { assets } = require("../../package.json").agentsGovernance.release;

// A versão inicial é explícita. A base posterior vem da última tag alcançável.
exports.prepare = ({ payload }) => {
  const tags = execFileSync("git", ["tag", "--merged", "HEAD", "--sort=-v:refname", "--list", "v*"],
    { cwd: root, encoding: "utf8" }).split(/\r?\n/).filter(t => /^v\d+\.\d+\.\d+$/.test(t));
  const [major, minor, patch] = (tags[0] || "v0.0.0").slice(1).split(".").map(Number);
  if (payload.version !== [major, minor, patch + 1].join("."))
    throw Error("Versão fora do incremento de patch previsto no RCF.");
  execFileSync(process.execPath, ["--test", "test-hooks.cjs"], { cwd: root, stdio: "inherit", timeout: 90000 });
  execFileSync(process.platform === "win32" ? "python" : "python3",
    ["-B", "-m", "unittest", "-v"], { cwd: root, stdio: "inherit", timeout: process.platform === "win32" ? 180000 : 90000 });
  return { ok: true };
};

function pacote({ version, commit }) {
  if (!/^\d+\.\d+\.\d+(?:-[\w.-]+)?$/.test(version) || !/^[0-9a-f]{40}$/.test(commit))
    throw Error("Versão ou revisão inválida");
  const name = assets[0].name.replace("{version}", version);
  const source = assets[0].source.replace("{version}", version).replace("{commit}", commit);
  if (assets.length !== 1 || source !== ".ia.rules/cache/assembly/" + commit + "/" + name ||
      name !== "guinalzid-mirroring-from-free-to-paid-" + version + ".zip")
    throw Error("Destino do pacote divergente");
  const bytes = execFileSync(process.platform === "win32" ? "python" : "python3",
    ["-I", "-B", "montar.py", version], { cwd: root, timeout: 30000 });
  return { name, source, bytes, sha256: createHash("sha256").update(bytes).digest("hex") };
}

exports.assemble = ({ payload }) => {
  const { name, source, bytes } = pacote(payload);
  const files = payload.plan.files;
  if (files.length !== 1 || files[0].name !== name || files[0].source !== source)
    throw Error("Plano de montagem divergente");
  const destino = path.join(root, source);
  mkdirSync(path.dirname(destino), { recursive: true });
  writeFileSync(destino, bytes);
  return { ok: true };
};

exports.verify = ({ payload }) => {
  const { name, source, sha256, bytes } = pacote(payload);
  if (!payload.assets?.some(a => a.name === name && a.source === source && a.sha256 === sha256) ||
      !readFileSync(path.join(root, payload.directory || "", name)).equals(bytes))
    throw Error("Integridade da distribuição divergente em " + name);
  return { ok: true, arquivos: 1 };
};

// Falhar antes da integração se o provedor não comprovar tag, estado ou hashes.
exports.published = ({payload: {version}}) => {
  const gh = (...args) => execFileSync("gh", args, {cwd: root, encoding: "utf8", timeout: 60000}).trim();
  const tag = "v" + version;
  const release = JSON.parse(gh("release", "view", tag, "--json", "tagName,isDraft,isPrerelease,assets"));
  if (release.tagName !== tag || release.isDraft || release.isPrerelease ||
      gh("api", "repos/{owner}/{repo}/git/ref/tags/" + tag, "--jq", ".object.sha") !== process.env.GITHUB_SHA ||
      gh("api", "repos/{owner}/{repo}/releases/latest", "--jq", ".tag_name") !== tag)
    throw Error("Release remota divergente");
  const metadata = JSON.parse(readFileSync(path.join(root, "dist/releases", tag, "release.json")));
  require("../core/runtime/scripts/release-trigger-policy").assertProductAssets(metadata, release.assets);
  return {ok: true};
};
