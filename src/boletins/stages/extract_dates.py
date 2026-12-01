import csv
import re
from pathlib import Path
import fitz  # pip install pymupdf

MESES = {
    "JANEIRO": "01",
    "FEVEREIRO": "02",
    "MARÇO": "03",
    "MARCO": "03",
    "ABRIL": "04",
    "MAIO": "05",
    "JUNHO": "06",
    "JULHO": "07",
    "AGOSTO": "08",
    "SETEMBRO": "09",
    "OUTUBRO": "10",
    "NOVEMBRO": "11",
    "DEZEMBRO": "12",
}

REGEX_DATA = re.compile(
    r"(\d{1,2})\s+DE\s+([A-ZÇ]+)\s+DE\s+(\d{4})",
    re.IGNORECASE,
)


def extrair_data_bs(caminho_pdf: Path) -> str:
    with fitz.open(caminho_pdf) as doc:
        if len(doc) == 0:
            return ""
        texto_inicio = "\n".join(doc[0].get_text("text").splitlines()[:10])

    texto_limpo = re.sub(r"[\u200b\ufeff\u00a0]+", " ", texto_inicio)

    match = REGEX_DATA.search(texto_limpo)
    if not match:
        return ""

    dia, mes_extenso, ano = match.groups()
    mes_num = MESES.get(mes_extenso.upper())
    if not mes_num:
        return ""

    return f"{int(dia):02d}/{mes_num}/{ano}"


def processar_pdfs(pasta_raiz: str) -> list[dict[str, str]]:
    raiz = Path(pasta_raiz)
    resultados = []

    for pdf_path in sorted(raiz.glob("*/*/*.pdf")):
        nome_bs = pdf_path.stem
        try:
            data_bs = extrair_data_bs(pdf_path)
            status = "OK" if data_bs else "DATA_NAO_ENCONTRADA"
        except Exception as e:
            data_bs = ""
            status = f"ERRO: {e}"

        resultados.append({
            "bs": nome_bs,
            "data": data_bs,
            "caminho": str(pdf_path),
            "status": status,
        })

    return resultados


def salvar_csv(dados: list[dict[str, str]], arquivo_saida: str) -> None:
    colunas = ["bs", "data", "caminho", "status"]
    with open(arquivo_saida, mode="w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=colunas, delimiter=";")
        writer.writeheader()
        writer.writerows(dados)


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="Extrai a data de cada BS (PDF -> CSV).")
    ap.add_argument("entrada")
    ap.add_argument("saida_csv")
    a = ap.parse_args(argv)
    salvar_csv(processar_pdfs(a.entrada), a.saida_csv)


if __name__ == "__main__":
    main()
