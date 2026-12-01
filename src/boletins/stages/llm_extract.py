import json

import re

from pathlib import Path

from typing import Optional


from langchain_ollama import ChatOllama

from langchain_core.prompts import ChatPromptTemplate

from pydantic import BaseModel, Field

# ============================================================

# 1. TAXONOMIA DE CATEGORIAS

# ============================================================


CATEGORIAS = [
    "Processo Administrativo Disciplinar",
    "Afastamento",
    "Penalidade Disciplinar",
    "Extravio de documento",
    "Extravio de arma",
    "Demissão",
    "TAC",
    "Sindicância",
    "Inquérito",
    "Outro",
    "Não identificado",
]


CATEGORIAS_TEXT = "\n".join(f"- {categoria}" for categoria in CATEGORIAS)


# ============================================================

# 2. MODELO DE CAMPO EXTRAÍDO

# ============================================================


class CampoExtraido(BaseModel):
    """

    Representa uma informação extraída do documento.



    valor:

        Informação encontrada.



    evidencia:

        Trecho que sustenta a informação.



    confianca:

        Sinal qualitativo entre 0 e 1.

    """

    valor: Optional[str] = Field(
        default=None,
        description="Valor encontrado no documento. Use null se não estiver presente.",
    )

    evidencia: Optional[str] = Field(
        default=None, description="Trecho do documento que comprova o valor extraído."
    )

    confianca: Optional[float] = Field(
        default=None,
        ge=0,
        le=1,
        description="Confiança qualitativa da extração, entre 0 e 1.",
    )


# ============================================================

# 3. MODELO DE UM ATO

# ============================================================


class Ato(BaseModel):

    bs: CampoExtraido = Field(
        description="Boletim de Serviço de origem, especificado como BS seguido de três números."
    )

    data: CampoExtraido = Field(
            description="Boletim de Serviço de origem, especificado como BS seguido de três números."
        )

    portaria: CampoExtraido = Field(
        description="Portaria, extrato de portaria ou nota COGER, incluindo a data quando disponível."
    )

    pessoa: CampoExtraido = Field(
        description="Nome da pessoa ou servidor relacionado ao ato."
    )

    matricula: CampoExtraido = Field(
        description="Somente o número da matrícula funcional PF."
    )

    lotacao: CampoExtraido = Field(description="Lotação, unidade ou órgão do servidor.")

    data: CampoExtraido = Field(description="Data ou período relevante para o ato.")

    processo: CampoExtraido = Field(
        description="Número do processo administrativo, no formato em que aparece."
    )

    ato_realizado: CampoExtraido = Field(
        description="Descrição objetiva do ato administrativo realizado."
    )

    punicao: CampoExtraido = Field(
        description="Punição ou penalidade aplicada. Se não houver punição, indicar isso na evidência/valor."
    )

    categoria: CampoExtraido = Field(description="Categoria do ato administrativo.")


# ============================================================

# 4. MODELO DO DOCUMENTO

# ============================================================


class DocumentoExtraido(BaseModel):

    atos: list[Ato] = Field(
        default_factory=list,
        description="Lista de atos administrativos encontrados no trecho.",
    )


# ============================================================

# 5. NORMALIZAÇÃO DO TEXTO

# ============================================================


def normalizar_texto(texto: str) -> str:

    texto = texto.replace("\r\n", "\n")

    texto = texto.replace("\r", "\n")

    # Remove espaços/tabs duplicados

    texto = re.sub(r"[ \t]+", " ", texto)

    # Remove excesso de linhas vazias

    texto = re.sub(r"\n{3,}", "\n\n", texto)

    return texto.strip()


# ============================================================

# 6. SEGMENTAÇÃO

# ============================================================


def segmentar_documento(texto: str) -> list[str]:
    """

    Faz uma segmentação inicial do conteúdo.



    A ideia é evitar mandar um documento enorme

    para o modelo de uma única vez.

    """

    linhas = texto.splitlines()

    secoes = []

    atual = []

    for linha in linhas:

        linha = linha.strip()

        if not linha:

            continue

        # Possíveis cabeçalhos de atos administrativos

        eh_cabecalho = len(linha) < 180 and (
            linha.isupper()
            or re.match(
                r"^(PORTARIA|EXTRATO|DESPACHO|EDITAL|NOTA|"
                r"PROCESSO|SINDICÂNCIA|SINDICANCIA|"
                r"INQUÉRITO|INQUERITO)\b",
                linha,
                re.IGNORECASE,
            )
        )

        if eh_cabecalho and atual:

            secoes.append("\n".join(atual))

            atual = []

        atual.append(linha)

    if atual:

        secoes.append("\n".join(atual))

    return secoes


