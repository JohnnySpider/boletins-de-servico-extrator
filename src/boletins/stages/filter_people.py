import os
import json
import unicodedata
from pathlib import Path

def normalizar_nome(texto):
    """
    Remove acentos, espaços extras e deixa tudo minúsculo para garantir
    que a filtragem pegue variações como 'Não Identificado', 'nao identificado', etc.
    """
    if not isinstance(texto, str):
        return ""
    texto = unicodedata.normalize('NFKD', texto).encode('ASCII', 'ignore').decode('utf-8')
    return texto.strip().lower()

def filtrar_pessoas_identificadas(pasta_entrada_raiz, pasta_saida_raiz):
    p_entrada = Path(pasta_entrada_raiz)
    p_saida = Path(pasta_saida_raiz)

    arquivos_processados = 0
    arquivos_salvos = 0
    total_atos_filtrados = 0

    print("Iniciando a filtragem de atos com pessoas identificadas...\n")

    for arquivo in p_entrada.rglob('*.json'):
        try:
            with open(arquivo, 'r', encoding='utf-8') as f:
                dados = json.load(f)

            if isinstance(dados, dict) and "atos" in dados:
                atos_validos = []
                
                # Filtra apenas os atos onde a pessoa foi identificada
                for ato in dados["atos"]:
                    pessoa = ato.get("pessoa", "")
                    pessoa_norm = normalizar_nome(pessoa)
                    
                    # Ignora se for 'nao identificado', 'nao identificada' ou vazio
                    if pessoa_norm not in ["nao identificado", "nao identificada", ""]:
                        atos_validos.append(ato)

                # Se sobrou pelo menos 1 ato com nome válido, salvamos o arquivo
                if atos_validos:
                    dados["atos"] = atos_validos
                    
                    caminho_salvar = p_saida / arquivo.relative_to(p_entrada)
                    caminho_salvar.parent.mkdir(parents=True, exist_ok=True)
                    
                    with open(caminho_salvar, 'w', encoding='utf-8') as f:
                        json.dump(dados, f, ensure_ascii=False, indent=4)
                    
                    arquivos_salvos += 1
                    total_atos_filtrados += len(atos_validos)
            
            arquivos_processados += 1
            
        except Exception as e:
            print(f"[ERRO] Falha ao processar {arquivo.name}: {e}")

    print(f"\n[Resumo da Filtragem]")
    print(f" -> Arquivos totais analisados: {arquivos_processados}")
    print(f" -> Arquivos salvos (com pessoas): {arquivos_salvos}")
    print(f" -> Total de atos úteis extraídos: {total_atos_filtrados}")
    print(f" -> Arquivos filtrados salvos em:\n    {p_saida}")

def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="Mantem apenas atos com pessoa identificada.")
    ap.add_argument("entrada")
    ap.add_argument("saida")
    a = ap.parse_args(argv)
    filtrar_pessoas_identificadas(a.entrada, a.saida)


if __name__ == "__main__":
    main()
