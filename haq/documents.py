"""Turns whatever a person has (PDF, photo, screenshot, email, Word or text file) into text they can check."""

import difflib
import email
import email.policy
import html
import io
import re
import threading
import zipfile
from dataclasses import dataclass
from datetime import date

from PIL import Image, ImageOps, ImageStat
from pydantic import BaseModel

MAX_FILE = 5 * 1024 * 1024
MAX_PAGES = 5
MAX_TEXT = 4000
MAX_PIXELS = 50_000_000
_one_at_a_time = threading.Semaphore(1)  # image reading is heavy, and PDFium is not safe to share between threads


class Unreadable(Exception):
    """Carries a message written for the user."""

    def __init__(self, message: str, code: int = 422):
        super().__init__(message)
        self.code = code


class Document(BaseModel):
    text: str
    kind: str  # pdf, image, email, word, text
    scanned: bool = False  # read from a picture, so characters can be wrong
    trimmed: bool = False
    doubtful: list[str] = []  # numbers read from a picture without enough certainty
    received_on: date | None = None


def read(data: bytes) -> Document:
    """Decide by content, never by file name."""
    if len(data) > MAX_FILE:
        raise Unreadable("That file is over 5 MB. Try a smaller one.", 413)
    if not data.strip():
        raise Unreadable("That file is empty.")
    if not _one_at_a_time.acquire(timeout=20):
        raise Unreadable("Haq is busy reading other files. Try again in a moment, or paste the text.", 503)
    try:
        if b"%PDF-" in data[:1024]:
            doc = _pdf(data)
        elif data[:4] == b"PK\x03\x04":
            doc = _word(data)
        elif (img := _open_image(data)) is not None:
            text, unsure = _picture(img)
            doc = Document(text=text, kind="image", scanned=True, doubtful=unsure)
        else:
            doc = _plain(data)
    finally:
        _one_at_a_time.release()
    doc.text = _tidy(doc.text)
    if len(doc.text) < 5:
        raise Unreadable("No text found in that file. Try a clearer photo, or paste the text.")
    if len(doc.text) > 1500:
        doc.text, doc.trimmed = _focus(doc.text)
    doc.doubtful = [x for x in doc.doubtful if x in doc.text]
    return doc


def _tidy(text: str) -> str:
    lines = (re.sub(r"[ \t\xa0]+", " ", x).strip() for x in text.replace("\r", "\n").replace("\x0c", "\n").split("\n"))
    return "\n".join(x for x in lines if x)


_MONEY_LINE = re.compile(
    r"₹|\b(?:rs|inr|rupees|refund\w*|revers\w+|debited|credited|deducted|failed|failure|declined|unsuccessful|pending|"
    r"utr|rrn|upi)\b", re.I)


def _focus(text: str) -> tuple[str, bool]:
    """Keep the lines about money, each with its neighbours. Long documents are mostly footers and terms."""
    lines = text.split("\n")
    keep = {j for i, x in enumerate(lines) if _MONEY_LINE.search(x) for j in (i - 1, i, i + 1) if 0 <= j < len(lines)}
    short = "\n".join(lines[i] for i in sorted(keep)) or text
    short = short[:MAX_TEXT]
    return short, short != text


# Pictures

def _open_image(data: bytes) -> Image.Image | None:
    try:
        import pillow_heif
        pillow_heif.register_heif_opener()
    except ImportError:
        pass  # iPhone photos then need converting first
    try:
        img = Image.open(io.BytesIO(data), formats=("PNG", "JPEG", "WEBP", "HEIF"))
        if img.width * img.height > MAX_PIXELS:
            raise Unreadable("That image is too large. Crop it to the message.", 413)
        img.load()
        return img
    except (OSError, ValueError, KeyError, SyntaxError, Image.DecompressionBombError):
        return None


