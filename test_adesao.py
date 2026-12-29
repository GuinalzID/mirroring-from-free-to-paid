# GuinalzID/mirroring-from-free-to-paid · FT-032 · RCF.md
# SPDX-License-Identifier: MPL-2.0
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from io import BytesIO
import subprocess
import sys
import unittest

import adesao
import atualizar as a
import instalar as i
from montar import montar
from test_ciclo import CONFIG


class Adesao(unittest.TestCase):
    def test_distribuicao(self):
        pacote=montar("0.0.9")
        self.assertIn("mirror.py",a.pacote(pacote,"0.0.9",dict(size=len(pacote),sha256=a.digest(pacote))))
        with TemporaryDirectory() as d,ZipFile(BytesIO(pacote)) as z:
            raiz=Path(d).resolve()
            z.extractall(raiz)
            fonte=raiz/(i.PRODUTO+"-0.0.9")
            for pre in (False,True):
                c=deepcopy(CONFIG)
                c["hooks"]={}
                if pre:
                    c.update(pre_migracao=True,modo="pr",aprovacao=True)
                    c["origem"]["componentes"]=[]
                    c["destino"]["componentes"]=["mirror.py"]
                    c["hooks"]["testar"]=["/usr/bin/python3","-I","-B","@hooks/local.py"]
                par=raiz/str(pre)
                (par/".git").mkdir(parents=True)
                (raiz/"local.py").write_bytes(b"pass\n")
                politica=raiz/"politica.json"
                politica.write_bytes(a.serializar(c))
                cmd=[sys.executable,"-I","-B",str(fonte/"instalar.py"),str(par),"--supervisor",
                     "--politica",str(politica),"--hooks",str(raiz)]
                subprocess.check_output(cmd)
                self.assertFalse((par/".github").exists())
                subprocess.check_output(cmd+["--aplicar"])
                self.assertIn(b"0 arquivo",subprocess.check_output(cmd+["--aplicar"]))
                fluxo=(par/adesao.FLUXO).read_text(encoding="utf-8")
                self.assertNotIn("actions/checkout",fluxo)
                self.assertNotIn("@HASHES@",fluxo)
                self.assertEqual("secrets.ATUALIZAR_ORIGEM" in fluxo, not pre)
                self.assertIn("cancel-in-progress: false",fluxo)
                self.assertFalse((par/i.BASE/"mirror.py").exists())
                self.assertFalse((par/i.BASE/"destino.json").exists())
                (par/adesao.FLUXO).write_bytes(b"adaptado")
                r=subprocess.run(cmd+["--aplicar"],capture_output=True)
                self.assertNotEqual(r.returncode,0)
                self.assertEqual((par/adesao.FLUXO).read_bytes(),b"adaptado")
