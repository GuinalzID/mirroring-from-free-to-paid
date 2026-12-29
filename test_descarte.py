# GuinalzID/mirroring-from-free-to-paid · FT-061 · RCF.md
# SPDX-License-Identifier: MPL-2.0
"""Exercitar o passo isolado sem acesso ao GitHub."""
import json
import os
from pathlib import Path
import subprocess
from textwrap import dedent
import unittest
from unittest.mock import patch

import homologacao as ensaio


class Descarte(unittest.TestCase):
    def setUp(self):
        fluxo = (Path(__file__).parent / ".github/workflows/homologacao.yml").read_text(encoding="utf-8")
        leitura, limpeza = fluxo.split("  descartar:\n")
        self.assertNotIn("actions: write", leitura)
        self.assertIn("retention-days: 1", leitura)
        self.assertIn("needs: [gerar, verificar]", limpeza)
        self.assertIn("always()", limpeza)
        self.assertNotIn("uses:", limpeza)
        self.assertNotIn("contents:", limpeza)
        self.assertEqual(limpeza.count("actions: write"), 1)
        self.codigo = compile(dedent(limpeza.split("run: |\n")[1]), "homologacao.yml", "exec")
        env = dict(VOLUME="42", TENTATIVA="1", DIGEST="b"*64, GITHUB_RUN_ID="125",
                   GITHUB_REPOSITORY="O/R", GITHUB_REPOSITORY_ID="17", GITHUB_SHA="a"*40)
        self.enterContext(patch.dict(os.environ, env, clear=True))
        self.run_info = dict(id=125, repository_id=17, head_sha="a"*40, head_branch="main")
        self.item = dict(id=42, name="volume-125-1", digest="sha256:"+"b"*64, workflow_run=self.run_info)
        self.ler = self.enterContext(patch.object(subprocess, "check_output",
                                                  side_effect=lambda *a, **kw: json.dumps(self.item)))
        self.apagar = self.enterContext(patch.object(subprocess, "run"))

    def executar(self):
        exec(self.codigo, {})

    def test_exclusao_exata(self):
        with patch("builtins.print"):
            self.executar()
        rota = "repos/O/R/actions/artifacts/42"
        self.ler.assert_called_once_with(["gh", "api", rota], timeout=30)
        self.apagar.assert_called_once_with(["gh", "api", "--method", "DELETE", rota], check=True, timeout=30)

    def test_identidade_divergente(self):
        for obj, campos in [(self.item, dict(id=41, name="volume-125-2", digest="sha256:"+"c"*64)),
                            (self.run_info, dict(id=126, repository_id=18, head_sha="d"*40, head_branch="dev"))]:
            for chave, valor in campos.items():
                with self.subTest(chave=chave), patch.dict(obj, {chave: valor}):
                    self.assertRaises(SystemExit, self.executar)
        self.apagar.assert_not_called()

    def test_dados_invalidos_e_api_indisponivel(self):
        for campo in ("VOLUME", "TENTATIVA", "DIGEST"):
            with patch.dict(os.environ, {campo: "../outro"}):
                self.assertRaises(SystemExit, self.executar)
        self.ler.assert_not_called()
        self.ler.side_effect = subprocess.TimeoutExpired("gh", 30)
        self.assertRaises(subprocess.TimeoutExpired, self.executar)
        self.apagar.assert_not_called()


class Identidade(unittest.TestCase):
    def setUp(self):
        oficial = ensaio.OFICIAL
        self.env = dict(GITHUB_REPOSITORY=oficial["repo"], GITHUB_REPOSITORY_ID=str(oficial["id"]),
                        GITHUB_EVENT_NAME="push", GITHUB_REF="refs/heads/main", GITHUB_SHA="a"*40,
                        ORIGIN_TOKEN="leitura", MIRROR_ARTIFACT="42", MIRROR_DIGEST="b"*64)
        self.repo = dict(id=oficial["id"], full_name=oficial["repo"], private=False, visibility="public",
                         fork=False, archived=False, default_branch="main")
        dados = {"": self.repo, "/git/ref/heads/main": {"object": {"sha": self.env["GITHUB_SHA"]}}}
        self.canal = self.enterContext(patch.object(ensaio.mirror, "canal", return_value=dados.__getitem__))
        self.entrada = self.enterContext(patch.object(ensaio.mirror, "entrada_build"))
        self.lote = self.enterContext(patch.object(ensaio, "conferir_lote"))

    def test_somente_fonte_oficial(self):
        with patch.dict(os.environ, self.env, clear=True), patch("builtins.print"):
            ensaio.validar_execucao()
            self.assertNotIn("ORIGIN_TOKEN", os.environ)
        self.lote.assert_called_once_with(self.entrada.return_value, self.env["GITHUB_SHA"])

    def test_recusa_identidade_alheia(self):
        for k, v in dict(GITHUB_REPOSITORY="O/R", GITHUB_REPOSITORY_ID="99", GITHUB_EVENT_NAME="pull_request",
                         GITHUB_REF="refs/heads/dev").items():
            with self.subTest(k=k), patch.dict(os.environ, self.env | {k: v}, clear=True):
                self.assertRaises(ValueError, ensaio.validar_execucao)
        self.canal.assert_not_called()
        for k, v in dict(id=99, full_name="O/R", private=True, visibility="internal", fork=True,
                         archived=True, default_branch="dev").items():
            with self.subTest(k=k), patch.dict(os.environ, self.env, clear=True), patch.dict(self.repo, {k:v}):
                self.assertRaises(ValueError, ensaio.validar_execucao)
        self.entrada.assert_not_called()
        self.lote.assert_not_called()