def _picture(img: Image.Image) -> tuple[str, list[str]]:
    img = ImageOps.exif_transpose(img)  # phones store photos sideways with a note saying which way is up
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        img = Image.alpha_composite(Image.new("RGBA", img.size, "white"), img)
    img = ImageOps.autocontrast(img.convert("L"), cutoff=1)
    if ImageStat.Stat(img).mean[0] < 110:  # dark mode
        img = ImageOps.invert(img)
    scale = min(3.0, 1600 / max(img.width, 1))
    if scale > 1.05 or scale < 0.8:
        img = img.resize((max(1, round(img.width * scale)), max(1, round(img.height * scale))), Image.Resampling.LANCZOS)
    img = _straighten(img)
    words, sure = _ocr(img)
    best = img
    if sure < 55:  # probably sideways or upside down with no note
        for turn in (90, 270, 180):
            turned = img.rotate(turn, expand=True, fillcolor=255)
            other, better = _ocr(turned)
            if better > sure:
                words, sure, best = other, better, turned
            if sure >= 70:
                break
    if sure < 50:
        raise Unreadable("That picture is too unclear to read safely. Try a sharper one, or paste the text.")
    unsure = _check_numbers(best, words)
    lines: dict[tuple, list[str]] = {}
    for w in words:
        lines.setdefault(w.line, []).append(w.text)
    return "\n".join(" ".join(x) for x in lines.values()), unsure


@dataclass
class Word:
    text: str
    sure: float
    line: tuple

    @property
    def number(self) -> bool:
        return sum(c.isdigit() for c in self.text) >= 3


SURE = 86  # in tests, misread numbers scored below 80 and correct ones above 90


