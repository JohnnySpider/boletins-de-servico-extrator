import os
import re
import json
import fitz  # PyMuPDF
from pathlib import Path

def normalizar_texto(texto):
    """Trata o texto bruto do PDF mantendo a estrutura de quebras de linha."""
    texto = texto.replace('\r\n', '\n')
    texto = re.sub(r'[ \t]+', ' ', texto)
    texto = re.sub(r' \n', '\n', texto)
    # Transforma múltiplas quebras em exatamente \n\n (nosso delimitador de parágrafos)
    texto = re.sub(r'\n{3,}', '\n\n', texto)
    return texto

def extrair_texto_pdf(caminho_pdf):
    """Lê todas as páginas do PDF e as concatena."""
    texto_completo = ""
    try:
        doc = fitz.open(caminho_pdf)
        for pagina in doc:
            # O str() garante ao Pylance que o tipo é compatível com a soma de "\n"
            texto_completo += str(pagina.get_text("text")) + "\n"
        doc.close()
        return normalizar_texto(texto_completo)
    except Exception as e:
        print(f"[-] Erro ao processar o arquivo {caminho_pdf}: {str(e)}")
        return None

def extrair_metadados_cabecalho(texto):
    """Busca o número do BS e a data nas primeiras linhas do documento."""
    meses_map = {
        "JANEIRO": "01", "FEVEREIRO": "02", "MARÇO": "03", "MARCO": "03",
        "ABRIL": "04", "MAIO": "05", "JUNHO": "06",
        "JULHO": "07", "AGOSTO": "08", "SETEMBRO": "09",
        "OUTUBRO": "10", "NOVEMBRO": "11", "DEZEMBRO": "12"
    }

    trecho_inicial = texto[:1000].upper()

    # CORREÇÃO: O asterisco (*) permite capturar 'Nº.' ou outras variações com múltiplos símbolos
    match_bs = re.search(r'BOLETIM DE SERVI[ÇC]O\s*N[º°\.oO]*\s*(\d+)', trecho_inicial)
    numero_bs = match_bs.group(1) if match_bs else None

    # Extrai a Data 
    match_data = re.search(r'(\d{1,2})\s+DE\s+([A-ZÇ]+)\s+DE\s+(\d{4})', trecho_inicial)
    data_formatada = None
    
    if match_data:
        dia = match_data.group(1).zfill(2)
        mes_extenso = match_data.group(2).strip()
        ano = match_data.group(3)
        mes_numero = meses_map.get(mes_extenso, "01")
        data_formatada = f"{dia}/{mes_numero}/{ano}"

    return numero_bs, data_formatada

def extrair_terceira_parte(texto, caminho_relativo):
    """Localiza a menção a '3ª parte', verifica se está vazia ('sem alteração') e extrai o texto."""
    
    # Extrai os metadados antes de processar a 3ª parte
    numero_bs, data_bs = extrair_metadados_cabecalho(texto)
    
    # Regex flexível para capturar 3ª parte, 3a parte, 3A PARTE, etc.
    regex_terceira_parte = re.compile(r"3[ªaA]\.?\s*parte", re.IGNORECASE)
    match = regex_terceira_parte.search(texto)
    
    if match:
        posicao_fim_titulo = match.end()
        texto_restante = texto[posicao_fim_titulo:].strip()
        
        # ---------------------------------------------------------
        # VALIDAÇÃO: "SEM ALTERAÇÃO"
        # ---------------------------------------------------------
        # Procura por "sem alteração" ou "sem alterações" logo no começo da extração (primeiros 150 caracteres).
        regex_sem_alteracao = re.compile(r"sem\s+altera[cç](?:[ãa]o|[õo]es)", re.IGNORECASE)
        
        if regex_sem_alteracao.search(texto_restante[:150]):
            return "SEM_ALTERACAO" # Retorna um status específico indicando que não há dados úteis
            
        return {
            "numero_bs": numero_bs,
            "data_bs": data_bs,
            "arquivo_origem": str(caminho_relativo),
            "texto_extraido": texto_restante
        }
        
    return "NAO_ENCONTRADO"

def processar_diretorios(pasta_entrada, pasta_saida, json_mestre=None):
    diretorio_in = Path(pasta_entrada)
    diretorio_out = Path(pasta_saida)
    resultados_globais = []
    
    if not diretorio_in.exists():
        print(f"Diretório de entrada '{diretorio_in}' não encontrado.")
        return

    arquivos_pdf = [f for f in diretorio_in.rglob('*') if f.suffix.lower() == '.pdf']
    print(f"[{len(arquivos_pdf)}] arquivos PDF encontrados na árvore de diretórios.\n")

    for caminho_pdf in arquivos_pdf:
        caminho_relativo = caminho_pdf.relative_to(diretorio_in)
        caminho_json_saida = diretorio_out / caminho_relativo.with_suffix('.json')
        
        print(f"Analisando: {caminho_relativo}...")
        texto_pdf = extrair_texto_pdf(str(caminho_pdf))
        
        if texto_pdf:
            resultado_extracao = extrair_terceira_parte(texto_pdf, caminho_relativo)
            
            # Se a função retornou um dicionário com os dados (texto útil encontrado)
            if isinstance(resultado_extracao, dict):
                # Cria a árvore de diretórios APENAS se houver arquivo para salvar
                caminho_json_saida.parent.mkdir(parents=True, exist_ok=True)
                
                with open(caminho_json_saida, 'w', encoding='utf-8') as f:
                    json.dump(resultado_extracao, f, ensure_ascii=False, indent=4)
                    
                resultados_globais.append(resultado_extracao)
                print(f"  -> Texto da 3ª parte extraído com sucesso! (BS: {resultado_extracao['numero_bs']}, Data: {resultado_extracao['data_bs']})\n")
                
            # Se encontrou, mas estava "Sem alteração"
            elif resultado_extracao == "SEM_ALTERACAO":
                print(f"  -> Ignorado: Consta como 'Sem alteração'. Arquivo JSON não gerado.\n")
                
            # Se não encontrou o termo "3ª parte" de jeito nenhum
            else:
                print("  -> Termo '3ª parte' não encontrado neste arquivo.\n")

    # O consolidado pode ficar fora da arvore de saida para nao ser relido pela etapa seguinte
    json_mestre = Path(json_mestre) if json_mestre else diretorio_out / "resultado_3a_parte_consolidado.json"
    try:
        if resultados_globais:
            # Cria a pasta raiz de saída caso ainda não exista
            json_mestre.parent.mkdir(parents=True, exist_ok=True)
            
            with open(json_mestre, 'w', encoding='utf-8') as f:
                json.dump(resultados_globais, f, ensure_ascii=False, indent=4)
            print(f"\n[Sucesso] Processamento concluído!")
            print(f"JSON Consolidado salvo em '{json_mestre}' com {len(resultados_globais)} arquivos válidos extraídos.")
        else:
            print("\nNenhuma extração válida foi realizada (ou todos estavam 'sem alteração'). Nenhum arquivo foi gerado.")
    except Exception as e:
        print(f"[!] Erro ao salvar o JSON consolidado: {str(e)}")

# ==========================================
# Ponto de Entrada (Execução)
# ==========================================
def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="Extrai a 3a parte dos BS (PDF -> JSON).")
    ap.add_argument("entrada")
    ap.add_argument("saida")
    ap.add_argument("--consolidado", default=None)
    a = ap.parse_args(argv)
    processar_diretorios(a.entrada, a.saida, a.consolidado)


if __name__ == "__main__":
    main()
