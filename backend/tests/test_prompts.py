from app.agents import prompts, text_to_sql_graph


def test_prompts_load_from_files_and_version_is_stable():
    assert text_to_sql_graph.SQL_PROMPT == prompts.load("sql")
    assert text_to_sql_graph.SQL_PROMPT.endswith("Schema:\n")
    assert len(prompts.PROMPT_VERSION) == 12
    assert prompts.PROMPT_VERSION == prompts._version()  # 내용이 같으면 같은 버전


def test_prompt_version_changes_with_content(monkeypatch):
    original = prompts.load
    monkeypatch.setattr(prompts, "load", lambda n: original(n) + ("x" if n == "insight" else ""))
    assert prompts._version() != prompts.PROMPT_VERSION
