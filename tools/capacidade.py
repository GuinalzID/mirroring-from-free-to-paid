# GuinalzID · https://github.com/GuinalzID/mirroring-from-free-to-paid · RCF.md · FT-052
# SPDX-License-Identifier: MPL-2.0
"""Projeção local por conta para jobs Linux padrão. Sem API, escrita ou ativação."""
import argparse
import json
from decimal import Decimal, InvalidOperation


def calcular(jobs, sites=10, entregas=31, extras=0, outros_min=0, outros_mib=0,
             mib=0, horas=24, dias=31, minutos=3000, armazenamento=2048, reserva=20,
             extras_percentual=None, limites=False, artefato=None, avulso=None):
    """Projetar tentativas iguais e ocupação média. Outras cargas incluem tentativas parciais."""
    if (not jobs or min(jobs) < 0 or min(sites, dias, minutos, armazenamento) <= 0
            or min(entregas, extras, outros_min, outros_mib, mib, horas, reserva) < 0
            or reserva >= 100 or mib and not horas):
        raise ValueError("Parâmetros inválidos")
    base = sites * entregas
    if extras_percentual is not None:
        if extras or type(extras_percentual) is not int or extras_percentual < 0:
            raise ValueError("Escolha extras absolutos ou percentual inteiro não negativo")
        # Arredondar uma vez por proprietário, inclusive quando há uma fração de tentativa.
        extras = (base * extras_percentual + 99) // 100
    tentativas = base + extras
    por_job = [(s + 59) // 60 for s in jobs]
    por_tentativa = sum(por_job)
    total = tentativas * por_tentativa + outros_min
    # Cada item soma bytes-hora antes de converter para MiB médios do ciclo.
    if artefato and (mib or horas != 24):
        raise ValueError("Use --horas somente com --mib. Para --artefato informe o prazo de cada item")
    cargas = [(b, h, tentativas) for b, h in (artefato or [])] + list(avulso or [])
    if any(min(b, h, n) < 0 or not h for b, h, n in cargas):
        raise ValueError("Tamanhos e quantidades não negativos, retenção positiva")
    unidade = 2**20
    ciclo = dias * 24 * unidade
    repetidos = Decimal(mib) * horas * unidade + sum(b * h for b, h in (artefato or []))
    avulsos = sum(b * h * n for b, h, n in (avulso or []))
    outras_cargas = Decimal(outros_mib) + Decimal(avulsos) / ciclo
    media = (repetidos * tentativas + avulsos) / ciclo + Decimal(outros_mib)
    fator = Decimal(100 - reserva) / 100
    meta_min = minutos * fator
    meta_mib = armazenamento * fator
    resultado = dict(tentativas=tentativas, minutos_por_tentativa=por_tentativa, minutos=total,
                     media_mib=float(media), margem_min=float(meta_min - total),
                     margem_mib=float(meta_mib - media),
                     dentro_da_reserva=total <= meta_min and media <= meta_mib)
    if limites:
        tetos = ((meta_min - outros_min) / tentativas, (meta_mib - outras_cargas) * dias / tentativas
                 ) if tentativas else None
        retencoes = [dict(bytes=b, horas=h, quantidade=n, media_mib=b * h * n / ciclo)
                     for b, h, n in cargas]
        resultado.update(minutos_por_job=por_job, retencoes=retencoes, extras=extras,
                         dentro_da_franquia=total <= minutos and media <= armazenamento,
                         saldo_min=minutos - total, saldo_mib=float(armazenamento - media),
                         teto_min_por_tentativa=float(tetos[0]) if tetos else None,
                         teto_mib_24h=float(tetos[1]) if tetos else None)
    return resultado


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
    for nome, padrao in (("sites", 10), ("entregas", 31), ("outros-min", 0),
                         ("dias", 31), ("minutos", 3000),
                         ("armazenamento", 2048), ("reserva", 20)):
        cli.add_argument("--" + nome, type=int, default=padrao)
    cli.add_argument("--horas", type=int, help="retenção comum somente com --mib, padrão 24")
    repeticoes = cli.add_mutually_exclusive_group()
    repeticoes.add_argument("--extras", type=int, default=0)
    repeticoes.add_argument("--extras-percentual", type=int, help="percentual inteiro sobre a conta inteira")
    cli.add_argument("--limites", action="store_true", help="mostrar também franquia integral e tetos com reserva")
    cli.add_argument("--exigir-reserva", action="store_true", help="sair com código 1 se a projeção violar a meta")
    volumes = cli.add_mutually_exclusive_group(required=True)
    volumes.add_argument("--mib", type=tamanho, default=0, help="artefatos por tentativa com retenção comum")
    volumes.add_argument("--artefato", type=int, nargs=2, action="append", metavar=("BYTES", "HORAS"),
                         help="por tentativa, repetível")
    cli.add_argument("--avulso", type=int, nargs=3, action="append", metavar=("BYTES", "HORAS", "QUANTIDADE"),
                     help="quantidade total na conta, repetível")
    cli.add_argument("--outros-mib", type=tamanho, default=0)
    try:
        opcoes = vars(cli.parse_args())
        if opcoes["horas"] is None:
            opcoes.pop("horas")
        elif opcoes["artefato"]:
            cli.error("--horas exige --mib")
        exigir = opcoes.pop("exigir_reserva")
        resultado = calcular(**opcoes)
        print(json.dumps(resultado, allow_nan=False))
        if exigir and not resultado["dentro_da_reserva"]:
            sys.exit(1)
    except (ValueError, ArithmeticError) as erro:
        cli.error(str(erro))