def _check_numbers(img: Image.Image, words: list[Word]) -> list[str]:
    """A wrong digit ruins a complaint, so read weak numbers again at another size and report any still in doubt."""
    weak = [w for w in words if w.number and w.sure < SURE]
    if weak:
        again = [w for w in _ocr(img.resize((max(1, img.width // 2), max(1, img.height // 2)), Image.Resampling.LANCZOS))[0]
                 if w.number]
        for w in weak:
            alike = [a for a in again if difflib.SequenceMatcher(None, a.text, w.text).ratio() > 0.75]
            if alike and (top := max(alike, key=lambda a: a.sure)).sure > w.sure:
                w.text, w.sure = top.text, top.sure
    return list(dict.fromkeys(w.text.strip(".,;:") for w in weak if w.sure < SURE))


def _straighten(img: Image.Image) -> Image.Image:
    """Undo a small tilt: text lines are level when row brightness varies the most."""
    small = img.copy()
    small.thumbnail((700, 700))

    def score(angle: float) -> float:
        rows = small.rotate(angle, fillcolor=255).resize((1, small.height), Image.Resampling.BOX)
        return ImageStat.Stat(rows).var[0]

    near = max(range(-8, 9, 2), key=score)
    best = max((near + a / 2 for a in range(-3, 4)), key=score)
    return img if abs(best) < 0.5 or score(best) < score(0) * 1.1 else img.rotate(best, expand=True, fillcolor=255,
                                                                                   resample=Image.Resampling.BICUBIC)


def _ocr(img: Image.Image) -> tuple[list[Word], float]:
    import pytesseract

    try:
        d = pytesseract.image_to_data(img, timeout=45, output_type=pytesseract.Output.DICT, config="--psm 6")
    except pytesseract.TesseractNotFoundError:
        raise Unreadable("Reading pictures needs Tesseract, which isn't installed on this server. Paste the text instead.",
                         503) from None
    except (RuntimeError, pytesseract.TesseractError, OSError):
        raise Unreadable("Could not read that picture. Paste the text instead.", 503) from None
    words = [Word(t, float(d["conf"][i]), (d["block_num"][i], d["par_num"][i], d["line_num"][i]))
             for i, t in enumerate(d["text"]) if t.strip() and float(d["conf"][i]) >= 0]
    total = sum(len(w.text) for w in words)
    return words, sum(w.sure * len(w.text) for w in words) / total if total else 0


# Files

def _pdf(data: bytes) -> Document:
    import pypdfium2 as pdfium

    try:
        pdf = pdfium.PdfDocument(data)
    except pdfium.PdfiumError as e:
        if "password" in str(e).lower():
            raise Unreadable("That PDF is locked with a password. Open it, copy the part about the payment and paste it here. "
                             "Never share the password.") from None
        raise Unreadable("That PDF is damaged or not a real PDF. Try downloading it again.") from None
    try:
        pages = [pdf[i] for i in range(min(len(pdf), MAX_PAGES))]
        text = "\n".join(p.get_textpage().get_text_range() for p in pages)
        if len(text.strip()) >= 30:
            return Document(text=text, kind="pdf", trimmed=len(pdf) > MAX_PAGES)
        shots, unsure = [], []
        for p in pages[:2]:  # a scan: read the picture of each page
            w, h = p.get_size()
            text, weak = _picture(p.render(scale=min(2.5, 2400 / max(w, h, 1))).to_pil())
            shots.append(text)
            unsure += weak
        return Document(text="\n".join(shots), kind="pdf", scanned=True, doubtful=unsure, trimmed=len(pdf) > 2)
    except pdfium.PdfiumError:
        raise Unreadable("Could not read that PDF. Copy the text and paste it here.") from None
    finally:
        pdf.close()


def _word(data: bytes) -> Document:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z, z.open("word/document.xml") as f:
            xml = f.read(4_000_001)  # read a set amount, whatever size the file claims to be
    except (KeyError, zipfile.BadZipFile, NotImplementedError, RuntimeError, OSError, EOFError):
        raise Unreadable(_KINDS, 415) from None
    if len(xml) > 4_000_000:
        raise Unreadable("That Word file is too long. Paste the part about the payment.", 413)
    body = re.sub(r"</w:p>|<w:br\b[^>]*>", "\n", xml.decode("utf-8", "replace"))
    return Document(text=html.unescape(re.sub(r"<[^>]*>", "", body)), kind="word")


_KINDS = "Haq can read PDF, Word, email and text files, and photos or screenshots."


def _plain(data: bytes) -> Document:
    if re.match(rb"(?:[A-Za-z][A-Za-z0-9-]*:[^\n]*\r?\n(?:[ \t][^\n]*\r?\n)*){3,}\r?\n", data) and re.search(
            rb"^(?:from|subject|date):", data[:20_000], re.I | re.M):
        return _email(data)
    for code in ("utf-16",) if data[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "cp1252"):
        try:
            text = data.decode(code)
        except UnicodeDecodeError:
            continue
        odd = sum(not (c.isprintable() or c.isspace()) for c in text)
        if odd <= len(text) * 0.02:
            page = re.search(r"<(?:html|body|div|p)\b", text[:3000], re.I)
            return Document(text=_strip_html(text) if page else text, kind="text")
    raise Unreadable(_KINDS, 415)


def _strip_html(text: str) -> str:
    text = re.sub(r"<(script|style|head)\b.*?</\1\s*>", " ", text, flags=re.S | re.I)
    return html.unescape(re.sub(r"<[^>]*>", " ", re.sub(r"<(?:br|/p|/div|/tr|/li|/h\d)\b[^>]*>", "\n", text, flags=re.I)))


def _email(data: bytes) -> Document:
    msg = email.message_from_bytes(data, policy=email.policy.default)
    try:
        part = msg.get_body(("plain", "html"))
        body = part.get_content() if part else ""
        if part and part.get_content_type() == "text/html":
            body = _strip_html(body)
    except (KeyError, LookupError, ValueError, AttributeError):
        raise Unreadable("Could not read that email. Copy the text and paste it here.") from None
    try:
        sent = msg["date"].datetime.date() if msg["date"] else None
    except (AttributeError, ValueError, TypeError):
        sent = None
    return Document(text=f"{msg.get('subject', '')}\n{body}", kind="email", received_on=sent)
