# Catholic Knowledge Base

Ferramentas para coletar, normalizar e validar fontes católicas primárias para uso em aplicações de busca e RAG.

## Status

Em desenvolvimento. A primeira fonte implementada é o Catecismo da Igreja Católica em português, hospedado no site oficial do Vaticano. Também há um scraper preparado para a Bíblia Ave Maria, sujeito à autorização do titular dos direitos.

## Direitos e redistribuição

Os textos de terceiros neste repositório não são presumidos como domínio público nem livremente redistribuíveis. Os scrapers foram pensados para uso local; arquivos extraídos e cache não são versionados por padrão. Antes de coletar, armazenar ou publicar textos protegidos, verifique as condições aplicáveis e obtenha autorização por escrito quando necessária.

O código deste repositório é separado dos direitos sobre os textos coletados. Consulte `NOTICE.md`.

## Requisitos

- Python 3.11 ou superior
- `uv` (recomendado) ou `pip`

## Instalação

```bash
uv sync
```

## Catecismo da Igreja Católica

```bash
uv run python scripts/scrape_catechism.py --list
uv run python scripts/scrape_catechism.py --limit 2
uv run python scripts/scrape_catechism.py --all
uv run python scripts/validate_catechism.py
uv run python scripts/export_catechism.py
```

Os resultados são gravados localmente em `data/catechism/`. O cache HTML fica em `cache/`. Ambos são ignorados pelo Git por padrão.

## Bíblia Ave Maria

O scraper em `scripts/scrape_bible.py` usa as páginas da Bíblia Ave Maria no Bíblia Católica Online. Ele descobre os livros e capítulos pelos links de navegação e gera um registro JSONL por versículo.

**Importante:** a Editora Ave-Maria informa em seus termos de uso que o conteúdo é protegido por direitos de propriedade intelectual. O scraper exige `--confirm-permission` antes de fazer qualquer requisição. Use essa opção somente depois de obter autorização por escrito que cubra a coleta e o uso pretendido. A opção é uma confirmação do operador, não uma licença concedida pelo projeto.

Após obter autorização:

```bash
# Listar livros e capítulos
uv run python scripts/scrape_bible.py --list --confirm-permission

# Coletar um capítulo específico
uv run python scripts/scrape_bible.py --book genesis --chapter 1 --confirm-permission

# Coletar toda a Bíblia
uv run python scripts/scrape_bible.py --all --confirm-permission

# Teste pequeno autorizado
uv run python scripts/scrape_bible.py --all --limit 2 --confirm-permission
```

Os arquivos são gravados em `data/bible-ave-maria/`; o cache fica em `cache/bible-ave-maria/`. Ambos permanecem fora do Git por causa das regras de `.gitignore`.

Cada linha de `bible.jsonl` contém `book`, `book_id`, `testament`, `chapter`, `verse`, `reference`, `text`, `translation`, `publisher`, `language` e `source_url`. O manifesto registra a fonte, contagem e status de licença.

## Testes automatizados

```bash
uv run pytest
```
