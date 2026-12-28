// GuinalzID · FT-002 · ensaio sem credenciais, versão ou publicação
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { verifyLifecycle } = require("./.ia.rules/core/runtime/scripts/shared-lifecycle");
const { productPlan, hashInputs } = require("./.ia.rules/core/runtime/scripts/release-trigger-policy");
const { runReleaseHook } = require("./.ia.rules/scenarios/release/scripts/release-hooks");
const pkg = require("./package.json");

test("release verifica todos os hashes da declaração oficial", () => {
  verifyLifecycle(__dirname, "release");
  // Ensaiar a seleção de entrada sem reaproveitar uma versão já publicada em dist/.
  const version = "0.0.0-ensaio";
  const commit = require("node:child_process").execFileSync("git", ["rev-parse", "HEAD"], {encoding:"utf8"}).trim();
  const plan = productPlan(__dirname, version, pkg.agentsGovernance.release);
  assert.equal(plan.files.length, 1);
  assert.equal(runReleaseHook("assemble", {version, commit, plan}).executed, true);
  hashInputs(__dirname, plan);
  const directory = require("node:path").dirname(plan.files[0].source);
  const payload = {version, commit, directory, assets:plan.files};
  assert.equal(runReleaseHook("verify", payload).executed, true);
  assert.throws(() => runReleaseHook("verify", {...payload, assets:[]}), /Integridade/);
});
test("publish bloqueia parâmetros estranhos antes do transporte", () => {
  verifyLifecycle(__dirname, "publish");
  assert.throws(() => require("./.ia.rules/hooks/publish")({args: ["--force"]}), /autorizado/);
});


test("o hook recusa dev mesmo com proteção e configuração coincidentes", () => {
  const anterior = process.env;
  try {
    process.env = {...anterior, GITHUB_ACTIONS: "true", GITHUB_EVENT_NAME: "push", GITHUB_REF_PROTECTED: "true",
      MIRROR_TOKEN: "teste", ORIGIN_TOKEN: "teste", MIRROR_BRANCH_ORIGEM: "dev", GITHUB_REF: "refs/heads/dev"};
    const validar = require("./.ia.rules/hooks/publish.pre");
    assert.throws(() => validar({args: []}), /autorizado/);
    process.env.GITHUB_REF = "refs/heads/main";
    process.env.MIRROR_BRANCH_ORIGEM = "main";
    validar({args: []});
  } finally {
    process.env = anterior;
  }
});
