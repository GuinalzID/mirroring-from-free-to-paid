# GuinalzID · https://github.com/GuinalzID/mirroring-from-free-to-paid · RCF.md · FT-052
# SPDX-License-Identifier: MPL-2.0
"""Projeção local por conta para jobs Linux padrão. Sem API, escrita ou ativação."""
import argparse
import json
from decimal import Decimal, InvalidOperation


def calcular(jobs, sites=10, entregas=31, extras=0, outros_min=0, outros_mib=0,
             mib=0, horas=24, dias=31, minutos=3000, armazenamento=2048, reserva=20):
    """Projetar tentativas iguais e ocupação média. Outras cargas incluem tentativas parciais."""
    if (not jobs or min(jobs) < 0 or min(sites, dias, minutos, armazenamento) <= 0
            or min(entregas, extras, outros_min, outros_mib, mib, horas, reserva) < 0
            or reserva >= 100 or mib and not horas):
        raise ValueError("Parâmetros inválidos")
    tentativas = sites * entregas + extras
    por_tentativa = sum((s + 59) // 60 for s in jobs)
    total = tentativas * por_tentativa + outros_min
    media = Decimal(tentativas) * mib * horas / (dias * 24) + outros_mib
    fator = Decimal(100 - reserva) / 100
    return dict(tentativas=tentativas, minutos_por_tentativa=por_tentativa, minutos=total,
                media_mib=float(media), margem_min=float(minutos * fator - total),
                margem_mib=float(armazenamento * fator - media),
                dentro_da_reserva=total <= minutos * fator and media <= armazenamento * fator)


def tamanho(valor):
    """Recusar infinitos e NaN antes de calcular o saldo de armazenamento."""
    try:
        n = Decimal(valor)
    except InvalidOperation:
        raise argparse.ArgumentTypeError("Informe MiB em decimal") from None
    if not n.is_finite():
        raise argparse.ArgumentTypeError("Tamanho inválido")
    return n


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--jobs", type=int, nargs="+", required=True, help="segundos por job de uma tentativa")
    for nome, padrao in (("sites", 10), ("entregas", 31), ("extras", 0), ("outros-min", 0),
                         ("horas", 24), ("dias", 31), ("minutos", 3000),
                         ("armazenamento", 2048), ("reserva", 20)):
        cli.add_argument("--" + nome, type=int, default=padrao)
    cli.add_argument("--mib", type=tamanho, required=True, help="artefatos por tentativa")
    cli.add_argument("--outros-mib", type=tamanho, default=0)
    try:
        print(json.dumps(calcular(**vars(cli.parse_args())), allow_nan=False))
    except (ValueError, ArithmeticError) as erro:
        cli.error(str(erro))
