from __future__ import annotations

import imaplib
import base64
import re
from dataclasses import dataclass
from email import message_from_bytes
from email.header import decode_header
from email.message import Message
from email.utils import parsedate_to_datetime


@dataclass(frozen=True)
class LoadedEmail:
    message_id: str
    subject: str
    body: str
    received_date: str | None = None


class ImapEmailSource:
    def __init__(
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        mailbox: str = "INBOX",
        sender_hint: str = "arxiv",
    ) -> None:
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.mailbox = mailbox
        self.sender_hint = sender_hint

    def load_latest(self, limit: int = 5, target_date: str | None = None) -> list[LoadedEmail]:
        if not self.username or not self.password:
            raise ValueError("缺少 QQ 邮箱用户名或授权码")
        with imaplib.IMAP4_SSL(self.host, self.port) as client:
            client.login(self.username, self.password)
            select_status, select_data = client.select(encode_mailbox_name(self.mailbox))
            if select_status != "OK":
                detail = _format_imap_response(select_data)
                raise RuntimeError(
                    f"无法选择 IMAP 文件夹: {self.mailbox}. "
                    f"服务器返回: {detail}. 请先运行 paper-pilot mailboxes, 并把 config.yaml 中的 email.mailbox 改成实际返回的文件夹名."
                )
            criteria = f'(FROM "{self.sender_hint}")' if self.sender_hint else "ALL"
            status, data = client.search(None, criteria)
            if status != "OK":
                raise RuntimeError("IMAP 搜索邮件失败")
            ids = data[0].split()[-limit:] if data and data[0] else []
            if not ids and self.sender_hint:
                status, data = client.search(None, "ALL")
                if status != "OK":
                    raise RuntimeError("IMAP 搜索邮件失败")
                ids = data[0].split()[-limit:] if data and data[0] else []
            loaded: list[LoadedEmail] = []
            for message_id in reversed(ids):
                fetch_status, fetch_data = client.fetch(message_id, "(RFC822)")
                if fetch_status != "OK":
                    continue
                for item in fetch_data:
                    if not isinstance(item, tuple):
                        continue
                    message = message_from_bytes(item[1])
                    received_date = _message_date(message)
                    if target_date is not None and received_date != target_date:
                        continue
                    loaded.append(
                        LoadedEmail(
                            message_id=message_id.decode("ascii", errors="ignore"),
                            subject=_decode_subject(message.get("Subject", "")),
                            body=_message_body(message),
                            received_date=received_date,
                        )
                    )
            return loaded

    def load(self) -> str:
        emails = self.load_latest(limit=1)
        return emails[0].body if emails else ""

    def list_mailboxes(self) -> list[str]:
        if not self.username or not self.password:
            raise ValueError("缺少 QQ 邮箱用户名或授权码")
        with imaplib.IMAP4_SSL(self.host, self.port) as client:
            client.login(self.username, self.password)
            status, data = client.list()
            if status != "OK":
                raise RuntimeError("IMAP 获取文件夹列表失败")
            return [decode_mailbox_name(item) for item in data if isinstance(item, bytes)]


def _format_imap_response(data: list[bytes] | tuple[bytes, ...] | None) -> str:
    if not data:
        return ""
    parts = []
    for item in data:
        if isinstance(item, bytes):
            parts.append(item.decode("utf-8", errors="replace"))
        else:
            parts.append(str(item))
    return "; ".join(parts)


def decode_mailbox_name(raw: bytes) -> str:
    text = raw.decode("ascii", errors="replace")
    matches = re.findall(r'"([^"]*)"', text)
    encoded = matches[-1] if matches else text.rsplit(" ", 1)[-1]
    return _decode_modified_utf7(encoded)


def encode_mailbox_name(name: str) -> bytes:
    return _encode_modified_utf7(name).encode("ascii")


def _encode_modified_utf7(value: str) -> str:
    output: list[str] = []
    buffer: list[str] = []
    for char in value:
        if 0x20 <= ord(char) <= 0x7E:
            if buffer:
                output.append(_encode_non_ascii("".join(buffer)))
                buffer = []
            output.append("&-" if char == "&" else char)
        else:
            buffer.append(char)
    if buffer:
        output.append(_encode_non_ascii("".join(buffer)))
    return "".join(output)


def _encode_non_ascii(value: str) -> str:
    encoded = base64.b64encode(value.encode("utf-16-be")).decode("ascii")
    return f"&{encoded.rstrip('=').replace('/', ',')}-"


def _decode_modified_utf7(value: str) -> str:
    output: list[str] = []
    index = 0
    while index < len(value):
        if value[index] != "&":
            output.append(value[index])
            index += 1
            continue
        end = value.find("-", index)
        if end == -1:
            output.append(value[index:])
            break
        token = value[index + 1 : end]
        if token == "":
            output.append("&")
        else:
            padded = token.replace(",", "/")
            padded += "=" * ((4 - len(padded) % 4) % 4)
            output.append(base64.b64decode(padded).decode("utf-16-be"))
        index = end + 1
    return "".join(output)


def _decode_subject(value: str) -> str:
    parts = decode_header(value)
    decoded: list[str] = []
    for content, charset in parts:
        if isinstance(content, bytes):
            decoded.append(content.decode(charset or "utf-8", errors="replace"))
        else:
            decoded.append(content)
    return "".join(decoded)


def _message_date(message: Message) -> str | None:
    raw_date = message.get("Date", "")
    if not raw_date:
        return None
    try:
        return parsedate_to_datetime(raw_date).date().isoformat()
    except (TypeError, ValueError, IndexError, OverflowError):
        return None


def _message_body(message: Message) -> str:
    if message.is_multipart():
        for part in message.walk():
            content_type = part.get_content_type()
            disposition = part.get("Content-Disposition", "")
            if content_type == "text/plain" and "attachment" not in disposition.lower():
                payload = part.get_payload(decode=True)
                if isinstance(payload, bytes):
                    return payload.decode(part.get_content_charset() or "utf-8", errors="replace")
    payload = message.get_payload(decode=True)
    if isinstance(payload, bytes):
        return payload.decode(message.get_content_charset() or "utf-8", errors="replace")
    return str(message.get_payload())
