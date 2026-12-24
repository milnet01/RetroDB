"""PASS-59-845: OpenAI is not asked for JSON mode together with web search."""
from scraper import scrape_ai


def test_no_json_mode_while_search_is_on(monkeypatch):
    sent = {}

    def post(service, url, json_data=None, **kw):
        sent.update(json_data)
        return None

    monkeypatch.setattr(scrape_ai, '_post_to_ai', post)
    scrape_ai.call_openai('prompt', 'not-a-key', 'model')
    assert sent['tools'] == [{'type': 'web_search_preview'}]
    assert 'text' not in sent