# ============================================================

# 7. CHUNKING

# ============================================================


def criar_chunks(
    secoes: list[str],
    tamanho_maximo: int = 8000,
) -> list[str]:

    chunks = []

    for secao in secoes:

        if len(secao) <= tamanho_maximo:

            chunks.append(secao)

            continue

        # Quebra por parágrafos quando a seção é grande

        partes = secao.split("\n\n")

        atual = ""

        for parte in partes:

            if len(atual) + len(parte) <= tamanho_maximo:

                atual += "\n\n" + parte if atual else parte

            else:

                if atual:

                    chunks.append(atual)

                atual = parte

        if atual:

            chunks.append(atual)

    return chunks


# ============================================================

# 8. VALIDAÇÃO DE PROCESSO

# ============================================================


PROCESSO_REGEX = re.compile(r"^\d{5}\.\d{6}/\d{4}-\d{2}$")


def processo_valido(valor: Optional[str]) -> bool:

    if not valor:

        return True

    return bool(PROCESSO_REGEX.match(valor.strip()))


def validar_ato(ato: Ato) -> list[str]:

    erros = []

    processo = ato.processo.valor

    if processo and not processo_valido(processo):

        erros.append(f"Processo possivelmente inválido: {processo}")

    return erros


# ============================================================

# 9. LLM

# ============================================================


MODELO_PADRAO = "orcarouter/Qwen3.8-27B-Uncensored:q4_K_M"


def criar_llm(modelo: Optional[str] = None):

    return ChatOllama(
        model=modelo or MODELO_PADRAO,
        temperature=0,
    )


# ============================================================

# 10. PROMPT DE EXTRAÇÃO

# ============================================================


def criar_chain(llm):

    structured_llm = llm.with_structured_output(DocumentoExtraido)

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                """

Você é um especialista em análise de

Boletins de Serviço, portarias e documentos

administrativos oficiais brasileiros.



Sua tarefa é identificar TODOS os ATOS

ADMINISTRATIVOS existentes no trecho.



IMPORTANTE:



O documento pode conter vários atos.



Cada ato deve gerar um objeto separado.



Nunca misture informações de atos diferentes.



===========================

REGRAS DE EXTRAÇÃO

===========================



Extraia SOMENTE informações explicitamente
presentes no documento.



2. Nunca invente nomes, matrículas,

lotações, processos ou datas.



3. Se uma informação não estiver presente,

use:



null



no campo "valor".



4. A "evidencia" deve conter um pequeno

trecho do documento que sustente a informação.



5. Preserve números de processo exatamente

como aparecem.



6. A matrícula deve conter SOMENTE o número

da matrícula funcional PF.



7. Não confunda matrícula com CPF,

SIAPE, número de processo ou número de portaria.



8. Identifique corretamente a lotação.



9. "ato_realizado" deve explicar objetivamente

o que o ato administrativo fez.



10. "punicao" deve indicar a penalidade aplicada,

quando houver.



11. Se o documento estiver apenas instaurando

uma investigação/processo e ainda não houver

punição, deixe isso explícito.



12. A categoria deve ser preferencialmente

uma das categorias abaixo:



{categorias}



13. Não crie categorias novas quando uma das

categorias existentes for adequada.



14. Use "Outro" somente quando nenhuma categoria

existente for adequada.



15. Use "Não identificado" quando não houver

informação suficiente para classificar.



===========================

REGRAS SOBRE ATOS

===========================



Se o trecho contiver:



PORTARIA A

    pessoa X

    processo X



e



PORTARIA B

    pessoa Y

    processo Y



retorne DOIS objetos diferentes.



Nunca combine pessoa X com processo Y.



===========================

REGRAS SOBRE CONFIANÇA

===========================



A confiança é apenas um indicador qualitativo.



Use aproximadamente:



0.95 - informação explícita e inequívoca



0.85 - informação claramente identificável



0.70 - informação parcialmente explícita



0.50 - informação ambígua



Não use confiança alta para informações

inferidas.



===========================

CATEGORIAS

===========================



{categorias}

""",
            ),
            (
                "human",
                """

Analise o seguinte trecho:



---------------- INÍCIO ----------------



{texto}



---------------- FIM ----------------



Extraia todos os atos administrativos encontrados.

""",
            ),
        ]
    )

    return prompt | structured_llm


