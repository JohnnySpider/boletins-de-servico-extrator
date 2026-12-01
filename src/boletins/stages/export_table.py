import os
import json
import pandas as pd
from pathlib import Path

def converter_jsons_para_tabela(pasta_entrada_raiz, arquivo_saida_csv, arquivo_saida_excel):
    p_entrada = Path(pasta_entrada_raiz)
    Path(arquivo_saida_csv).parent.mkdir(parents=True, exist_ok=True)
    Path(arquivo_saida_excel).parent.mkdir(parents=True, exist_ok=True)
    todos_os_atos = []

    print("Lendo arquivos JSON e compilando os dados...")

    # Varre todos os arquivos recursivamente
    for arquivo in p_entrada.rglob('*.json'):
        try:
            with open(arquivo, 'r', encoding='utf-8') as f:
                dados = json.load(f)

            if isinstance(dados, dict) and "atos" in dados:
                for ato in dados["atos"]:
                    # Cria uma cópia do ato e adiciona a origem para rastreabilidade
                    ato_com_origem = ato.copy()
                    ato_com_origem['arquivo_origem'] = str(arquivo.relative_to(p_entrada))
                    
                    todos_os_atos.append(ato_com_origem)

        except Exception as e:
            print(f"[ERRO] Falha ao processar {arquivo.name}: {e}")

    if not todos_os_atos:
        print("Nenhum dado válido encontrado nas pastas.")
        return

    print(f"Total de {len(todos_os_atos)} registros encontrados. Montando a tabela...")

    # Cria o DataFrame (Tabela) usando Pandas
    df = pd.DataFrame(todos_os_atos)

    # Reorganiza as colunas para as informações mais importantes aparecerem primeiro
    colunas_prioritarias = [
        'numero_bs', 'data_bs', 'pessoa', 'matricula', 'lotacao', 
        'categoria', 'punicao', 'data', 'portaria', 'processo', 
        'ato_realizado', 'arquivo_origem'
    ]
    
    # Garante que não vamos perder colunas extras nem dar erro se alguma faltar
    colunas_existentes = [col for col in colunas_prioritarias if col in df.columns]
    colunas_restantes = [col for col in df.columns if col not in colunas_prioritarias]
    df = df[colunas_existentes + colunas_restantes]

    # 1. Salvar como CSV
    # O uso de 'utf-8-sig' e sep=';' garante que o Excel no Brasil abra sem quebrar acentos ou colunas
    try:
        df.to_csv(arquivo_saida_csv, index=False, encoding='utf-8-sig', sep=';')
        print(f"[OK] Arquivo CSV salvo em: {arquivo_saida_csv}")
    except Exception as e:
        print(f"[ERRO] Falha ao salvar o CSV: {e}")

    # 2. Salvar como Excel (XLSX)
    try:
        df.to_excel(arquivo_saida_excel, index=False, engine='openpyxl')
        print(f"[OK] Arquivo Excel salvo em: {arquivo_saida_excel}")
    except Exception as e:
        print(f"[ERRO] Falha ao salvar o Excel: {e}")



def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="Consolida os JSONs em CSV e XLSX.")
    ap.add_argument("entrada")
    ap.add_argument("saida_csv")
    ap.add_argument("saida_xlsx")
    a = ap.parse_args(argv)
    converter_jsons_para_tabela(a.entrada, a.saida_csv, a.saida_xlsx)


if __name__ == "__main__":
    main()
