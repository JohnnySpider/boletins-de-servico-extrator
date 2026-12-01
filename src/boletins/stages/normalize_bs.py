import os
import json
import re
from pathlib import Path


# Expressão regular para capturar o número do BS no nome do arquivo (ex: bs021 -> 21)
regex_bs = re.compile(r"bs0*(\d+)", re.IGNORECASE)
# Expressão regular para identificar o ano (4 dígitos) no caminho das pastas
regex_ano = re.compile(r"\b(20\d{2})\b")
# Expressão regular para identificar o nome do mês no caminho
regex_mes = re.compile(
    r"\b(janeiro|fevereiro|março|marco|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro)\b",
    re.IGNORECASE
)

# Regex estrita para validar o padrão final exigido: "BS nº 043, de 05/03/2026"
regex_padrao_valido = re.compile(r"^BS\s+nº\s+\d{3},\s+de\s+\d{2}/\d{2}/\d{4}$")

# Regex flexível para capturar e normalizar variações:
# Ex: "BS nº 078, de 27.04.2022'", "BS n° 78 de 27-04-22", "Boletim de Serviço 110, de 16/06/2026"
regex_normalizacao = re.compile(
    r"(?:BS|Boletim\s+de\s+Servi[çc]o)\s*(?:n[º°o.]?)?\s*(\d+)\s*[,;-]?\s*(?:de\s*)?(\d{1,2})[./-](\d{1,2})[./-](\d{2,4})",
    re.IGNORECASE
)

# Valores considerados como "não informado" para substituição pelo nome da pasta
VALORES_NAO_INFORMADO = {"não informado", "nao informado", "n/a", "null", "none", ""}


def normalizar_bs(valor: str) -> str:
    """
    Tenta converter variações como:
      - "BS nº 078, de 27.04.2022'"
      - "Boletim de Serviço 110, de 16/06/2026"
    para o padrão estrito "BS nº XXX, de DD/MM/AAAA".
    Se não conseguir extrair os componentes, retorna o valor limpo de aspas nas pontas.
    """
    valor_limpo = valor.strip(" '\"\t\n\r")
    match = regex_normalizacao.search(valor_limpo)
    
    if match:
        num_bs, dia, mes, ano = match.groups()
        
        # Padroniza número do BS com pelo menos 3 dígitos (ex: 78 -> 078, 110 -> 110)
        num_bs_fmt = num_bs.zfill(3)
        dia_fmt = dia.zfill(2)
        mes_fmt = mes.zfill(2)
        
        # Caso o ano esteja com 2 dígitos (ex: 22 -> 2022)
        if len(ano) == 2:
            ano_fmt = f"20{ano}"
        else:
            ano_fmt = ano
            
        return f"BS nº {num_bs_fmt}, de {dia_fmt}/{mes_fmt}/{ano_fmt}"
        
    return valor_limpo



