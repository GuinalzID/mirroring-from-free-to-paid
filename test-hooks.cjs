// GuinalzID · FT-002 · ensaio sem credenciais, versão ou publicação
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { verifyLifecycle } = require("./.ia.rules/core/runtime/scripts/shared-lifecycle");
const { productPlan } = require("./.ia.rules/core/runtime/scripts/release-trigger-policy");
const { runReleaseHook } = require("./.ia.rules/scenarios/release/scripts/release-hooks");
const pkg = require("./package.json");

test("release verifica todos os hashes da declaração oficial", () => {
  verifyLifecycle(__dirname, "release");
  // Ensaiar a seleção de entrada sem reaproveitar uma versão já publicada em dist/.
  const { files } = productPlan(__dirname, "0.0.0-ensaio", pkg.agentsGovernance.release);
  assert.equal(files.length, 4);
  assert.equal(runReleaseHook("verify", { assets: files }).executed, true);
  assert.throws(() => runReleaseHook("verify", { assets: files.slice(1) }), /Integridade/);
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
