# GuinalzID/mirroring-from-free-to-paid · FT-012 · RCF.md
# SPDX-License-Identifier: MPL-2.0
"""Ensaios de falha sem credenciais, rede ou acesso a repositórios de produção."""
from itertools import repeat
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import instalar
from workflows import mirror as m
from test_mirror import CFG, SHA, PAI, ARVORE, SELECAO, dados_git, arvore, revisao
from test_promocao import par


class Preservacao(unittest.TestCase):
    def setUp(self):
        self.origem, self.destino = par()
        self.normal = self.destino.side_effect
        self.commit = revisao()
        self.itens = arvore(ARVORE, SELECAO | {"anterior.txt": b"preservar"})
        self.escritas = []
        self.lote = Mock(return_value=SHA)
        self.pontas = repeat(PAI)
        self.destino.side_effect = self.api

    def api(self, path, body=None, metodo=None):
        if body:
            self.escritas.append(path)
        if path.startswith("/git/ref/"):
            return {"object": {"sha": next(self.pontas)}}
        if path.startswith("/git/commits/"):
            return self.commit
        if path.startswith("/git/trees/"):
            return self.itens
        if path:
            return dados_git(path, body)
        return self.normal(path)

    def recusar(self, **config):
        for politica in ("padrao", "volume"):
            with self.subTest(politica=politica):
                self.assertRaises(m.Recusa, m.publicar, self.origem, self.destino,
                                  dict(CFG, politica=politica, **config), SHA, SELECAO, self.lote)
                self.assertEqual(self.escritas, [])
                self.lote.assert_not_called()

    def test_branch_alheia_e_commit_manual(self):
        self.commit["message"] = "alteração manual"
        self.recusar(remocoes=["anterior.txt"])
        self.commit["parents"] = []
        self.recusar(remocoes=["anterior.txt"])

    def test_vinculo_da_revisao(self):
        for mudanca in (dict(destino_id=4), dict(origem_id=5), dict(branch_destino="outra"),
                        dict(perfil="artefatos")):
            self.commit = revisao(CFG | mudanca)
            self.recusar(remocoes=["anterior.txt"])
        self.commit = revisao()
        self.commit["parents"][0]["sha"] = "f"*40
        self.recusar(remocoes=["anterior.txt"])

    def test_inventario_truncado_ou_link(self):
        self.itens["truncated"] = True
        self.recusar()
        self.itens["truncated"] = False
        self.itens["tree"][0]["mode"] = "120000"
        self.recusar(remocoes=["anterior.txt"])

    def test_remocoes_exatas_sem_curingas(self):
        self.recusar()
        self.recusar(remocoes=["Anterior.txt"])
        for valor in ("*", ["*"], ["../x"], ["a", "a"], [".github/x"], ["/a"], ["a/b/"]):
            self.assertRaises(m.Recusa, m.configuracao, json.dumps(dict(CFG, remocoes=valor)).encode())
        cfg = dict(CFG, remocoes=["anterior.txt"], politica="volume")
        with patch.object(m, "usar_lote", return_value=True):
            self.assertEqual(m.publicar(self.origem, self.destino, cfg, SHA, SELECAO, self.lote), SHA)
        self.lote.assert_called_once()

    def test_pages_automatico_recusado_em_todos_os_perfis(self):
        def legado(path):
            if not path:
                return dict(self.normal(path), has_pages=True)
            if path == "/pages":
                return {"build_type": "legacy"}
            self.fail(path)
        for perfil in ("pages", "projeto", "artefatos"):
            with self.assertRaisesRegex(m.Recusa, "PAGES_AUTOMATICO"):
                m.publicar(self.origem, legado, dict(CFG, perfil=perfil), SHA, SELECAO, self.lote)
        self.lote.assert_not_called()

    def test_reserva_principais(self):
        for branch in ("main", "master", "dev", "MAIN"):
            self.assertRaises(m.Recusa, m.branches, dict(CFG, branch_destino=branch))

    def test_troca_de_ponta_nao_atualiza_ref(self):
        self.pontas = iter([PAI, "e"*40])
        self.itens = arvore(ARVORE, SELECAO)
        self.commit = revisao(gerenciada=False)
        def corrida(path, *args):
            if path.startswith("/git/trees/" + self.commit["tree"]["sha"]):
                return arvore(self.commit["tree"]["sha"], {})
            return self.api(path, *args)
        self.destino.side_effect = corrida
        with self.assertRaisesRegex(m.Recusa, "PONTA_ALTERADA"):
            m.publicar(self.origem, self.destino, CFG, SHA, SELECAO, self.lote)
        self.assertIn("/git/commits", self.escritas)
        self.assertNotIn("/git/refs/heads/gh-pages", self.escritas)
        self.lote.assert_not_called()

    def test_blob_divergente_nao_avanca(self):
        def corromper(path, *args):
            if path == "/git/blobs":
                return {"sha": "d"*40}
            return self.api(path, *args)
        self.destino.side_effect = corromper
        with self.assertRaisesRegex(m.Recusa, "BLOB_DIVERGENTE"):
            m.publicar(self.origem, self.destino, dict(CFG, remocoes=["anterior.txt"]), SHA,
                       SELECAO | {"novo.png": b"\xff"}, self.lote)
        self.assertFalse(self.escritas)
        self.lote.assert_not_called()

    def test_git_real_preserva_historico_e_restaura(self):
        with TemporaryDirectory() as tmp:
            def git(*args):
                return subprocess.check_output(["git", *args], cwd=tmp, timeout=15).decode().strip()

            git("init", "-q", "-b", "gh-pages")
            git("-c", "user.name=CI", "-c", "user.email=ci@example.org", "commit", "-qm", "base", "--allow-empty")
            git("switch", "-qc", "controle")

            def local(path):
                if path.startswith("/git/commits/"):
                    commit = path.split("/")[-1]
                    pais = git("show", "-s", "--format=%P", commit).split()
                    return dict(sha=commit, parents=[{"sha": p} for p in pais],
                                tree={"sha": git("rev-parse", commit+"^{tree}")},
                                message=git("show", "-s", "--format=%B", commit))
                if path.startswith("/git/trees/"):
                    tree = path.split("/")[-1].split("?")[0]
                    itens = []
                    for linha in git("ls-tree", "-r", tree).splitlines():
                        modo, tipo, oid, nome = linha.split()
                        itens.append(dict(mode=modo, type=tipo, sha=oid, path=nome))
                    return dict(sha=tree, tree=itens, truncated=False)
                if path.startswith("/git/ref/"):
                    return {"object": {"sha": git("rev-parse", "gh-pages")}}
                return self.normal(path)

            def enviar(arquivos, cfg):
                def lote(*args):
                    return m.via_git(Path(tmp).as_uri(), None, *args, config=cfg)
                pacote = arquivos | {m.CONFIG: json.dumps(cfg).encode()}
                with patch.object(m, "usar_lote", return_value=True):
                    return m.publicar(self.origem, local, cfg, SHA, pacote, lote)

            cfg = dict(CFG, politica="volume")
            volta = dict(cfg, remocoes=["so-b.txt"])
            a = enviar(SELECAO, volta)
            b = enviar(SELECAO | {"so-b.txt": b"preservar"}, cfg)
            self.assertRaises(m.Recusa, enviar, SELECAO, cfg)
            self.assertEqual(git("rev-parse", "gh-pages"), b)
            c = enviar(SELECAO, volta)
            self.assertEqual(git("rev-parse", c+"^"), b)
            self.assertEqual(git("rev-parse", b+"^"), a)
            self.assertEqual(git("show", b+":so-b.txt"), "preservar")
            self.assertEqual(git("rev-parse", c+"^{tree}"), git("rev-parse", a+"^{tree}"))
            self.assertEqual(enviar(SELECAO, volta), c)


class Gravacao(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.raiz = Path(temp.name).resolve()
        (self.raiz/".git").mkdir()
        self.motor = self.raiz/instalar.BASE/"mirror.py"

    def aplicar(self):
        return instalar.instalar(self.raiz, envio=True, aplicar=True)

    def test_disco_indisponivel_e_retomada(self):
        with patch.object(instalar.os, "fsync", side_effect=OSError("sem espaço")):
            self.assertRaises(OSError, self.aplicar)
        self.assertFalse(self.motor.exists())
        self.assertEqual(list(self.motor.parent.iterdir()), [])
        self.assertEqual(len(self.aplicar()), 3)
        self.assertFalse(self.aplicar())

    def test_colisao_durante_gravacao(self):
        link = instalar.os.link
        def concorrente(tmp, alvo):
            alvo.write_bytes(b"consumidor")
            link(tmp, alvo)
        with patch.object(instalar.os, "link", side_effect=concorrente):
            self.assertRaises(FileExistsError, self.aplicar)
        self.assertEqual(self.motor.read_bytes(), b"consumidor")
        self.assertRaises(ValueError, self.aplicar)
        self.assertEqual(self.motor.read_bytes(), b"consumidor")
