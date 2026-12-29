# GuinalzID/mirroring-from-free-to-paid · FT-038 · RCF.md
# SPDX-License-Identifier: MPL-2.0
from io import BytesIO
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import adesao
import atualizar as a
import consulta
from montar import montar
from test_ciclo import CONFIG


class Publica(unittest.TestCase):
    def setUp(self):
        self.c = dict(CONFIG,fonte=a.OFICIAL,hooks={})
        self.info = dict(id=a.OFICIAL["id"], full_name=a.OFICIAL["repo"], archived=False,
                         fork=False,private=False)
        self.r = dict(tag_name="v0.0.11",draft=False,prerelease=False)

    def test_leitura_anonima(self):
        with patch.dict(os.environ,{"ATUALIZAR_DESTINO":"restrito"},clear=True), \
             patch.object(a,"urlopen") as url, patch.object(a.subprocess,"run") as gh:
            url.return_value.__enter__.return_value.read.return_value = b"{}"
            self.assertEqual(a.Github(self.c).api("fonte","/releases/latest"),{})
            pedido = url.call_args.args[0]
            self.assertFalse(pedido.has_header("Authorization"))
            self.assertTrue(pedido.full_url.startswith("https://api.github.com/repos/"+a.OFICIAL["repo"]+"/"))
            gh.assert_not_called()
            url.side_effect = a.URLError("falha")
            with self.assertRaisesRegex(a.Bloqueio,"API_FONTE_LEITURA"):
                a.Github(self.c).releases()
            gh.assert_not_called()

    def test_sessao_local_somente_por_opcao_explicita(self):
        with patch.object(a,"urlopen") as url, patch.object(a.subprocess,"run") as gh:
            gh.return_value=subprocess.CompletedProcess([],0,b"{}",b"")
            self.assertEqual(a.Github(self.c,diagnostico=True).api("fonte","/releases/latest"),{})
            url.assert_not_called()
            self.assertNotIn("GH_TOKEN",gh.call_args.kwargs["env"])
            self.assertIn("repos/"+a.OFICIAL["repo"]+"/releases/latest",gh.call_args.args[0])

    def test_oficial_sem_pat_no_actions(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"p.json"
            for c,oficial in ((self.c,True),(dict(CONFIG,hooks={}),False)):
                p.write_bytes(a.serializar(c))
                fluxo = adesao.montar(p,None,Path.cwd())[adesao.FLUXO].decode()
                self.assertNotIn("@FONTE@",fluxo)
                self.assertEqual(fluxo.count("ATUALIZAR_FONTE: $"+"{{ github.token }}"),2 if oficial else 0)
                self.assertEqual("secrets.ATUALIZAR_FONTE" in fluxo,not oficial)
                self.assertIn("secrets.ATUALIZAR_DESTINO",fluxo)
                self.assertIn("secrets.ATUALIZAR_ORIGEM",fluxo)

    def test_latest_sem_catalogo(self):
        api = a.Github(self.c)
        with patch.object(api,"api",side_effect=[self.r,self.info]) as get:
            self.assertEqual(api.releases(),["0.0.11"])
            self.assertIs(api.catalogo["0.0.11"],self.r)
            self.assertEqual([c.args[1] for c in get.call_args_list],["/releases/latest",""])
        for falha in (dict(draft=True),dict(prerelease=True),dict(tag_name="dev")):
            with patch.object(api,"api",side_effect=[self.r|falha,self.info]), self.assertRaises(a.Bloqueio):
                api.releases()

    def test_filtros(self):
        api = a.Github(self.c | {"fixar":"0.0.10"})
        with patch.object(api,"api",side_effect=[self.info,[self.r,self.r|{"tag_name":"v0.0.10"}]]):
            self.assertEqual(a.escolher(api.releases(),api.c,"0.0.9"),"0.0.10")

    def test_falha_fechada(self):
        api = a.Github(self.c)
        self.assertEqual(a.OFICIAL,consulta.OFICIAL)
        for adulterado in (dict(private=True),dict(id=42),dict(fork=True),dict(archived=True)):
            with patch.object(api,"api",return_value=self.info|adulterado), self.assertRaises(a.Bloqueio):
                api.identidade("fonte")
            with self.assertRaises(ValueError):
                consulta.identidade(a.OFICIAL,self.info|adulterado,False)
        with self.assertRaises(a.Bloqueio):
            a.validar(self.c|{"fonte":a.OFICIAL|{"id":42}})
        with self.assertRaisesRegex(a.Bloqueio,"SOMENTE_LEITURA"):
            api.api("fonte","/git/refs",{})
        with patch.dict(os.environ,{},clear=True),self.assertRaisesRegex(a.Bloqueio,"CREDENCIAL_FONTE"):
            a.Github(CONFIG).releases()

    def test_licenca_e_consumidores_anteriores(self):
        dados = montar("0.0.11")
        with ZipFile(BytesIO(dados)) as z:
            self.assertEqual(z.comment,Path("LICENSE").read_text(encoding="utf-8").encode())
            self.assertEqual(len(z.namelist()),12)
        script = """import sys
sys.path.insert(0,sys.argv[1])
import atualizar as a
b=sys.stdin.buffer.read()
assert len(a.pacote(b,"0.0.11",dict(size=len(b),sha256=a.digest(b))))==6"""
        for v in ("0.0.9","0.0.10"):
            with tempfile.TemporaryDirectory() as d, ZipFile(next(Path("dist/releases/v"+v).glob("*.zip"))) as z:
                # Apenas as versões oficiais já versionadas pelo mantenedor.
                z.extractall(d)
                subprocess.run([sys.executable,"-I","-B","-c",script,str(Path(d)/(a.instalar.PRODUTO+"-"+v))],
                               input=dados,check=True)
