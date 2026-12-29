# GuinalzID · https://github.com/GuinalzID/mirroring-from-free-to-paid · RCF.md
# SPDX-License-Identifier: MPL-2.0
"""Provas sem secret, site ou dependência de rede."""
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
import zipfile

from workflows import mirror as m
from test_mirror import SHA, CFG, revisao, arvore, BASE


def build(arquivos, extra=None):
    """Montar o formato entregue pelo produtor em memória."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("mirror.json", json.dumps({n: hashlib.sha256(b).hexdigest() for n, b in arquivos.items()}))
        for nome, dados in arquivos.items():
            z.writestr("site/" + nome, dados)
        if extra:
            z.writestr(extra, b"")
    return buffer.getvalue()


def amostra_volume():
    """Reproduzir a distribuição de tamanhos da issue #2 com 425 blobs distintos."""
    tamanhos = [2606569] + [2000000]*15 + [58000]*408
    tamanhos.append(56528177 - sum(tamanhos))
    nomes = ["index.html", "a.svg", "a.json", "a.xml", "a.mjs"]
    nomes += [f"img/{i}.webp" for i in range(145)] + [f"{i}.html" for i in range(275)]
    return {n: (n.encode() + b"\n").ljust(k, b"x") for n, k in zip(nomes, tamanhos, strict=True)}


