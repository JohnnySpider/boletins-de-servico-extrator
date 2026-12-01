"""Gera Boletins de Servico SINTETICOS em PDF para testar a pipeline.

ATENCAO: os dados sao 100% sinteticos. Todos os nomes, matriculas, portarias,
processos e fatos sao inventados e nao correspondem a documentos oficiais.

Uso:
    python scripts/gerar_pdfs_teste.py [pasta_saida]     # padrao: data/raw/pdfs
"""
import sys
from pathlib import Path

import pymupdf

RODAPE = (
    "\n--\nAVISO: este documento é SINTÉTICO. Pessoas, matrículas, portarias, "
    "processos e fatos são inteiramente fictícios; qualquer semelhança com a "
    "realidade é coincidência. Não é um Boletim de Serviço oficial.\n"
)

MESES = {1: "JANEIRO", 2: "FEVEREIRO", 3: "MARÇO"}

# (ano, mes, numero, dia, tipo_terceira_parte)
BOLETINS = [
    (2026, 1, 2, 5, "atos"),
    (2026, 1, 3, 6, "sem_alteracao"),
    (2026, 1, 4, 7, "atos"),
    (2026, 2, 21, 9, "atos"),
    (2026, 2, 22, 10, "sem_3a_parte"),
    (2026, 3, 43, 5, "atos"),
]

ATOS = {
    2: [
        "Portaria nº 101/2026-COGER, de 02/01/2026: instaura Processo Administrativo "
        "Disciplinar nº 08200.000101/2025-11 em desfavor do servidor JOSE ALBERTO DA SILVA "
        "TESTE, matrícula PF 10001, lotado na Delegacia Fictícia de Teste/SR/PF/XX, "
        "por suposto descumprimento de dever funcional.",
        "Portaria nº 102/2026-COGER, de 02/01/2026: aplica a penalidade de suspensão "
        "de 10 (dez) dias à servidora MARIA APARECIDA EXEMPLO, matrícula PF 10002, "
        "lotada no Núcleo Fictício de Apoio/SR/PF/YY, nos autos do Processo "
        "nº 08200.000055/2025-34.",
    ],
    4: [
        "Nota COGER nº 15/2026: registra o extravio de 01 (um) documento funcional "
        "(carteira funcional) do servidor CARLOS EDUARDO MODELO, matrícula PF 10003, "
        "lotado na Superintendência Fictícia/SR/PF/ZZ.",
        "Extrato da Portaria nº 110/2026-COGER, de 05/01/2026: concede afastamento "
        "para tratamento de saúde, por 15 (quinze) dias, ao servidor PAULO HENRIQUE "
        "AMOSTRA, matrícula PF 10004, a contar de 08/01/2026.",
        "Portaria nº 111/2026-COGER: instaura Sindicância Investigativa "
        "nº 08200.000200/2026-70 para apurar fatos envolvendo servidor não identificado "
        "da Delegacia Fictícia de Teste/SR/PF/XX.",
    ],
    21: [
        "Portaria nº 340/2026-COGER, de 06/02/2026: demite do cargo o servidor "
        "RICARDO LUIZ FICTICIO, matrícula PF 10005, em razão de decisão proferida no "
        "Processo Administrativo Disciplinar nº 08200.000300/2024-19.",
        "Termo de Ajustamento de Conduta (TAC) firmado com o servidor ANTONIO "
        "FERNANDO DE TESTE, matrícula PF 10006, lotado na Delegacia Fictícia de "
        "Amostra/SR/PF/XX, Processo nº 08200.000410/2025-02.",
    ],
    43: [
        "Portaria nº 480/2026-COGER, de 03/03/2026: aplica a penalidade de advertência "
        "ao servidor LUCAS MATEUS PROTOTIPO, matrícula PF 10007, lotado na "
        "Superintendência Fictícia/SR/PF/ZZ, Processo nº 08200.000520/2025-88.",
        "Nota COGER nº 31/2026: comunica o extravio de 01 (uma) arma de fogo de "
        "dotação do servidor FABIO ROBERTO SIMULADO, matrícula PF 10008, lotado na "
        "Delegacia Fictícia de Teste/SR/PF/XX.",
    ],
}


def montar_texto(numero: int, dia: int, mes: int, ano: int, tipo: str) -> str:
    cab = (
        "*** DOCUMENTO SINTÉTICO - DADOS INVENTADOS - APENAS PARA TESTES ***\n"
        "MINISTÉRIO DA JUSTIÇA E SEGURANÇA PÚBLICA\n"
        "POLÍCIA FEDERAL\n"
        f"BOLETIM DE SERVIÇO Nº {numero:03d}\n"
        f"Brasília-DF, {dia} DE {MESES[mes]} DE {ano}\n\n"
    )
    p1 = "1ª PARTE\nAssuntos gerais: sem alteração de interesse para este teste.\n\n"
    p2 = "2ª PARTE\nOperações e serviços: texto de preenchimento fictício.\n\n"
    if tipo == "sem_3a_parte":
        return cab + p1 + p2 + "4ª PARTE\nJustiça e disciplina: texto de preenchimento.\n" + RODAPE
    if tipo == "sem_alteracao":
        corpo = "3ª PARTE\nSem alteração.\n\n"
    else:
        corpo = "3ª PARTE\nAssuntos de pessoal e disciplina\n\n" + "\n\n".join(ATOS[numero]) + "\n\n"
    return cab + p1 + p2 + corpo + "4ª PARTE\nJustiça e disciplina: texto de preenchimento.\n" + RODAPE


def gerar(saida: Path) -> list[Path]:
    criados = []
    for ano, mes, numero, dia, tipo in BOLETINS:
        pasta = saida / str(ano) / f"{mes:02d}. {MESES[mes].lower()}"
        pasta.mkdir(parents=True, exist_ok=True)
        caminho = pasta / f"bs{numero:03d}.pdf"
        texto = montar_texto(numero, dia, mes, ano, tipo)

        doc = pymupdf.open()
        pagina = doc.new_page()
        resto = pagina.insert_textbox(
            pymupdf.Rect(60, 60, 535, 780), texto, fontsize=11, fontname="helv"
        )
        if resto < 0:  # nao coube numa pagina
            raise RuntimeError(f"Texto excede a pagina em {caminho}")
        doc.set_metadata({"title": f"BS {numero:03d} (SINTETICO - apenas testes)",
                          "subject": "Documento sintetico com dados ficticios"})
        doc.save(caminho)
        doc.close()
        criados.append(caminho)
    return criados


if __name__ == "__main__":
    raiz = Path(__file__).resolve().parents[1]
    destino = Path(sys.argv[1]) if len(sys.argv) > 1 else raiz / "data" / "raw" / "pdfs"
    for c in gerar(destino):
        print(c.relative_to(destino))
