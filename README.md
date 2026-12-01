# boletins-llm

Extrai os atos administrativos da **3ª parte** dos Boletins de Serviço (PDF), estrutura-os com um LLM local (Ollama) e consolida tudo em uma tabela CSV/XLSX.

## Pipeline

```
data/raw/pdfs/<ano>/<mes>/bsNNN.pdf
   │
   ├─ 1. extract_third_part  PDF → JSON com o texto da 3ª parte      → data/interim/3a_parte
   ├─ 2. extract_dates       PDF → CSV com a data de cada BS         → data/interim/boletins_datas.csv
   ├─ 3. llm_extract         texto → atos estruturados (Ollama)      → data/interim/estruturado
   ├─ 4. normalize_bs        normaliza/valida o campo `bs`           → data/interim/normalizado
   ├─ 5. fill_dates          preenche `data_bs` com o CSV da etapa 2 → data/interim/enriquecido
   ├─ 6. filter_people       descarta atos sem pessoa identificada   → data/processed/pessoas_identificadas
   └─ 7. export_table        JSONs → tabela consolidada              → data/processed/tabela_consolidada_atos.{csv,xlsx}
```

Cada etapa lê a saída da anterior e **não altera as entradas** (as etapas 4 e 5 trabalham em cópias), então é seguro reexecutar a partir de qualquer ponto.

## Estrutura

```
config.toml              caminhos e modelo do LLM
src/boletins/pipeline.py orquestrador (CLI)
src/boletins/stages/     uma etapa por módulo (cada uma também roda sozinha: python -m boletins.stages.<nome> --help)
data/{raw,interim,processed}   dados (ignorados pelo git)
tests/                   testes sem dependência de LLM
```

## Uso

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -e .

# coloque os PDFs em data/raw/pdfs/<ano>/<mes>/ e suba o Ollama com o modelo de config.toml
python -m boletins list
python -m boletins run                        # tudo
python -m boletins run --from llm_extract     # retoma de uma etapa
python -m boletins run --only export_table    # etapas específicas
python -m boletins run --dry-run              # só mostra o plano
pytest
```

## Dados sintéticos para teste

`python scripts/gerar_pdfs_teste.py` gera 6 PDFs em `data/raw/pdfs/` para exercitar a pipeline sem dados reais. **Esses dados são sintéticos**: nomes, matrículas, portarias e processos são inventados, e cada PDF traz o aviso "DOCUMENTO SINTÉTICO" no cabeçalho e no rodapé (e nos metadados). Eles não são Boletins de Serviço oficiais e não devem ser misturados a dados reais; apague `data/raw/pdfs/` e `data/interim/` antes de processar documentos de verdade.

## Observações

- A estrutura `<ano>/<mes>/arquivo` é obrigatória: as etapas 2, 4 e 5 extraem ano e mês do caminho.
- Os dados contêm informação pessoal de servidores; `data/` está no `.gitignore`.
