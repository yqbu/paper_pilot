from pathlib import Path

from paper_pilot.retriever.file_search import FileSearchRetriever
from paper_pilot.retriever.local_index import IndexedFileSearchRetriever, LocalSearchIndex


def test_file_search_retriever_returns_relevant_chunks(tmp_path: Path) -> None:
    text_path = tmp_path / "paper.txt"
    text_path.write_text(
        "Agent memory stores user preferences for later retrieval.\n\n"
        "Optimization details are unrelated here.\n\n"
        "Tool use helps agents call external systems.",
        encoding="utf-8",
    )
    retriever = FileSearchRetriever(chunk_size=80)

    chunks = retriever.search(text_path, "memory preference", limit=2)

    assert len(chunks) == 2
    assert "Agent memory" in chunks[0].text
    assert chunks[0].score > chunks[1].score


def test_local_search_index_builds_json_and_retrieves_chunks(tmp_path: Path) -> None:
    text_path = tmp_path / "texts" / "2607.00001.txt"
    text_path.parent.mkdir(parents=True, exist_ok=True)
    text_path.write_text(
        "Indexed retrieval evidence grounds question answering.\n\n"
        "Optimization details are unrelated.",
        encoding="utf-8",
    )
    index = LocalSearchIndex(tmp_path / "search_index", chunk_size=80)

    index_path = index.build(text_path, "2607.00001")
    chunks = IndexedFileSearchRetriever(index).search(text_path, "retrieval evidence", limit=1)

    assert index_path == tmp_path / "search_index" / "2607.00001.json"
    assert index_path.exists()
    assert chunks[0].source == str(text_path)
    assert chunks[0].index == 0
    assert "Indexed retrieval evidence" in chunks[0].text


def test_indexed_retriever_falls_back_when_index_is_missing(tmp_path: Path) -> None:
    text_path = tmp_path / "texts" / "2607.00001.txt"
    text_path.parent.mkdir(parents=True, exist_ok=True)
    text_path.write_text("Fallback retrieval reads the source text.", encoding="utf-8")

    chunks = IndexedFileSearchRetriever(LocalSearchIndex(tmp_path / "search_index")).search(
        text_path,
        "fallback retrieval",
        limit=1,
    )

    assert "Fallback retrieval reads the source text." in chunks[0].text