def processar_pasta(pasta_raiz: Path):
    """Normaliza/valida o campo bs dos JSONs da pasta (altera os arquivos no lugar)."""
    pasta_raiz = Path(pasta_raiz)
    arquivos_atualizados = 0
    arquivos_com_erro_validacao = 0

    # Estrutura para o arquivo geral sumarizando a operação
    resumo_geral = {
        "total_arquivos_processados": 0,
        "total_arquivos_modificados": 0,
        "total_substituicoes_nao_informado": 0,
        "total_normalizacoes_formato": 0,
        "total_erros_validacao_padrao": 0,
        "arquivos_ignorados_caminho": [],
        "detalhes_substituicoes_nao_informado": [],
        "detalhes_normalizacoes": [],
        "detalhes_erros_validacao": []
    }

    # Percorre todos os arquivos .json dentro da pasta raiz e subpastas
    for caminho_arquivo in pasta_raiz.rglob("*.json"):
        if caminho_arquivo.name == "resumo_validacao_bs.json":
            continue

        nome_arquivo = caminho_arquivo.name
        caminho_relativo = str(caminho_arquivo.relative_to(pasta_raiz))
    
        # 1. Extrai o número do BS do nome do arquivo
        match_bs = regex_bs.search(nome_arquivo)
        if not match_bs:
            continue
        numero_bs = match_bs.group(1)
    
        # 2. Extrai o ano e o mês a partir do caminho das pastas
        match_ano = regex_ano.search(caminho_relativo)
        match_mes = regex_mes.search(caminho_relativo)
    
        if not match_ano or not match_mes:
            motivo = "Ano não identificado" if not match_ano else "Mês não identificado"
            print(f"[AVISO] {motivo} no caminho: {caminho_relativo}")
            resumo_geral["arquivos_ignorados_caminho"].append({
                "arquivo": caminho_relativo,
                "motivo": motivo
            })
            continue
        
        ano = match_ano.group(1)
        mes = match_mes.group(1).lower()
        if mes == "marco":
            mes = "março"
    
        # Valor de fallback caso esteja como "Não informado"
        novo_valor_bs_fallback = f"BS nº {numero_bs}/{mes} de {ano}"
    
        # 3. Lê, valida, atualiza e salva o JSON
        try:
            with open(caminho_arquivo, "r", encoding="utf-8") as f:
                dados = json.load(f)
            
            if not isinstance(dados, dict) or "atos" not in dados or not isinstance(dados["atos"], list):
                continue

            resumo_geral["total_arquivos_processados"] += 1
            modificado = False
            teve_erro_arquivo = False

            # Garante que a lista "erros_validacao" exista na raiz do JSON
            if "erros_validacao" not in dados or not isinstance(dados["erros_validacao"], list):
                dados["erros_validacao"] = []

            for idx, ato in enumerate(dados["atos"]):
                if not isinstance(ato, dict):
                    continue
                
                valor_atual = str(ato.get("bs") or "").strip()

                # Caso 1: Está marcado como "Não informado" (ou vazio/nulo) -> Substitui pelo fallback da pasta
                if valor_atual.lower() in VALORES_NAO_INFORMADO:
                    ato["bs"] = novo_valor_bs_fallback
                    modificado = True
                    resumo_geral["total_substituicoes_nao_informado"] += 1
                    resumo_geral["detalhes_substituicoes_nao_informado"].append({
                        "arquivo": caminho_relativo,
                        "ato_index": idx,
                        "valor_antigo": valor_atual,
                        "valor_novo": novo_valor_bs_fallback
                    })

                # Caso 2: Já possui um valor preenchido -> Tenta normalizar quando possível e valida
                else:
                    valor_normalizado = normalizar_bs(valor_atual)
                
                    # Se a normalização alterou a string, atualiza no ato
                    if valor_normalizado != valor_atual:
                        ato["bs"] = valor_normalizado
                        modificado = True
                        resumo_geral["total_normalizacoes_formato"] += 1
                        resumo_geral["detalhes_normalizacoes"].append({
                            "arquivo": caminho_relativo,
                            "ato_index": idx,
                            "valor_antigo": valor_atual,
                            "valor_novo": valor_normalizado
                        })
                        valor_para_validar = valor_normalizado
                    else:
                        valor_para_validar = valor_atual

                    # Verifica se, mesmo após a tentativa de normalização, segue o padrão "BS nº 043, de 05/03/2026"
                    if not regex_padrao_valido.match(valor_para_validar):
                        msg_erro = (
                            f"Ato [{idx}]: Valor de 'bs' ('{valor_para_validar}') fora do padrão esperado "
                            f"(BS nº XXX, de DD/MM/AAAA)."
                        )
                    
                        if msg_erro not in dados["erros_validacao"]:
                            dados["erros_validacao"].append(msg_erro)
                            modificado = True
                    
                        if "erros_validacao" in ato and isinstance(ato["erros_validacao"], list):
                            msg_erro_curta = f"Valor de 'bs' ('{valor_para_validar}') fora do padrão (BS nº XXX, de DD/MM/AAAA)."
                            if msg_erro_curta not in ato["erros_validacao"]:
                                ato["erros_validacao"].append(msg_erro_curta)
                                modificado = True

                        teve_erro_arquivo = True
                        resumo_geral["total_erros_validacao_padrao"] += 1
                        resumo_geral["detalhes_erros_validacao"].append({
                            "arquivo": caminho_relativo,
                            "ato_index": idx,
                            "valor_encontrado": valor_atual,
                            "erro": msg_erro
                        })

            if teve_erro_arquivo:
                arquivos_com_erro_validacao += 1

            if modificado:
                with open(caminho_arquivo, "w", encoding="utf-8") as f:
                    json.dump(dados, f, ensure_ascii=False, indent=4)
                arquivos_atualizados += 1
                resumo_geral["total_arquivos_modificados"] += 1
                print(f"[ATUALIZADO] {caminho_relativo}")
                
        except json.JSONDecodeError:
            print(f"[ERRO] Falha ao ler o JSON (arquivo corrompido): {caminho_arquivo}")
        except Exception as e:
            print(f"[ERRO] Erro inesperado em {caminho_arquivo}: {e}")

    # 4. Salva o arquivo geral sumarizando os resultados
    caminho_resumo = pasta_raiz / "resumo_validacao_bs.json"
    try:
        with open(caminho_resumo, "w", encoding="utf-8") as f:
            json.dump(resumo_geral, f, ensure_ascii=False, indent=4)
        print(f"\n[RESUMO] Arquivo geral salvo em: {caminho_resumo}")
    except Exception as e:
        print(f"\n[ERRO] Não foi possível salvar o arquivo de resumo: {e}")

    print(
        f"\nConcluído!\n"
        f"- Arquivos processados: {resumo_geral['total_arquivos_processados']}\n"
        f"- Arquivos modificados: {arquivos_atualizados}\n"
        f"- Substituições ('Não informado'): {resumo_geral['total_substituicoes_nao_informado']}\n"
        f"- Normalizações de formato (ex: ponto para barra / Boletim de Serviço): {resumo_geral['total_normalizacoes_formato']}\n"
        f"- Erros de padrão irrecuperáveis: {resumo_geral['total_erros_validacao_padrao']} (em {arquivos_com_erro_validacao} arquivos)"
    )


def main(argv=None):
    import argparse, shutil
    ap = argparse.ArgumentParser(description="Normaliza o campo bs dos atos.")
    ap.add_argument("entrada")
    ap.add_argument("saida", nargs="?", default=None,
                    help="Se informado, copia entrada para saida e altera a copia.")
    a = ap.parse_args(argv)
    alvo = a.entrada
    if a.saida:
        shutil.copytree(a.entrada, a.saida, dirs_exist_ok=True)
        alvo = a.saida
    processar_pasta(Path(alvo))


if __name__ == "__main__":
    main()