class Pacotes(unittest.TestCase):
    def promover(self, dados, politica="padrao", **mudancas):
        digest = hashlib.sha256(dados).hexdigest()
        env = dict(GITHUB_SHA=SHA, GITHUB_RUN_ID="9", MIRROR_ARTIFACT="42", MIRROR_DIGEST=digest)
        run = dict(id=9, repository_id=1, head_repository_id=1, head_sha=SHA, head_branch="main")
        run.update(mudancas)
        meta = dict(workflow_run=run, id=42, expired=False, size_in_bytes=len(dados), digest="sha256:" + digest)
        return m.validar_build(meta, env, dict(CFG, politica=politica), lambda _: dados)

    def test_volume_equivalente_e_transporte_em_lote(self):
        dados = build(amostra_volume())
        self.assertRaises(ValueError, self.promover, dados)
        pacote = self.promover(dados, "volume")
        self.assertEqual(len(pacote)-1, 425)
        self.assertEqual(sum(map(len, pacote.values())), 56528177)
        self.assertEqual(sum(len(b) > 1000000 for b in pacote.values()), 16)
        self.assertEqual(max(map(len, pacote.values())), 2606569)
        origem, destino = par()
        lote = Mock(return_value=SHA)
        self.assertEqual(m.publicar(origem, destino, dict(CFG, politica="volume"), SHA, pacote, lote), SHA)
        lote.assert_called_once()
        self.assertEqual(destino.call_count, 4)

    def test_limites_e_segredos(self):
        for politica in m.LIMITES:
            qtd, item, total = m.LIMITES[politica]
            for itens in ({"index.html": b"ghp_" + b"x"*40}, {"../a.js": b""},
                          {"private.pem": b""}, {"x.sh": b""}, {"index.html": b"x"*(item+1)},
                          {f"{i}.html": b"" for i in range(qtd)},
                          {f"{i}.html": b"x"*item for i in range(total//item + 1)}):
                with self.subTest(politica=politica, item=next(iter(itens))):
                    self.assertRaises(ValueError, self.promover, build({"index.html": b"a", **itens}), politica)
        self.assertRaises(ValueError, self.promover, build({"index.html": b"", "a.svg": b""}))

    def test_proveniencia(self):
        dados = build({"index.html": b"a"})
        self.assertEqual(self.promover(dados)["index.html"], b"a")
        for campo, valor in (("id", 10), ("head_repository_id", 3), ("head_branch", "dev"),
                             ("repository_id", 2), ("head_sha", "b"*40)):
            self.assertRaises(ValueError, self.promover, dados, **{campo: valor})
        for extra in (".github/workflows/a.yml", "site/ausente.html", "../index.html"):
            self.assertRaises(ValueError, self.promover, build({"index.html": b""}, extra))
        with patch.object(m, "validar_build", wraps=m.validar_build) as chamada:
            self.promover(dados)
            meta, env, config, baixar = chamada.call_args.args
        self.assertRaises(ValueError, m.validar_build, meta, env, config, lambda n: b"z"*n)
        self.assertRaises(ValueError, m.validar_build, dict(meta, expired=True), env, config, baixar)
        self.assertRaises(ValueError, m.validar_build, meta, dict(env, MIRROR_DIGEST="0"*64), config, baixar)
        self.assertRaises(ValueError, m.entrada_build, self.fail, {"MIRROR_REQUIRE_BUILD": "true"}, CFG)

    def test_link_zip(self):
        dados = build({"index.html": b"a"})
        nome = dados.index(b"PK\x01\x02", dados.index(b"PK\x01\x02")+1)
        alterado = dados[:nome+38] + (0o120777 << 16).to_bytes(4, "little") + dados[nome+42:]
        self.assertRaises(ValueError, self.promover, alterado)


def par(branch="main"):
    """Simular dois repositórios isolados com nomes, identidades e refs distintas."""
    def api(nome, ident, principal):
        def responder(path):
            if not path:
                return dict(id=ident, full_name=nome, default_branch=principal, private=True, archived=False, fork=False)
            if path.startswith("/git/ref/heads/"):
                return {"object": {"sha": SHA}}
            if path == "/git/commits/" + SHA:
                return revisao(sha=SHA, gerenciada=False)
            if path == "/git/trees/" + BASE + "?recursive=1":
                return arvore(BASE, {})
            raise AssertionError(path)
        return Mock(side_effect=responder)
    return api("O/P", 1, branch), api("D/O_P", 2, "main")


class Fluxo(unittest.TestCase):
    def test_evento_e_principal(self):
        with TemporaryDirectory() as tmp:
            arquivo = Path(tmp)/"evento"
            for branch in ["main", "master", "dev", "apoio"]:
                config = dict(CFG, branch_origem=branch)
                ref = "refs/heads/" + branch
                env = dict(GITHUB_EVENT_NAME="push", GITHUB_REF=ref, GITHUB_REPOSITORY="O/P", GITHUB_SHA=SHA,
                           GITHUB_EVENT_PATH=str(arquivo), GITHUB_REF_PROTECTED="true", MIRROR_BRANCH_ORIGEM=branch)
                evento = dict(repository=par(branch)[0](""), ref=ref, after=SHA, deleted=False, forced=False)
                arquivo.write_text(json.dumps(evento))
                if branch in ("dev", "apoio"):
                    self.assertRaises(ValueError, m.verificar_push, env, config)
                    continue
                m.verificar_push(env, config)
                outra = "master" if branch == "main" else "main"
                origem, destino = par(outra)
                self.assertRaises(ValueError, m.publicar, origem, destino, config, SHA, {})
                destino.assert_not_called()
                for v in ("pull_request", "schedule", "workflow_dispatch"):
                    self.assertRaises(ValueError, m.verificar_push, dict(env, GITHUB_EVENT_NAME=v), config)
                self.assertRaises(ValueError, m.verificar_push, dict(env, MIRROR_BRANCH_ORIGEM=outra), config)
                for delta in [dict(deleted=True), dict(forced=True), dict(after="a"*40), dict(ref="refs/tags/main")]:
                    arquivo.write_text(json.dumps({**evento, **delta}))
                    self.assertRaises(ValueError, m.verificar_push, env, config)

    def test_implantacao(self):
        run = dict(id=7, display_title="publish-"+SHA, status="completed", conclusion="success",
                   path=".github/workflows/guinalzid-mirroring-from-free-to-paid-publish.yml", event="workflow_dispatch")
        api = Mock(side_effect=lambda path: run if path != "/pages" else {"html_url": "https://example.org/"})
        conferir = Mock()
        with patch.object(m, "verificar_http", side_effect=[False, True]) as http, patch.object(m.time, "sleep"):
            m.acompanhar(api, 7, SHA, b"site", conferir)
            self.assertEqual(http.call_count, 2)
            conferir.assert_called_once()
            run["conclusion"] = "failure"
            self.assertRaises(ValueError, m.acompanhar, api, 7, SHA, b"", self.fail)
            self.assertRaises(TimeoutError, m.acompanhar, api, 7, SHA, b"", self.fail, 0)
            self.assertRaises(ValueError, m.acompanhar, api, 8, SHA, b"", self.fail)

    def test_http(self):
        with patch.object(m, "build_opener") as op:
            resposta = op.return_value.open.return_value.__enter__.return_value
            resposta.status = 200
            resposta.read.side_effect = [b"antigo", SHA.encode(), b"antigo", SHA.encode(), b"site"]
            for esperado in (False, False, True):
                self.assertEqual(m.verificar_http("https://example.org/", SHA, b"site"), esperado)
            self.assertRaises(ValueError, m.verificar_http, "http://example.org/", SHA, b"site")

    def test_fluxo_integrado_principais_e_retomada(self):
        """Executar o ponto de entrada completo, com dois servidores simulados e ZIP real."""
        from contextlib import chdir, redirect_stdout
        for branch in ("main", "master"):
            with self.subTest(branch=branch), TemporaryDirectory() as tmp, chdir(tmp), redirect_stdout(io.StringIO()) as log:
                pasta = Path(".github/guinalzid/mirroring-from-free-to-paid")
                pasta.mkdir(parents=True)
                (pasta/"destino.json").write_text(json.dumps(dict(CFG, branch_origem=branch, politica="volume")))
                origem, destino = par(branch)
                ref = "refs/heads/" + branch
                Path("push").write_text(json.dumps(dict(repository=origem(""), ref=ref, after=SHA,
                                                        deleted=False, forced=False)))
                env = dict(GITHUB_EVENT_NAME="push", GITHUB_REF=ref, GITHUB_REPOSITORY="O/P", GITHUB_SHA=SHA,
                           GITHUB_EVENT_PATH="push", GITHUB_REF_PROTECTED="true", MIRROR_BRANCH_ORIGEM=branch,
                           GITHUB_REPOSITORY_ID="1", GITHUB_OUTPUT="saidas", ORIGIN_TOKEN="teste", MIRROR_TOKEN="teste", GITHUB_RUN_ID="9",
                           MIRROR_ARTIFACT="42", MIRROR_REQUIRE_BUILD="true")
                dados = build({"index.html": b"teste"})
                env["MIRROR_DIGEST"] = hashlib.sha256(dados).hexdigest()
                execucoes = []
                padrao = destino.side_effect
                fonte = origem.side_effect

                def receber(path):
                    if path.endswith("/zip"):
                        raise m.HTTPError("https://example.org", 302, "", {"Location":"https://example.org/a"}, io.BytesIO())
                    if path == "/actions/artifacts/42":
                        return dict(id=42, digest="sha256:" + hashlib.sha256(dados).hexdigest(), expired=False,
                                    size_in_bytes=len(dados), workflow_run=dict(id=9, head_branch=branch,
                                    head_sha=SHA, repository_id=1, head_repository_id=1))
                    return fonte(path)

                def responder(path, corpo=None, metodo=None):
                    if path == "/pages":
                        return dict(build_type="workflow", html_url="https://example.org")
                    if "/runs?" in path:
                        return {"workflow_runs": execucoes}
                    if path.endswith("/dispatches"):
                        execucoes.append(dict(display_title="publish-"+SHA, head_branch="main", status="completed",
                                             conclusion="success", id=7, path=".github/workflows/guinalzid-mirroring-from-free-to-paid-publish.yml",
                                             event="workflow_dispatch"))
                        return {"workflow_run_id": 7}
                    if path == "/actions/runs/7":
                        return execucoes[0]
                    return padrao(path)

                origem.side_effect, destino.side_effect = receber, responder
                with patch.object(m, "canal", side_effect=lambda repo, token: origem if repo=="O/P" else destino), \
                     patch.object(m, "usar_lote", return_value=True), \
                     patch.object(m, "build_opener") as abrir, patch.object(m, "via_git") as lote:
                    resposta = abrir.return_value.open.return_value.__enter__.return_value
                    resposta.status = 200
                    resposta.read.side_effect = [dados, dados, SHA.encode(), b"teste", dados, SHA.encode(), b"teste"]
                    lote.side_effect = [TimeoutError(), SHA, SHA]
                    self.assertRaises(TimeoutError, m.executar, env)
                    self.assertFalse(execucoes or Path("saidas").exists())
                    m.executar(env)
                    m.executar(env)
                    self.assertIn("Pages verificado", log.getvalue())
                    self.assertEqual(lote.call_args.args[4][m.CONFIG], Path(m.CONFIG).read_bytes())
                    self.assertEqual(len(execucoes), 1)
                    self.assertEqual(Path("saidas").read_text().count("execucao=7\nverificado=true"), 2)

    def test_token_revogado(self):
        origem, destino = par()
        destino.side_effect = m.HTTPError("https://example.org", 401, "negado", {}, io.BytesIO())
        self.assertRaises(m.HTTPError, m.publicar, origem, destino, CFG, SHA, {}, self.fail)
        destino.assert_called_once_with("")
        destino.side_effect.close()
