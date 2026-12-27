# GuinalzID/mirroring-from-free-to-paid · FT-002 · RCF.md · licença pendente
import hashlib
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from workflows.mirror import pacote, publicar

SHA = "1"*40
CFG = dict(origem="O/P", origem_id=1, destino="D/O_P", destino_id=2)


class Teste(unittest.TestCase):
    def test_lista(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path/"site").mkdir()
            (path/"site/index.html").write_bytes(b"teste")
            (path/"site/privado").write_bytes(b"privado")
            for nome, valor in [("index.html", b"teste"), ("../x.html", b"x"),
                                (".git/config", b""), ("index.html", b"outro")]:
                manifesto = {"index.html": hashlib.sha256(b"teste").hexdigest(),
                             nome: hashlib.sha256(valor).hexdigest()}
                (path/"mirror.json").write_text(json.dumps(manifesto))
                if valor == b"teste":
                    self.assertEqual(pacote(path), {"index.html": b"teste", ".nojekyll": b""})
                else:
                    self.assertRaises(ValueError, pacote, path)

    def executar(self, alterado=False, publico=False, repetir=False, falha=False):
        chamadas, refs = [], iter([SHA, "2"*40 if alterado else SHA])
        def fonte(p):
            if p:
                return {"object": {"sha": next(refs)}}
            return dict(full_name="O/P", private=True, id=1, fork=False, archived=False)
        def alvo(p, body=None, metodo=None):
            if not p:
                return dict(full_name="D/O_P", private=not publico, id=2, fork=False, archived=False)
            if p.startswith("/git/ref/"):
                return {"object": {"sha": "pai"}}
            if p.startswith("/git/commits/"):
                return {"tree": {"sha": "mesma" if repetir else "outra"}}
            if p == "/git/commits":
                self.assertEqual(body["parents"], ["pai"])
            if p == "/git/trees" and falha:
                raise TimeoutError()
            if metodo == "PATCH":
                self.assertFalse(body["force"])
                chamadas.append(p)
                return {"object": {"sha":body["sha"]}}
            return {"sha":"mesma"}
        try:
            publicar(fonte, alvo, CFG, SHA, {"index.html": b"teste"})
        finally:
            self.assertEqual(len(chamadas), int(not any([alterado, publico, repetir, falha])))

    def test_envio(self): self.executar()
    def test_idempotencia(self): self.executar(repetir=True)
    def test_corrida(self): self.assertRaises(ValueError, self.executar, alterado=True)
    def test_privacidade(self): self.assertRaises(ValueError, self.executar, publico=True)
    def test_rede(self): self.assertRaises(TimeoutError, self.executar, falha=True)