# ============================================================

# 11. EXTRAÇÃO DE UM CHUNK

# ============================================================


def extrair_chunk(
    chain,
    texto: str,
) -> DocumentoExtraido:

    resultado = chain.invoke(
        {
            "texto": texto,
            "categorias": CATEGORIAS_TEXT,
        }
    )

    return resultado


# ============================================================

# 12. CONSOLIDAÇÃO

# ============================================================


def criar_chain_consolidacao(llm):

    structured_llm = llm.with_structured_output(DocumentoExtraido)

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                """

Você é responsável pela consolidação de atos

extraídos de diferentes trechos do MESMO documento.



Sua tarefa é:



identificar atos duplicados;


2. unir informações do mesmo ato;



3. preservar atos diferentes;



4. não misturar informações de pessoas,

processos ou portarias diferentes;



5. preservar os números dos processos;



6. preservar as evidências;



7. não inventar informações;



8. se duas informações forem conflitantes,

prefira aquela explicitamente sustentada

pelo documento.



IMPORTANTE:



Duas ocorrências devem ser consideradas

o mesmo ato quando possuem evidências

claras de que pertencem à mesma portaria,

processo ou evento administrativo.



Caso exista dúvida, prefira manter

os atos separados.

""",
            ),
            (
                "human",
                """

Estas foram as extrações dos diferentes

trechos do documento:



{extracoes}



Consolide os atos.

""",
            ),
        ]
    )

    return prompt | structured_llm


def consolidar(
    chain,
    extracoes: list[DocumentoExtraido],
) -> DocumentoExtraido:

    dados = [item.model_dump() for item in extracoes]

    texto = json.dumps(
        dados,
        ensure_ascii=False,
        indent=2,
    )

    return chain.invoke({"extracoes": texto})


# ============================================================

# 13. VALORES PARA APRESENTAÇÃO

# ============================================================


DEFAULT_VALUES = {
    "bs": "Não identificado",
    "portaria": "Não identificada",
    "pessoa": "Não identificado",
    "matricula": "Não informada",
    "lotacao": "Não informada",
    "data": "Não informada",
    "processo": "Não identificado",
    "ato_realizado": "Não identificado",
    "punicao": "Não definida",
    "categoria": "Não identificada",
}


def campo_para_saida(
    campo: CampoExtraido,
    default: str,
) -> str:

    if campo.valor is None:

        return default

    return campo.valor


def ato_para_saida(ato: Ato) -> dict:

    resultado = {}

    for campo, default in DEFAULT_VALUES.items():

        valor = getattr(ato, campo)

        resultado[campo] = campo_para_saida(valor, default)

    return resultado


# ============================================================

# 14. PROCESSAMENTO DE UM JSON

# ============================================================


def processar_json(
    caminho_json: Path,
    chain_extracao,
    chain_consolidacao,
) -> Optional[dict]:

    print(f"\n--- Lendo arquivo: " f"{caminho_json.name} ---")

    # -----------------------------------------

    # LEITURA

    # -----------------------------------------

    try:

        with open(
            caminho_json,
            "r",
            encoding="utf-8",
        ) as f:

            dados = json.load(f)

    except json.JSONDecodeError as e:

        print(f"❌ JSON inválido: {e}")

        return None

    except Exception as e:

        print(f"❌ Erro ao ler arquivo: {e}")

        return None

    # -----------------------------------------

    # GARANTE LISTA

    # -----------------------------------------

    if isinstance(dados, dict):

        dados = [dados]

    if not isinstance(dados, list):

        print("❌ Estrutura JSON inesperada.")

        return None

    # -----------------------------------------

    # CADA ITEM DO JSON

    # -----------------------------------------

    todos_os_atos = []

    for index, item in enumerate(dados):

        texto = item.get("conteudo_completo", "")

        if not texto:

            texto = json.dumps(item, ensure_ascii=False)

        texto = normalizar_texto(texto)

        if not texto:

            print(f"  ⚠️ Item {index + 1} vazio.")

            continue

        print(f"  -> Documento {index + 1}/" f"{len(dados)}")

        # -------------------------------------

        # SEGMENTAÇÃO

        # -------------------------------------

        secoes = segmentar_documento(texto)

        chunks = criar_chunks(secoes)

        print(f"     {len(chunks)} chunks gerados.")

        # -------------------------------------

        # EXTRAÇÃO

        # -------------------------------------

        extracoes = []

        for chunk_index, chunk in enumerate(chunks, start=1):

            print(f"     -> Extraindo chunk " f"{chunk_index}/{len(chunks)}...")

            try:

                resultado = extrair_chunk(
                    chain_extracao,
                    chunk,
                )

                extracoes.append(resultado)

                print(f"        " f"{len(resultado.atos)} atos encontrados.")

            except Exception as e:

                print(f"     ❌ Erro no chunk " f"{chunk_index}: {e}")

        if not extracoes:

            continue

        # -------------------------------------

        # CONSOLIDAÇÃO DO ITEM

        # -------------------------------------

        try:

            consolidado = consolidar(
                chain_consolidacao,
                extracoes,
            )

            todos_os_atos.extend(consolidado.atos)

        except Exception as e:

            print(f"  ❌ Erro na consolidação: {e}")

    # -----------------------------------------

    # NENHUM RESULTADO

    # -----------------------------------------

    if not todos_os_atos:

        print("⚠️ Nenhum ato encontrado.")

        return None

    # -----------------------------------------

    # VALIDAÇÃO

    # -----------------------------------------

    erros = []

    for index, ato in enumerate(todos_os_atos, start=1):

        erros_ato = validar_ato(ato)

        for erro in erros_ato:

            erros.append(f"Ato {index}: {erro}")

    # -----------------------------------------

    # CONVERSÃO PARA FORMATO FINAL

    # -----------------------------------------

    atos_final = [ato_para_saida(ato) for ato in todos_os_atos]

    return {
        "atos": atos_final,
        "total_atos": len(atos_final),
        "erros_validacao": erros,
    }


