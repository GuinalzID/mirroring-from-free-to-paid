# GuinalzID/mirroring-from-free-to-paid · FT-044 · RCF.md
# SPDX-License-Identifier: MPL-2.0
import ast
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
import unittest

from tools import readme
from workflows import mirror


class Guia(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texto = readme.GUIA.read_text(encoding="utf-8")

    def test_guia_atual_e_links(self):
        self.assertEqual(self.texto,readme.sincronizar(self.texto),
                         "Revise o README e rode python -I -B tools/readme.py --atualizar")
        readme.validar_links(self.texto)
        for link in ("#secao-inexistente","docs/ausente.md","../README.md"):
            with self.assertRaises(ValueError):
                readme.validar_links(f"[teste]({link})")
        for nome in ("ci","homologacao","release"):
            self.assertIn(f"workflows/{nome}.yml/badge.svg",self.texto)
            self.assertTrue((readme.RAIZ/f".github/workflows/{nome}.yml").is_file())
        self.assertIn("](LICENSE)",self.texto)

    def test_produto_exige_texto_visivel(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            pacote = raiz/"package.json"
            pacote.write_text('{"version":"0.0.1"}')
            (raiz/"LICENSE").write_text("exemplo")
            (raiz/"workflows").mkdir()
            arquivo = raiz/"workflows/envio.yml"
            arquivo.write_text("on: push\n")
            def gerar():
                return readme.sincronizar(self.texto,raiz)
            base = gerar()
            pacote.write_text('{"version":"0.0.2"}')
            (raiz/"test_exemplo.py").write_text("pass")
            self.assertEqual(base,gerar())
            arquivo.write_text("on: workflow_dispatch\n")
            atual = gerar()
            self.assertNotEqual(base,atual)
            for ruido in ("","\n\n","<!-- texto oculto -->","  **  "):
                with self.assertRaises(ValueError):
                    readme.validar_mudanca(base,atual+ruido)
            with self.assertRaises(ValueError):
                readme.validar_mudanca(base+"v0.0.1",atual+"v0.0.2")
            readme.validar_mudanca(base,atual+"\nAcione o envio manualmente.")
            arquivo.rename(raiz/"workflows/manual.yml")
            with self.assertRaises(ValueError):
                readme.validar_mudanca(atual,gerar())
            (raiz/"workflows/manual.yml").unlink()
            with self.assertRaises(ValueError):
                readme.validar_mudanca(base,gerar())

    def test_tabela_delimitada_e_repetivel(self):
        alterado = self.texto.replace(readme.tabela(),"antigo")
        self.assertEqual(readme.sincronizar(alterado),self.texto)
        for texto in (self.texto+readme.FIM,self.texto.replace(readme.INICIO,"")):
            self.assertRaises(ValueError,readme.sincronizar,texto)

    def test_cobertura(self):
        for heading in ("Como funciona","Quem executa o quê","Custos e limites","Gatilhos",
                        "Configuração","Proteção e recuperação","Manutenção da biblioteca"):
            self.assertIn("\n## "+heading+"\n",self.texto)
        graficos = re.findall(r"```mermaid\n(.*?)```",self.texto,re.S)
        for tipo in ("flowchart","sequenceDiagram"):
            grafico, = [g for g in graficos if g.startswith(tipo)]
            for termo in ("accTitle:","accDescr:","origem","destino"):
                self.assertIn(termo.lower(),grafico.lower())
        for caminho,funcao,variavel in (("workflows/mirror.py","configuracao","permitidos"),
                                         ("atualizar.py","validar","obrigatorias")):
            arvore = ast.parse((readme.RAIZ/caminho).read_text(encoding="utf-8"))
            func, = [n for n in arvore.body if isinstance(n,ast.FunctionDef) and n.name==funcao]
            campos, = [ast.literal_eval(n.value) for n in func.body if isinstance(n,ast.Assign)
                       and getattr(n.targets[0],"id",None)==variavel]
            for campo in campos:
                self.assertRegex(self.texto,rf"`{campo}(?:`|: )")
        instalador = (readme.RAIZ/"instalar.py").read_text(encoding="utf-8")
        for opcao in re.findall(r'add_argument\("(--[\w-]+)"',instalador):
            self.assertIn(opcao,self.texto)

    def test_primeiro_envio(self):
        json, = re.findall(r"```json\n(.*?)```",self.texto,re.S)
        config,destino = mirror.configuracao(json.encode())
        self.assertFalse(mirror.habilitada(config))
        self.assertEqual(destino,config["destino"])
        exemplo, = re.findall(r"```python\n(.*?)```",self.texto,re.S)
        with tempfile.TemporaryDirectory() as d:
            # Mesmo exemplo e instalador que o consumidor recebe, sem rede.
            raiz = Path(d).resolve()
            for lado in ("origem","destino"):
                (raiz/lado/".git").mkdir(parents=True)
            bloco, = [b for b in re.findall(r"```sh\n(.*?)```",self.texto,re.S) if "Simule as duas" in b]
            comandos = [shlex.split(l) for l in bloco.splitlines() if l.startswith("python ")]
            self.assertEqual(len(comandos),4)
            for cmd in comandos:
                self.assertEqual(cmd[:4],["python","-I","-B","instalar.py"])
                lado = Path(cmd[4]).name
                self.assertIn(lado,("origem","destino"))
                subprocess.run([sys.executable,"-I","-B",str(readme.RAIZ/"instalar.py"),
                                str(raiz/lado),*cmd[5:]],check=True,capture_output=True,timeout=15)
                self.assertEqual((raiz/lado/mirror.BASE/"mirror.py").exists(),"--aplicar" in cmd)
            subprocess.run([sys.executable,"-I","-B","-c",exemplo],cwd=raiz/"origem",
                           check=True,capture_output=True,timeout=15)
            arquivos = mirror.pacote(raiz/"origem"/mirror.BASE/"entrada",config["perfil"])
            self.assertIn(b"Publicado",arquivos["index.html"])
