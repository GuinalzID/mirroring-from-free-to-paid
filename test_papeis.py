# GuinalzID/mirroring-from-free-to-paid · FT-008 · RCF.md
# SPDX-License-Identifier: MPL-2.0
"""Exercitar os dois papéis com a mesma política e sem credenciais reais."""
import base64
from contextlib import chdir
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from test_mirror import CFG, SHA, revisao, arvore, ARVORE, SELECAO
from workflows import mirror as m


class Papeis(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(chdir(tmp.name))
        self.repo = dict(full_name=CFG["destino"], id=2, private=True, default_branch="main",
                         archived=False, fork=False)
        self.evento = dict(repository=self.repo.copy(), inputs=dict(revisao=SHA, branch="gh-pages"))
        self.fluxo = CFG["destino"] + "/.github/workflows/guinalzid-mirroring-from-free-to-paid-publish.yml@refs/heads/main"
        self.env = dict(GITHUB_REPOSITORY=CFG["destino"], GITHUB_REPOSITORY_ID="2", GITHUB_SHA="a"*40,
                        GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_TOKEN="local", GITHUB_EVENT_PATH="evento",
                        GITHUB_REF="refs/heads/main", GITHUB_WORKFLOW_REF=self.fluxo)
        self.config = CFG.copy()
        self.refs = {"main": "a"*40, "gh-pages": SHA, "mirror-project": SHA}
        self.chamadas = []

    def api(self, caminho):
        self.chamadas.append(caminho)
        if caminho == "/contents/" + m.CONFIG + "?ref=" + SHA:
            dados = base64.encodebytes(json.dumps(self.config).encode()).decode()
            return dict(path=m.CONFIG, type="file", encoding="base64", content=dados)
        if caminho == "/git/commits/" + SHA:
            return revisao(self.config, SHA)
        if caminho == "/git/trees/" + ARVORE + "?recursive=1":
            return arvore(ARVORE, SELECAO | {m.CONFIG: json.dumps(self.config).encode()})
        if caminho == "":
            return self.repo
        if caminho == "/pages":
            return {"build_type": "workflow"}
        if caminho.startswith("/git/ref/heads/"):
            return {"object": {"sha": self.refs[caminho.split("/")[-1]]}}
        self.fail(caminho)

    def executar(self):
        Path("evento").write_text(json.dumps(self.evento))
        with patch.object(m, "canal", return_value=self.api) as canal:
            m.executar(self.env)
            canal.assert_called_once_with(CFG["destino"], "local")

    def test_destino_sem_token_do_par(self):
        self.executar()
        self.assertIn("/pages", self.chamadas)
        self.assertIn("/git/ref/heads/gh-pages", self.chamadas)

    def test_projeto_sem_pages(self):
        self.config.update(perfil="projeto", publicar=True)
        self.evento["inputs"]["branch"] = "mirror-project"
        self.assertRaises(ValueError, self.executar)
        self.env["GITHUB_WORKFLOW_REF"] = self.fluxo.replace("guinalzid-mirroring-from-free-to-paid-publish.yml", "guinalzid-mirroring-from-free-to-paid-publish-project.yml")
        self.executar()
        self.assertNotIn("/pages", self.chamadas)

    def test_push_destino_nao_envia(self):
        Path(m.CONFIG).parent.mkdir(parents=True)
        Path(m.CONFIG).write_text(json.dumps(CFG))
        Path("evento").write_text(json.dumps(self.evento))
        self.env["GITHUB_EVENT_NAME"] = "push"
        with patch.object(m, "canal") as canal:
            m.executar(self.env)
            canal.assert_not_called()

    def test_identidade_privada_e_pontas(self):
        for alvo, chave, valor in (
            (self.env, "GITHUB_REPOSITORY_ID", "1"), (self.env, "GITHUB_REPOSITORY", "X/Y"),
            (self.env, "GITHUB_REF", "refs/tags/main"), (self.env, "GITHUB_WORKFLOW_REF", "outro"),
            (self.repo, "private", False), (self.repo, "fork", True), (self.repo, "archived", True),
            (self.repo, "id", 3), (self.evento["repository"], "private", False),
            (self.evento["inputs"], "branch", "outra"), (self.evento["inputs"], "revisao", "../dev"),
            (self.config, "destino_id", 3), (self.config, "destino", "Outro/O_P"),
            (self.refs, "main", "b"*40), (self.refs, "gh-pages", "b"*40),
        ):
            with self.subTest(chave=chave, valor=valor), patch.dict(alvo, {chave: valor}):
                self.assertRaises(ValueError, self.executar)

    def test_publicacao_desligada(self):
        for opcoes in (dict(publicar=False), dict(perfil="artefatos"), dict(perfil="projeto")):
            with patch.dict(self.config, opcoes):
                self.assertRaises(ValueError, self.executar)

    def test_configuracao_recusa_ambiguidade_e_segredo(self):
        for opcoes in (dict(origem_id=True), dict(destino_id=1), dict(destino="o/p"),
                       dict(token="nao-transportar"), dict(origem="O/ghp_"+"x"*40)):
            self.assertRaises(ValueError, m.configuracao, json.dumps(CFG | opcoes).encode())
        self.assertRaises(ValueError, m.configuracao, b'{"origem":"O/P","origem":"O/P"}')
        self.assertEqual(m.configuracao(json.dumps(dict(CFG, destino=None)).encode())[1], "Publicados/O_P")

    def test_terceiro_privado_e_despacho_na_origem(self):
        for nome, ident in (("X/Y", 3), ("O/P", 1)):
            self.evento["repository"].update(full_name=nome, id=ident)
            self.env.update(GITHUB_REPOSITORY=nome, GITHUB_REPOSITORY_ID=str(ident))
            self.assertRaises(ValueError, self.executar)
        self.assertFalse(any(p.startswith("/git/") for p in self.chamadas))

    def test_modelo_separa_controle_antes_do_upload(self):
        modelo = (Path(__file__).parent / "workflows/publish.yml").read_text(encoding="utf-8")
        self.assertNotIn("vars.MIRROR_BRANCH", modelo)
        self.assertNotIn("MIRROR_TOKEN", modelo)
        self.assertEqual(modelo.count("python3 -I controle/.github/guinalzid/mirroring-from-free-to-paid/mirror.py"), 3)
        self.assertLess(modelo.index("MIRROR_PREPARAR_PAGES"), modelo.index("actions/upload-pages-artifact"))
