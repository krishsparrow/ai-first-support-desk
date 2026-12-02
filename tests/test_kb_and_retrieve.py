import pytest

from app.kb import load_kb
from app.retrieve import retrieve

# Exact facts from SPEC section 3. Eval cases depend on them.
FACTS = {
    "KB-001": ["50,000", "CSV includes transfers only"],
    "KB-002": ["Viewer", "Editor", "Cross-org sharing is not supported"],
    "KB-003": ["30 minutes", "2 hours"],
    "KB-004": ["not retroactively"],
    "KB-005": ["HTTPS only", "HMAC-SHA256", "X-Ledgerline-Signature", "5 times", "2xx"],
    "KB-006": ["audit log", "50%"],
    "KB-007": ["Settings → API Keys", "read-only", "24 hours"],
    "KB-008": ["100 requests/second", "500 requests/second", "Retry-After", "1,000 addresses"],
    "KB-009": ["30+ chains", "Settings → Coverage", "CSM"],
    "KB-010": ["Okta", "Azure AD", "Google", "SCIM provisioning is available on Enterprise only"],
    "KB-011": ["plus 90 days", "never self-serve"],
    "KB-012": ["status.ledgerline.example"],
}


def test_twelve_articles_with_spec_facts():
    kb = load_kb()
    assert sorted(kb) == [f"KB-{i:03d}" for i in range(1, 13)]
    for kb_id, facts in FACTS.items():
        for fact in facts:
            assert fact in kb[kb_id].body, f"{kb_id} missing {fact!r}"


@pytest.mark.parametrize(
    "query,product,expected",
    [
        ("How do I export a case to CSV? Is there a size limit?", "Trace", "KB-001"),
        ("Can I share a case with someone at our outside counsel's firm?", "Trace", "KB-002"),
        ("What header do you sign webhooks with and how many times do you retry?", "Monitor", "KB-005"),
        ("We keep getting 429s on the Screen API. What's our limit?", "Screen", "KB-008"),
        ("I rotated our API key. Will the old one stop working immediately?", "Screen", "KB-007"),
        ("Do you support SCIM with Okta?", "All", "KB-010"),
        ("How long do you keep our case data after the contract ends?", "All", "KB-011"),
        ("Is there a status page I can subscribe to?", "All", "KB-012"),
        ("Can you add support for a new L2 chain we're seeing a lot of?", "All", "KB-009"),
    ],
)
def test_retrieval_puts_the_right_article_in_top_3(query, product, expected):
    assert expected in [a.id for a in retrieve(query, product)]


def test_product_filter_keeps_account_wide_articles():
    ids = [a.id for a in retrieve("SSO Okta single sign-on", "Screen")]
    assert "KB-010" in ids
