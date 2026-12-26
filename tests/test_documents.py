"""The kinds of documents people really have. Each must give the right facts, or a clear reason why not."""

import io
import uuid
import zipfile
from datetime import date

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from haq.api import app
from haq.documents import Unreadable, read
from haq.reader import read as understand

LINES = ["Dear Customer, Rs 2,000.00 debited from", "A/c XX1234 on 18-12-26 to Rahul Sharma", "via UPI. Txn failed. Ref 635212345678"]
TEXT = "\n".join(LINES)


def picture(bg="white", fg="black", size=40, width=1000):
    img = Image.new("RGB", (width, size * 6), bg)
    for i, line in enumerate(LINES):
        ImageDraw.Draw(img).text((size // 2, size // 2 + i * int(size * 1.5)), line, fg, ImageFont.load_default(size))
    return img


def save(img, fmt="PNG", **extra):
    out = io.BytesIO()
    img.save(out, fmt, **extra)
    return out.getvalue()


def sideways():
    exif = Image.Exif()
    exif[0x0112] = 6
    return save(picture().rotate(90, expand=True), "JPEG", exif=exif)


def word():
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("word/document.xml", "<w:document>" + "".join(f"<w:p><w:t>{x}</w:t></w:p>" for x in LINES) + "</w:document>")
    return out.getvalue()


def text_pdf():
    body = "BT /F1 12 Tf 40 700 Td " + " 0 -18 Td ".join(f"({x}) Tj" for x in LINES) + " ET"
    parts = ["<</Type/Catalog/Pages 2 0 R>>", "<</Type/Pages/Kids[3 0 R]/Count 1>>",
             "<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
             f"<</Length {len(body)}>>stream\n{body}\nendstream", "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    return ("%PDF-1.4\n" + "".join(f"{i} 0 obj{p}endobj\n" for i, p in enumerate(parts, 1)) + "trailer<</Root 1 0 R>>\n%%EOF").encode()


EMAIL = ("From: bank@example.com\r\nTo: me@example.com\r\nDate: Fri, 18 Dec 2026 10:00:00 +0530\r\nSubject: UPI alert\r\n"
         "MIME-Version: 1.0\r\nContent-Type: text/html; charset=utf-8\r\n\r\n<html><style>p{}</style><p>" + TEXT + "</p></html>").encode()

GOOD = {
    "screenshot": lambda: save(picture()), "dark mode": lambda: save(picture("#111", "#eee")),
    "chat bubble": lambda: save(picture("#0b6b4a", "white")), "small screenshot": lambda: save(picture(size=15, width=380)),
    "transparent": lambda: save(picture().convert("RGBA")), "webp": lambda: save(picture(), "WEBP"), "sideways photo": sideways,
    "tilted photo": lambda: save(picture().rotate(4, expand=True, fillcolor="#ddd").filter(ImageFilter.GaussianBlur(1.2)), "JPEG", quality=60),
    "upside down": lambda: save(picture().rotate(180)), "pdf": text_pdf, "scanned pdf": lambda: save(picture(), "PDF"),
    "word": word, "text": lambda: TEXT.encode(), "utf-16 text": lambda: TEXT.encode("utf-16"), "email": lambda: EMAIL,
}


@pytest.mark.parametrize("name", GOOD)
def test_facts_survive(name):
    r = understand(read(GOOD[name]()).text.replace("\n", " "), date(2026, 12, 23))
    assert (r.kind, r.amount_paise, r.event_date, r.party, r.reference) == (
        "upi_transfer", 2000_00, date(2026, 12, 18), "Rahul Sharma", "635212345678")


def test_doubtful_numbers_are_reported():
    blurred = picture(size=16, width=420).filter(ImageFilter.GaussianBlur(1.3))
    try:
        d = read(save(blurred))
    except Unreadable:
        return  # refusing is fine; guessing silently is not
    assert "635212345678" in d.text or d.doubtful


def test_iphone_photo():
    pytest.importorskip("pillow_heif").register_heif_opener()
    assert "Rahul Sharma" in read(save(picture(), "HEIF", quality=80)).text


def test_email_gives_its_date():
    assert read(EMAIL).received_on == date(2026, 12, 18)


def test_long_document_keeps_the_money_part():
    d = read(("Terms and conditions apply to this account.\n" * 300 + TEXT + "\n" + "Please visit our branch.\n" * 300).encode())
    assert d.trimmed and len(d.text) < 400 and "Rahul Sharma" in d.text


def bomb():
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", "a" * 50_000_000)
    return out.getvalue()


@pytest.mark.parametrize("data", [b"", b"  ", b"\x00\x01\x02\xff" * 500, b"%PDF-1.7 broken", b"PK\x03\x04broken", save(Image.new("RGB", (400, 400), "white")),
                                  save(Image.effect_noise((600, 600), 90)), bomb(), b"\x89PNG\r\n\x1a\nbroken"])
def test_bad_files_get_a_clear_reason(data):
    with pytest.raises(Unreadable) as e:
        read(data)
    assert len(str(e.value)) > 15


def test_upload():
    web = TestClient(app, headers={"X-Workspace": str(uuid.uuid4())})
    out = web.post("/api/documents", files={"file": ("statement.pdf", text_pdf())}).json()
    assert out["kind"] == "pdf" and not out["scanned"] and "Rahul Sharma" in out["text"]
    assert web.post("/api/documents", files={"file": ("x.exe", b"MZ\x00\x01\x02" * 99)}).status_code == 415
