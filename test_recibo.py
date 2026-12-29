# GuinalzID · https://github.com/GuinalzID/mirroring-from-free-to-paid · RCF.md · FT-052
# SPDX-License-Identifier: MPL-2.0
"""Contrato de leitura do projeto. APIs falsas só aceitam GET em caminhos conhecidos."""
from argparse import Namespace
import base64
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from test_mirror import CFG, SHA, PAI, NOVO, ARVORE, arvore, revisao
from tools.capacidade import calcular
from workflows import mirror as m


class Recibo(unittest.TestCase):
    def setUp(self):
        """Preparar pontas, política e execução independentes do código do projeto."""
        self.cfg = dict(CFG, perfil="projeto", publicar=True, aguardar=False)
        self.bruto = json.dumps(self.cfg).encode()
        self.itens = {m.CONFIG: self.bruto, "app.py": b"raise AssertionError"}
        self.origem = {"": dict(id=1, full_name="O/P", private=True, archived=False, fork=False, default_branch="main"),
                       "/git/ref/heads/main": {"object": {"sha": SHA}},
                       "/contents/" + m.CONFIG + "?ref=" + SHA: dict(type="file", path=m.CONFIG, sha=m.objeto(self.bruto))}
        self.run = dict(id=12, run_attempt=1, status="completed", conclusion="success",
                        head_sha=NOVO, head_branch="main", event="workflow_dispatch",
                        repository=dict(id=2), head_repository=dict(id=2), display_title="publish-" + PAI,
                        path=".github/workflows/" + m.FLUXOS["projeto"])
        self.destino = {"": dict(self.origem[""], id=2, full_name="D/O_P"),
                        "/git/ref/heads/main": {"object": {"sha": NOVO}},
                        "/git/ref/heads/mirror-project": {"object": {"sha": PAI}},
                        "/git/commits/" + PAI: revisao(self.cfg),
                        "/git/trees/" + ARVORE + "?recursive=1": arvore(ARVORE, self.itens),
                        "/actions/runs/12": self.run}
        self.opts = Namespace(replica=PAI, arvore=ARVORE, execucao=12, tentativa=1)
        self.url("https://site.example/")
        self.indice = hashlib.sha256(b"indice").hexdigest()
        self.job = dict(run_id=12, run_attempt=1, head_sha=NOVO, status="completed", conclusion="success",
                        name="mirror-deploy-1-81-" + self.indice,
                        steps=[dict(name="mirror-deploy", status="completed", conclusion="success")])
        self.jobs = [self.job, dict(self.job, name="mirror-package",
                                   steps=[dict(name="mirror-upload", status="completed", conclusion="success")])]
        self.destino["/actions/runs/12/attempts/1/jobs?per_page=100"] = dict(total_count=2, jobs=self.jobs)
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.entrada = Path(tmp.name)
        (self.entrada / "projeto").mkdir()
        self.preparar(self.itens["app.py"])
        for alvo in (m.time, m.subprocess):
            guarda = patch.object(alvo, "sleep" if alvo is m.time else "run", side_effect=AssertionError)
            guarda.start()
            self.addCleanup(guarda.stop)

    def url(self, url):
        """O arquivo de controle está na revisão da origem."""
        caminho = m.BASE + "/publicacao.json"
        bruto = json.dumps(dict(url=url)).encode()
        self.origem["/contents/" + caminho + "?ref=" + SHA] = dict(
            type="file", path=caminho, sha=m.objeto(bruto), encoding="base64",
            content=base64.b64encode(bruto).decode())

    def test_prova_por_tentativa(self):
        """Rejeitar retry anterior à consulta, pacote ausente e deploy ignorado."""
        with patch.object(m, "verificar_http", side_effect=AssertionError):
            for alvo, campos in [(self.run, dict(run_attempt=2)), (self.job, dict(run_attempt=2)),
                                 (self.job, dict(name="mirror-deploy-2-81-" + self.indice)),
                                 (self.job["steps"][0], dict(conclusion="skipped")),
                                 (self.jobs[1], dict(head_sha=SHA)), (self.jobs[1], dict(name="outro"))]:
                with patch.dict(alvo, campos):
                    self.assertRaises(ValueError, self.consultar, recibo=self.opts)
            self.destino["/git/ref/heads/main"]["object"]["sha"] = SHA
            self.assertRaisesRegex(m.Recusa, "CONTROLE_SUPERADO", self.consultar, recibo=self.opts)

    def preparar(self, dados):
        """Gerar o diretório aprovado, sem ZIP."""
        (self.entrada / "mirror.json").write_text(json.dumps({"app.py": hashlib.sha256(dados).hexdigest()}))
        (self.entrada / "projeto/app.py").write_bytes(dados)

    def consultar(self, **opcoes):
        """Usar somente as duas tabelas privadas como API."""
        return m.consultar_projeto(self.origem.__getitem__, self.destino.__getitem__, self.cfg,
                                   self.bruto, SHA, **opcoes)

    def test_preparacao(self):
        """A igualdade evita transporte, sem certificar implantação."""
        with patch.object(m.zipfile, "ZipFile", side_effect=AssertionError):
            self.assertEqual(self.consultar(entrada=self.entrada),
                             dict(estado="igual", origem=SHA, replica=PAI, arvore=ARVORE))
            self.preparar(b"novo")
            self.assertEqual(self.consultar(entrada=self.entrada), dict(estado="enviar", origem=SHA))
            (self.entrada / "projeto/app.py").write_bytes(b"desvio")
            self.assertRaisesRegex(m.Recusa, "INTEGRIDADE", self.consultar, entrada=self.entrada)
            self.preparar(b"github_pat_" + b"x"*40)
            self.assertRaisesRegex(m.Recusa, "SEGREDO", self.consultar, entrada=self.entrada)

    def test_leitura_https_e_repeticao(self):
        """Duas provas por confirmação, sem segredo, POST ou repetição da publicação."""
        def resposta(req, timeout):
            self.assertFalse(req.has_header("Authorization"))
            self.assertEqual(req.get_method(), "GET")
            self.assertEqual(req.full_url.split("?")[1], "rev=" + PAI)
            dados = io.BytesIO(PAI.encode() if "mirror-version.txt" in req.full_url else b"indice")
            dados.status = 200
            return dados
        with patch.object(m, "build_opener") as abrir:
            abrir.return_value.open.side_effect = resposta
            primeiro = self.consultar(recibo=self.opts)
            self.assertEqual(primeiro["estado"], "confirmado")
            self.assertEqual(primeiro, self.consultar(recibo=self.opts))
            self.assertEqual(abrir.return_value.open.call_count, 4)
            self.job["name"] = "mirror-deploy-1-81-" + "0"*64
            self.assertRaisesRegex(m.Recusa, "HTTPS_DIVERGENTE", self.consultar, recibo=self.opts)
            self.url("http://site.example")
            self.assertRaises(ValueError, self.consultar, recibo=self.opts)

    def test_recusas(self):
        """Nenhum desvio libera a etapa HTTPS."""
        with patch.object(m, "verificar_http", side_effect=AssertionError):
            for campo, valor in dict(id=13, run_attempt=0, status="queued", conclusion="cancelled",
                                     head_sha=SHA, head_branch="dev", event="push", head_repository=dict(id=1),
                                     display_title="publish-" + NOVO, path="falso.yml").items():
                with self.subTest(campo=campo), patch.dict(self.run, {campo: valor}):
                    self.assertRaises(ValueError, self.consultar, recibo=self.opts)
            for campo, valor in dict(replica="x", arvore=NOVO, execucao=False, tentativa=0).items():
                with self.subTest(campo=campo), patch.object(self.opts, campo, valor):
                    self.assertRaises(ValueError, self.consultar, recibo=self.opts)
            for alvo in (self.origem[""], self.destino[""]):
                with patch.dict(alvo, private=False):
                    self.assertRaises(ValueError, self.consultar, recibo=self.opts)
            with patch.dict(self.cfg, aguardar=True):
                self.assertRaises(ValueError, self.consultar, recibo=self.opts)
            self.destino["/git/trees/" + ARVORE + "?recursive=1"]["truncated"] = True
            self.assertRaises(m.Recusa, self.consultar, recibo=self.opts)

    def test_corrida(self):
        """Revalidar controle, tentativa e ambas as pontas depois da prova externa."""
        for alvo, chave, valor in [(self.run, "run_attempt", 2),
                                   (self.destino["/git/ref/heads/main"]["object"], "sha", SHA),
                                   (self.destino["/git/ref/heads/mirror-project"]["object"], "sha", NOVO),
                                   (self.origem["/git/ref/heads/main"]["object"], "sha", PAI)]:
            def alterar(*args, **kwargs):
                alvo[chave] = valor
                return True
            with patch.dict(alvo), patch.object(m, "verificar_http", side_effect=alterar):
                self.assertRaises(ValueError, self.consultar, recibo=self.opts)

    def test_reuso_de_outra_origem(self):
        """Uma réplica de SHA anterior exige equivalência integral, inclusive da política."""
        self.destino["/git/commits/" + PAI]["message"] = m.mensagem(self.cfg, NOVO, ARVORE, "a"*40)
        with patch.object(m, "verificar_http", return_value=True):
            self.assertRaisesRegex(m.Recusa, "ORIGEM_DIVERGENTE", self.consultar, recibo=self.opts)
            self.assertEqual(self.consultar(recibo=self.opts, entrada=self.entrada)["estado"], "confirmado")
            self.preparar(b"novo")
            self.assertRaises(m.Recusa, self.consultar, recibo=self.opts, entrada=self.entrada)

    def test_cli(self):
        """Consumir a configuração versionada e só tokens de leitura. Bloquear campos parciais."""
        with patch.object(m, "ler_local", return_value=self.bruto), \
                patch.dict(m.os.environ, ORIGIN_TOKEN="a", MIRROR_READ_TOKEN="b", clear=True), \
                patch.object(m, "canal", side_effect=[self.origem.__getitem__, self.destino.__getitem__]) as canal, \
                patch.object(m, "verificar_http", return_value=True), patch("sys.stdout", new_callable=io.StringIO) as out:
            args = ["--confirmar-projeto", "--origem", SHA, "--replica", PAI, "--arvore", ARVORE,
                    "--execucao", "12", "--tentativa", "1"]
            self.assertRaises(ValueError, m.consulta_cli, args[:-2])
            m.consulta_cli(args)
            self.assertEqual([c.args for c in canal.call_args_list], [("O/P", "a"), ("D/O_P", "b")])
            self.assertEqual(json.loads(out.getvalue())["execucao"], 12)

    def test_tentativa_substituida(self):
        """Rejeitar a expectativa anterior e aceitar só o pacote da nova tentativa aprovada."""
        self.run["run_attempt"] = 2
        self.destino["/actions/runs/12/attempts/2/jobs?per_page=100"] = dict(total_count=2, jobs=self.jobs)
        with patch.object(m, "verificar_http", return_value=True) as prova:
            self.assertRaises(ValueError, self.consultar, recibo=self.opts)
            self.opts.tentativa = 2
            self.assertRaises(ValueError, self.consultar, recibo=self.opts)
            prova.assert_not_called()
            for job in self.jobs:
                job["run_attempt"] = 2
            self.job["name"] = "mirror-deploy-2-82-" + self.indice
            recibo = self.consultar(recibo=self.opts)
            self.assertEqual((recibo["tentativa"], recibo["artefato"]), (2, 82))
            prova.assert_called_once_with("https://site.example/", PAI, self.indice, por_sha256=True)

    def test_marcador_e_controle(self):
        """Não aceitar o marcador anterior, sequer com HTTP 200. Não seguir desvios de controle."""
        with patch.object(m, "build_opener") as abrir:
            antigo = io.BytesIO(NOVO.encode())
            antigo.status = 200
            abrir.return_value.open.return_value = antigo
            self.assertRaisesRegex(m.Recusa, "HTTPS_DIVERGENTE", self.consultar, recibo=self.opts)
            self.assertEqual(abrir.return_value.open.call_count, 1)
            self.origem["/contents/" + m.CONFIG + "?ref=" + SHA]["sha"] = NOVO
            self.assertRaises(ValueError, self.consultar, recibo=self.opts)

    def test_capacidade(self):
        """Incluir arredondamento por job e distinguir tentativas de entregas."""
        self.assertEqual(calcular([42, 121, 45], extras=31, outros_min=200, mib=90, outros_mib=300),
                         dict(tentativas=341, minutos_por_tentativa=5, minutos=1905, media_mib=1290,
                              margem_min=495, margem_mib=348.4, dentro_da_reserva=True))
        self.assertFalse(calcular([1, 361], mib=164)["dentro_da_reserva"])
        self.assertFalse(calcular([1], mib=90, horas=48)["dentro_da_reserva"])
        self.assertRaises(ValueError, calcular, [-1])
