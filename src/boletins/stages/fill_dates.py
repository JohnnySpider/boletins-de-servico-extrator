import csv
import json
import re
from pathlib import Path


def normalizar_numero_bs(valor: str) -> str:
    """Extrai os dígitos do nome/número do BS e padroniza com 3 casas (ex: 'bs2' -> '002')."""
    match = re.search(r"\d+", str(valor))
    return match.group(0).zfill(3) if match else ""


def carregar_mapa_boletins(caminho_csv: str) -> dict[tuple[str, str], str]:
    """
    Lê boletins_saida.csv e retorna um dicionário:
    {(ano, numero_bs): "DD/MM/YYYY"}
    """
    mapa: dict[tuple[str, str], str] = {}

    with open(caminho_csv, mode="r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter=";")
        for row in reader:
            data = row.get("data", "").strip()
            if not data:
                continue

            # Extrai o ano da data (DD/MM/YYYY) ou do caminho da pasta
            partes_data = data.split("/")
            ano = partes_data[-1] if len(partes_data) == 3 else ""
            if not ano and row.get("caminho"):
                match_ano = re.search(r"(20\d{2})", row["caminho"])
                ano = match_ano.group(1) if match_ano else ""

            numero_bs = normalizar_numero_bs(row.get("bs", ""))
            if ano and numero_bs:
                mapa[(ano, numero_bs)] = data

    return mapa


def atualizar_json(caminho_json: Path, mapa_boletins: dict[tuple[str, str], str]) -> bool:
    """Atualiza 'data_bs' nos atos de um arquivo JSON específico."""
    # Estrutura: ...\Atos_Finais_Enriquecidos\2026\01. janeiro\bs002_estruturado.json
    # parents[0] = "01. janeiro", parents[1] = "2026"
    ano_pasta = caminho_json.parents[1].name
    if not re.fullmatch(r"\d{4}", ano_pasta):
        match_ano = re.search(r"(20\d{2})", str(caminho_json))
        ano_pasta = match_ano.group(1) if match_ano else ""

    with open(caminho_json, mode="r", encoding="utf-8") as f:
        conteudo = json.load(f)

    alterado = False
    for ato in conteudo.get("atos", []):
        num_bs = normalizar_numero_bs(ato.get("numero_bs", "") or caminho_json.stem)
        nova_data = mapa_boletins.get((ano_pasta, num_bs))

        if nova_data and ato.get("data_bs") != nova_data:
            ato["data_bs"] = nova_data
            alterado = True

    if alterado:
        with open(caminho_json, mode="w", encoding="utf-8") as f:
            json.dump(conteudo, f, ensure_ascii=False, indent=4)

    return alterado


def processar_pasta_jsons(pasta_raiz: str, caminho_csv: str) -> None:
    mapa = carregar_mapa_boletins(caminho_csv)
    raiz = Path(pasta_raiz)

    atualizados = 0
    nao_encontrados = []

    for json_path in sorted(raiz.glob("*/*/*_estruturado.json")):
        try:
            if atualizar_json(json_path, mapa):
                atualizados += 1
        except Exception as e:
            nao_encontrados.append((str(json_path), str(e)))

    print(f"Arquivos JSON atualizados: {atualizados}")
    if nao_encontrados:
        print(f"Erros ({len(nao_encontrados)}):")
        for arq, erro in nao_encontrados:
            print(f"  - {arq}: {erro}")


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="Preenche data_bs nos JSONs a partir do CSV de datas.")
    ap.add_argument("pasta_jsons")
    ap.add_argument("csv_datas")
    a = ap.parse_args(argv)
    processar_pasta_jsons(a.pasta_jsons, a.csv_datas)


if __name__ == "__main__":
    main()
