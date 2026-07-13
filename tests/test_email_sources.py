from pathlib import Path

import pytest

import paper_pilot.email_sources.imap_source as imap_source
from paper_pilot.email_sources.imap_source import decode_mailbox_name, encode_mailbox_name
from paper_pilot.email_sources.manual_source import ManualEmailSource


def test_manual_email_source_reads_utf8_text(tmp_path: Path) -> None:
    path = tmp_path / "email.txt"
    path.write_text("Title: 示例论文", encoding="utf-8")

    source = ManualEmailSource(path)

    assert source.load() == "Title: 示例论文"


def test_manual_email_source_extracts_text_from_eml(tmp_path: Path) -> None:
    path = tmp_path / "arxiv.eml"
    path.write_bytes(
        b"Subject: cs daily\r\n"
        b"From: no-reply@arxiv.org\r\n"
        b"Content-Type: text/plain; charset=utf-8\r\n"
        b"\r\n"
        b"arXiv:2607.00001\r\n"
        b"Title: Example Paper\r\n"
        b"Authors: Alice Chen\r\n"
        b"\\\r\n"
        b"  This is an abstract.\r\n"
    )

    source = ManualEmailSource(path)

    assert "arXiv:2607.00001" in source.load()
    assert "This is an abstract." in source.load()


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (b'(\\HasNoChildren) "/" "INBOX"', "INBOX"),
        (b'(\\HasNoChildren) "/" "&i7plh2Oog1A-"', "论文推荐"),
    ],
)
def test_decode_mailbox_name_handles_plain_and_modified_utf7(raw: bytes, expected: str) -> None:
    assert decode_mailbox_name(raw) == expected


def test_encode_mailbox_name_handles_plain_and_chinese_names() -> None:
    assert encode_mailbox_name("INBOX") == b"INBOX"
    assert encode_mailbox_name("论文推荐") == b"&i7plh2Oog1A-"


def test_imap_source_reports_select_failure(monkeypatch) -> None:
    class FakeClient:
        def __init__(self, host: str, port: int) -> None:
            self.searched = False

        def __enter__(self) -> "FakeClient":
            return self

        def __exit__(self, exc_type, exc, tb) -> None:
            return None

        def login(self, username: str, password: str) -> tuple[str, list[bytes]]:
            return "OK", [b"ok"]

        def select(self, mailbox: bytes) -> tuple[str, list[bytes]]:
            assert mailbox == b"&i7plh2Oog1A-"
            return "NO", [b"SELECT failed"]

        def search(self, charset, criteria: str):
            self.searched = True
            return "OK", [b""]

    monkeypatch.setattr(imap_source.imaplib, "IMAP4_SSL", FakeClient)
    source = imap_source.ImapEmailSource(
        host="imap.qq.com",
        port=993,
        username="reader@qq.com",
        password="secret",
        mailbox="论文推荐",
    )

    with pytest.raises(RuntimeError, match="paper-pilot mailboxes"):
        source.load_latest()


def test_imap_source_falls_back_to_all_when_sender_search_is_empty(monkeypatch) -> None:
    message_bytes = (
        b"Subject: cs daily\r\n"
        b"From: no-reply@arxiv.org\r\n"
        b"Content-Type: text/plain; charset=utf-8\r\n"
        b"\r\n"
        b"arXiv:2607.00001\r\n"
        b"Title: Example Paper\r\n"
    )

    class FakeClient:
        def __init__(self, host: str, port: int) -> None:
            self.search_calls: list[str] = []

        def __enter__(self) -> "FakeClient":
            return self

        def __exit__(self, exc_type, exc, tb) -> None:
            return None

        def login(self, username: str, password: str) -> tuple[str, list[bytes]]:
            return "OK", [b"ok"]

        def select(self, mailbox: bytes) -> tuple[str, list[bytes]]:
            return "OK", [b"1"]

        def search(self, charset, criteria: str) -> tuple[str, list[bytes]]:
            self.search_calls.append(criteria)
            if criteria.startswith("(FROM"):
                return "OK", [b""]
            return "OK", [b"42"]

        def fetch(self, message_id: bytes, query: str):
            return "OK", [(b"42 (RFC822 {1}", message_bytes)]

    monkeypatch.setattr(imap_source.imaplib, "IMAP4_SSL", FakeClient)
    source = imap_source.ImapEmailSource(
        host="imap.qq.com",
        port=993,
        username="reader@qq.com",
        password="secret",
        mailbox="其他文件夹/论文推荐",
        sender_hint="arxiv",
    )

    emails = source.load_latest()

    assert len(emails) == 1
    assert "arXiv:2607.00001" in emails[0].body


def test_imap_source_filters_loaded_messages_by_header_date(monkeypatch) -> None:
    messages = {
        b"41": (
            b"Subject: old cs daily\r\n"
            b"Date: Wed, 01 Jul 2026 20:00:00 +0000\r\n"
            b"From: no-reply@arxiv.org\r\n"
            b"Content-Type: text/plain; charset=utf-8\r\n"
            b"\r\n"
            b"arXiv:2607.00001\r\n"
        ),
        b"42": (
            b"Subject: target cs daily\r\n"
            b"Date: Thu, 02 Jul 2026 20:00:00 +0000\r\n"
            b"From: no-reply@arxiv.org\r\n"
            b"Content-Type: text/plain; charset=utf-8\r\n"
            b"\r\n"
            b"arXiv:2607.00002\r\n"
        ),
    }

    class FakeClient:
        def __init__(self, host: str, port: int) -> None:
            pass

        def __enter__(self) -> "FakeClient":
            return self

        def __exit__(self, exc_type, exc, tb) -> None:
            return None

        def login(self, username: str, password: str) -> tuple[str, list[bytes]]:
            return "OK", [b"ok"]

        def select(self, mailbox: bytes) -> tuple[str, list[bytes]]:
            return "OK", [b"2"]

        def search(self, charset, criteria: str) -> tuple[str, list[bytes]]:
            return "OK", [b"41 42"]

        def fetch(self, message_id: bytes, query: str):
            return "OK", [(message_id + b" (RFC822 {1}", messages[message_id])]

    monkeypatch.setattr(imap_source.imaplib, "IMAP4_SSL", FakeClient)
    source = imap_source.ImapEmailSource(
        host="imap.qq.com",
        port=993,
        username="reader@qq.com",
        password="secret",
        mailbox="论文推荐",
        sender_hint="arxiv",
    )

    emails = source.load_latest(limit=2, target_date="2026-07-02")

    assert [email.message_id for email in emails] == ["42"]
    assert emails[0].received_date == "2026-07-02"
