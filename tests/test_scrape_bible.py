from scripts.scrape_bible import extract_verses


def test_extracts_numbered_verses_and_stops_before_notes():
    html = """
    <html><body>
      <h1>Gênesis, 1</h1>
      <p>1. No princípio, Deus criou o céu e a terra.</p>
      <p>2. A terra estava sem forma e vazia;</p>
      <p>as trevas cobriam o abismo.</p>
      <p>Bíblia Ave Maria - Todos os direitos reservados.</p>
      <h2>Notas de rodapé:</h2>
      <p>1:1 - Esta é uma nota editorial.</p>
    </body></html>
    """
    verses = extract_verses(
        html,
        book_slug="genesis",
        book_name="Gênesis",
        testament="old",
        book_order=1,
        chapter=1,
        source_url="https://example.test/genesis/1/",
    )

    assert len(verses) == 2
    assert verses[0]["reference"] == "Gênesis 1:1"
    assert verses[0]["text"] == "No princípio, Deus criou o céu e a terra."
    assert verses[1]["text"] == "A terra estava sem forma e vazia; as trevas cobriam o abismo."
    assert verses[1]["translation"] == "Bíblia Ave Maria"


def test_raises_when_chapter_heading_is_missing():
    html = "<html><body><h1>Êxodo, 2</h1><p>1. Texto</p></body></html>"
    try:
        extract_verses(
            html,
            book_slug="genesis",
            book_name="Gênesis",
            testament="old",
            book_order=1,
            chapter=1,
            source_url="https://example.test/",
        )
    except ValueError as error:
        assert "Could not locate chapter heading" in str(error)
    else:
        raise AssertionError("Expected ValueError")
