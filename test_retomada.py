# GuinalzID · https://github.com/GuinalzID/mirroring-from-free-to-paid · RCF.md · FT-054
# SPDX-License-Identifier: MPL-2.0
"""Prova de retomada do operador com o motor da distribuição e APIs de leitura simuladas."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import test_recibo
from test_mirror import SHA, PAI, ARVORE, NOVO
from tools import retomar_projeto as r
from tools.capacidade import calcular


class Retomada(unittest.TestCase):
    def setUp(self):
        """Reutilizar o par da v0.0.16. Cada chamada abre e fecha o diário."""
        self.par = test_recibo.Recibo()
        self.par.setUp()
        self.addCleanup(self.par.doCleanups)
        self.base = ["--diario", str(self.par.entrada.resolve())]
        self.args = ["registrar", "--origem", SHA, "--replica", PAI, "--arvore", ARVORE,
                     "--execucao", "12", "--tentativa", "1"]
        self.leituras = []
        self.config = patch.object(r, "controle", return_value=(self.par.cfg, self.par.bruto))
        self.config.start()
        self.addCleanup(self.config.stop)
        self.enterContext(patch.dict(os.environ, ORIGIN_TOKEN="origem", MIRROR_READ_TOKEN="leitura", clear=True))
        self.enterContext(patch.object(r.M, "canal", self.canal))
        self.http = self.enterContext(patch.dict(r.M.consultar_projeto.__globals__,
                                                 verificar_http=lambda *a, **kw: True))

    def canal(self, repo, token):
        """Recusar escrita, Pages e credencial alheia ao repositório."""
        dados, esperado = {"O/P": (self.par.origem, "origem"), "D/O_P": (self.par.destino, "leitura")}[repo]
        self.assertEqual(token, esperado)

        def get(path):
            self.assertNotIn("/pages", path)
            self.leituras.append((repo, path))
            return dados[path]
        return get

    def executar(self, *args):
        """Uma invocação autônoma da interface."""
        return r.executar(self.base + list(args))

    def test_agenda_ultima_entrega(self):
        """Um único registro basta mesmo sem outra publicação ou operador."""
        chave = self.executar(*self.args, "--automatico")["chave"]
        with patch.dict(self.par.run, status="in_progress", conclusion=None):
            self.assertEqual(self.executar("processar"), dict(estado="pendente", chave=chave))
        self.assertEqual(self.leituras.count(("D/O_P", "/actions/runs/12")), 1)
        self.assertIsNone(self.executar("consultar")["recibo"])
        prova = self.executar("processar")
        self.assertEqual((prova["estado"], prova["novo"], prova["chave"]), ("confirmado", True, chave))
        self.assertEqual(prova["recibo"], self.executar("consultar")["recibo"])
        self.assertRaisesRegex(r.M.Recusa, "ENTREGA_CONFIRMADA", self.executar, *self.args, "--anterior", chave)
        self.leituras.clear()
        with patch.dict(os.environ, clear=True):
            self.assertEqual(self.executar("processar"), dict(estado="sem_pendencia"))
        self.assertEqual(self.leituras, [])

    def test_agenda_preserva_legado_e_consentimento(self):
        """A intenção explícita entra na chave e nunca é herdada pela próxima tentativa."""
        manual = self.executar(*self.args)["chave"]
        with patch.dict(os.environ, clear=True):
            self.assertEqual(self.executar("processar"), dict(estado="manual"))
        self.assertRaises(r.M.Recusa, self.executar, *self.args, "--automatico")
        a = self.executar(*self.args, "--anterior", manual, "--automatico")["chave"]
        self.assertNotEqual(a, manual)
        self.executar(*self.args[:-1], "2", "--anterior", a)
        self.assertEqual(self.executar("processar"), dict(estado="manual"))
        self.assertEqual(self.leituras, [])

    def test_agenda_nao_reabre_prova(self):
        """Uma troca de autorização não pode gerar outra confirmação da mesma entrega."""
        chave = self.executar(*self.args)["chave"]
        self.assertTrue(self.executar("confirmar", "--chave", chave)["novo"])
        self.assertRaisesRegex(r.M.Recusa, "ENTREGA_CONFIRMADA", self.executar, *self.args,
                               "--anterior", chave, "--automatico")
        self.assertEqual(self.executar("processar"), dict(estado="sem_pendencia"))

    def test_agenda_nao_converte_falha_em_sucesso(self):
        """Falha, revisão incerta e HTTPS divergente deixam o pedido sem recibo."""
        self.executar(*self.args, "--automatico")
        for campos in (dict(conclusion="failure"), dict(run_attempt=2), dict(head_sha=SHA)):
            with patch.dict(self.par.run, campos):
                self.assertRaises(ValueError, self.executar, "processar")
        self.http["verificar_http"] = lambda *a, **kw: False
        self.assertRaisesRegex(r.M.Recusa, "HTTPS_DIVERGENTE", self.executar, "processar")
        self.assertIsNone(self.executar("consultar")["recibo"])
        self.http["verificar_http"] = lambda *a, **kw: True
        self.assertTrue(self.executar("processar")["novo"])

    def test_agenda_com_outra_confirmacao(self):
        """Uma confirmação simultânea não produz dois sinais de conclusão automática."""
        chave = self.executar(*self.args, "--automatico")["chave"]

        def concluir(*args, **kwargs):
            """Concluir a mesma entrega durante a verificação pelo agendador."""
            self.http["verificar_http"] = lambda *a, **kw: True
            self.assertTrue(self.executar("confirmar", "--chave", chave)["novo"])
            return True
        self.http["verificar_http"] = concluir
        self.assertEqual(self.executar("processar"), dict(estado="sem_pendencia"))
        self.assertEqual(self.executar("consultar")["recibo"]["execucao"], 12)

    def test_agenda_superada(self):
        """Troca de pendência não deixa confirmar a revisão antiga nem a sucessora."""
        chave = self.executar(*self.args, "--automatico")["chave"]

        def alterar(*args, **kwargs):
            """Registrar uma tentativa posterior durante o HTTPS."""
            self.executar(*self.args[:-1], "2", "--anterior", chave, "--automatico")
            return True
        self.http["verificar_http"] = alterar
        self.assertRaisesRegex(r.M.Recusa, "DIARIO_ALTERADO", self.executar, "processar")
        self.assertIsNone(self.executar("consultar", "--chave", chave)["recibo"])
        self.assertIsNone(self.executar("consultar")["recibo"])

    def test_agenda_com_entrada(self):
        """O uso da réplica anterior continua exigindo equivalência integral."""
        self.executar(*self.args, "--automatico")
        self.par.destino["/git/commits/" + PAI]["message"] = r.M.mensagem(
            self.par.cfg, NOVO, ARVORE, "a"*40)
        self.assertRaisesRegex(r.M.Recusa, "ORIGEM_DIVERGENTE", self.executar, "processar")
        self.assertEqual(self.executar("processar", "--entrada", str(self.par.entrada))["estado"], "confirmado")

    def test_pendente_falha_e_retomada(self):
        """Nenhuma confirmação da fila ou do histórico. Só duas leituras do run no sucesso."""
        a = self.executar(*self.args)
        chave = a["chave"]
        self.assertFalse(self.executar(*self.args)["novo"])
        self.assertEqual(self.leituras, [])
        with patch.dict(self.par.run, status="queued"):
            self.assertRaisesRegex(r.M.Recusa, "PUBLICACAO_PENDENTE", self.executar, "confirmar", "--chave", chave)
        self.assertIsNone(self.executar("consultar")["recibo"])
        self.leituras.clear()
        confirmado = self.executar("confirmar", "--chave", chave)
        self.assertTrue(confirmado["novo"])
        self.assertEqual(self.leituras.count(("D/O_P", "/actions/runs/12")), 2)
        self.assertFalse(self.executar("confirmar", "--chave", chave)["novo"])
        with patch.dict(self.par.run, run_attempt=2):
            self.assertRaises(ValueError, self.executar, "confirmar", "--chave", chave)
        historico = self.executar("consultar")
        self.assertEqual(historico["estado"], "historico")
        self.assertEqual(historico["recibo"], confirmado["recibo"])
        for segredo in ("ORIGIN_TOKEN", "MIRROR_READ_TOKEN"):
            self.assertNotIn(segredo, json.dumps(historico))

    def test_recusa_concorrencia(self):
        """Outra execução assume a ponta durante a consulta. O recibo anterior não avança."""
        anterior = self.executar(*self.args)["chave"]
        outra = self.args.copy()
        outra[8] = "13"
        self.assertRaises(r.M.Recusa, self.executar, *outra)

        def mudar(*args, **kwargs):
            self.executar(*outra, "--anterior", anterior)
            return True
        self.http["verificar_http"] = mudar
        self.assertRaisesRegex(r.M.Recusa, "DIARIO_ALTERADO", self.executar, "confirmar", "--chave", anterior)
        self.assertIsNone(self.executar("consultar", "--chave", anterior)["recibo"])
        self.assertIsNone(self.executar("consultar")["recibo"])
        self.assertRaises(r.M.Recusa, self.executar, *self.args, "--anterior", self.executar("consultar")["chave"])

    def test_nao_rebaixa_tentativa_nem_troca_arvore(self):
        """Uma tentativa anterior ou declaração inconsistente não pode substituir a atual."""
        a = self.executar(*self.args)["chave"]
        segunda = self.args[:-1] + ["2"]
        b = self.executar(*segunda, "--anterior", a)["chave"]
        self.assertRaises(r.M.Recusa, self.executar, "confirmar", "--chave", a)
        self.assertRaises(r.M.Recusa, self.executar, *self.args, "--anterior", b)
        segunda[6] = NOVO
        self.assertRaises(r.M.Recusa, self.executar, *segunda, "--anterior", b)
        self.assertEqual(self.executar("consultar")["chave"], b)
        self.assertEqual(self.leituras, [])

    def test_prova_nao_substituivel(self):
        """Preservar o recibo se a resposta da mesma tentativa mudar ou o HTTPS falhar."""
        chave = self.executar(*self.args)["chave"]
        prova = self.executar("confirmar", "--chave", chave)["recibo"]
        with patch.dict(self.par.job, name="mirror-deploy-1-90-" + self.par.indice):
            self.assertRaisesRegex(r.M.Recusa, "RECIBO_DIVERGENTE", self.executar, "confirmar", "--chave", chave)
        self.http["verificar_http"] = lambda *a, **kw: False
        self.assertRaisesRegex(r.M.Recusa, "HTTPS_DIVERGENTE", self.executar, "confirmar", "--chave", chave)
        self.assertEqual(self.executar("consultar")["recibo"], prova)

    def test_politica_e_ausencia(self):
        """Não criar estado na recuperação, nem usar credencial após mudança de política."""
        self.assertRaisesRegex(r.M.Recusa, "DIARIO_NO_CHECKOUT", r.executar,
                               ["--diario", str(Path.cwd().resolve()), *self.args])
        self.assertRaises(r.sqlite3.Error, self.executar, "consultar")
        self.assertFalse(list(self.par.entrada.glob("*.sqlite3")))
        chave = self.executar(*self.args)["chave"]
        with patch.object(r, "controle", return_value=(self.par.cfg, self.par.bruto + b" ")):
            self.assertRaises(ValueError, self.executar, "confirmar", "--chave", chave)
        self.assertEqual(self.leituras, [])


class Capacidade(unittest.TestCase):
    def test_contas_e_arredondamento(self):
        """Distinguir a soma de arredondamentos da duração corrida e da franquia cheia."""
        for jobs, minutos, meta, cota in [([339, 28], 3121, False, False),
                                         ([240, 60, 60], 2718, False, True),
                                         ([180, 60, 60], 2315, True, True)]:
            c = calcular(jobs, extras_percentual=30, outros_min=300, limites=True)
            self.assertEqual((c["tentativas"], c["extras"], c["minutos"]), (403, 93, minutos))
            self.assertEqual((c["dentro_da_reserva"], c["dentro_da_franquia"]), (meta, cota))
        self.assertEqual(c["minutos_por_job"], [3, 1, 1])
        self.assertEqual(c["saldo_min"], 685)
        self.assertEqual(c["margem_min"], 85)
        self.assertAlmostEqual(c["teto_min_por_tentativa"], 2100/403)
        self.assertEqual(calcular([1], sites=1, extras_percentual=30)["tentativas"], 41)
        self.assertRaises(ValueError, calcular, [1], extras=2, extras_percentual=10)
        self.assertRaises(ValueError, calcular, [1], extras_percentual=-1)

    def test_retencoes(self):
        """Conferir médias com dois prazos e volume avulso em quantidade absoluta."""
        c = calcular([1], artefato=[(2**20, 24), (2**20, 48)], avulso=[(2**20, 12, 62)],
                     outros_mib=3, extras_percentual=30, limites=True)
        self.assertEqual([i["media_mib"] for i in c["retencoes"]], [13, 26, 1])
        self.assertEqual(c["media_mib"], 43)
        self.assertAlmostEqual(c["teto_mib_24h"], (1638.4-4)/13)
        self.assertRaises(ValueError, calcular, [1], avulso=[(-1, 24, 3)])
        self.assertRaises(ValueError, calcular, [1], artefato=[(1000, 0)])

    def test_guarda_opcional(self):
        """Interromper o planejamento apenas quando solicitado e emitir o diagnóstico."""
        cli = [sys.executable, "-I", "-B", "tools/capacidade.py", "--jobs", "240", "60", "60",
               "--extras-percentual", "30", "--outros-min", "300", "--artefato", "100", "24"]
        for extra, codigo in [([], 0), (["--exigir-reserva"], 1)]:
            proc = subprocess.run(cli + extra, capture_output=True, timeout=15)
            self.assertEqual(proc.returncode, codigo)
            self.assertEqual(json.loads(proc.stdout)["margem_min"], -318)

    def test_cli_entre_processos(self):
        """Provar registro e recuperação entre processos com o motor original da v0.0.16."""
        raiz = Path(__file__).resolve().parent
        with TemporaryDirectory() as tmp:
            pasta = Path(tmp).resolve()
            origem = pasta / "origem"
            banco = pasta / "diario"
            banco.mkdir(mode=0o700)
            cfg = origem/r.M.CONFIG
            cfg.parent.mkdir(parents=True)
            cfg.write_text(json.dumps(dict(test_recibo.CFG, perfil="projeto", publicar=True, aguardar=False)))
            cli = [sys.executable, "-I", "-B", str(raiz/"tools/retomar_projeto.py"), "--diario", str(banco)]
            a = subprocess.check_output(cli+["registrar", "--origem", SHA, "--replica", PAI, "--arvore", ARVORE,
                                             "--execucao", "12", "--tentativa", "1"], cwd=origem, timeout=15)
            b = subprocess.check_output(cli+["consultar"], cwd=origem, timeout=15)
            self.assertEqual(json.loads(a)["chave"], json.loads(b)["chave"])
            c = subprocess.check_output(cli+["processar"], cwd=origem, timeout=15)
            self.assertEqual(json.loads(c), dict(estado="manual"))
            self.assertIsNone(json.loads(b)["recibo"])