# ============================================================

# 15. PROCESSAMENTO DO LOTE

# ============================================================


def processar_lote_jsons(
    pasta_entrada: str,
    pasta_saida: str,
    modelo: Optional[str] = None,
):

    entrada_path = Path(pasta_entrada).resolve()

    saida_path = Path(pasta_saida).resolve()

    # -----------------------------------------

    # BUSCA DOS JSONS

    # -----------------------------------------

    arquivos_json = list(entrada_path.rglob("*.json")) + list(
        entrada_path.rglob("*.JSON")
    )

    # Remove duplicados

    arquivos_json = list(dict.fromkeys(arquivos_json))

    if not arquivos_json:

        print(f"Nenhum JSON encontrado em: " f"{entrada_path}")

        return

    print(f"Foram encontrados " f"{len(arquivos_json)} arquivos.")

    # -----------------------------------------

    # LLM

    # -----------------------------------------

    print("Configurando Ollama...")

    llm = criar_llm(modelo)

    chain_extracao = criar_chain(llm)

    chain_consolidacao = criar_chain_consolidacao(llm)

    print("Modelo configurado.")

    # -----------------------------------------

    # PROCESSAMENTO

    # -----------------------------------------

    for caminho_json in arquivos_json:

        # Evita processar a própria saída

        try:

            caminho_json.relative_to(saida_path)

            continue

        except ValueError:

            pass

        caminho_relativo = caminho_json.relative_to(entrada_path)

        nome_saida = f"{caminho_relativo.stem}" f"_estruturado.json"

        caminho_saida = saida_path / caminho_relativo.parent / nome_saida

        resultado = processar_json(
            caminho_json,
            chain_extracao,
            chain_consolidacao,
        )

        if resultado is None:

            continue

        # -------------------------------------

        # SALVA

        # -------------------------------------

        try:

            caminho_saida.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            with open(
                caminho_saida,
                "w",
                encoding="utf-8",
            ) as f:

                json.dump(
                    resultado,
                    f,
                    ensure_ascii=False,
                    indent=4,
                )

            print(f"✅ Salvo: {caminho_saida}")

            print(f"   Atos: " f"{resultado['total_atos']}")

            if resultado["erros_validacao"]:

                print("   ⚠️ Erros de validação:")

                for erro in resultado["erros_validacao"]:

                    print(f"      - {erro}")

        except Exception as e:

            print(f"❌ Erro ao salvar " f"{caminho_saida}: {e}")

    print("\n======================================")

    print("Processamento finalizado!")

    print("======================================")


# ============================================================

# 16. MAIN

# ============================================================


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="Extracao estruturada de atos via LLM (Ollama).")
    ap.add_argument("entrada")
    ap.add_argument("saida")
    ap.add_argument("--modelo", default=None)
    a = ap.parse_args(argv)
    processar_lote_jsons(a.entrada, a.saida, a.modelo)


if __name__ == "__main__":
    main()
