import os

from app.config import load_dotenv


def test_dotenv_strips_inline_comments(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text(
        "# full-line comment\n"
        "LL_TEST_MODEL=claude-haiku-5-5   # screening\n"
        "LL_TEST_EMPTY=            # left blank\n"
        "LL_TEST_QUOTED='abc'\n",
        encoding="utf-8",
    )
    for k in ("LL_TEST_MODEL", "LL_TEST_EMPTY", "LL_TEST_QUOTED"):
        monkeypatch.delenv(k, raising=False)
    load_dotenv(env)
    assert os.environ["LL_TEST_MODEL"] == "claude-haiku-5-5"
    assert os.environ["LL_TEST_EMPTY"] == ""
    assert os.environ["LL_TEST_QUOTED"] == "abc"
