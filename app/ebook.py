"""电子书转换（不依赖 Calibre 的那部分）。

思路：电子书里绝大多数格式本质是「zip 容器 + XHTML 正文 + OPF 元数据」。
读：epub / docx / pdf / html / txt / fb2 自己解析；
写：epub / txt / txtz / html / zip / htmlz / oeb / rtf / docx / pdf / jpg / png 自己生成。
剩下 azw3 mobi lit lrf pdb pmlz rb snb tcr 这些专有或已废弃的二进制格式，
交给 Calibre 的 ebook-convert（装了就用，没装就明确报错）。
"""
from __future__ import annotations

import html as _html
import re
import time
import uuid
import zipfile
from pathlib import Path

TEXT_IN = {".txt", ".text", ".md"}
HTML_IN = {".html", ".htm", ".xhtml"}
OWN_READ = TEXT_IN | HTML_IN | {".epub", ".docx", ".pdf", ".fb2", ".zip", ".oeb"}
OWN_WRITE = {"epub", "txt", "txtz", "html", "zip", "htmlz", "oeb", "rtf", "docx", "pdf", "jpg", "png"}
CALIBRE_ONLY = {"azw3", "azw", "mobi", "prc", "lit", "lrf", "pdb", "pmlz", "pml", "rb", "snb",
                "tcr", "cbz", "cbr", "cb7", "cbc", "chm", "djvu"}


class EbookError(Exception):
    pass


def _read_text(p: Path) -> str:
    for enc in ("utf-8-sig", "utf-8", "gbk", "big5", "latin-1"):
        try:
            return p.read_text(encoding=enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return p.read_bytes().decode("utf-8", "replace")


def _html_to_paras(s: str) -> list[str]:
    s = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", s)
    s = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</h[1-6]>|</li>", "\n", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = _html.unescape(s)
    return [ln.strip() for ln in s.splitlines() if ln.strip()]


def _paras_to_html(paras: list[str]) -> str:
    return "\n".join(f"<p>{_html.escape(p)}</p>" for p in paras)


# ---------------- 读 ----------------
def _read_epub(p: Path) -> tuple[str, list[str], bytes | None]:
    with zipfile.ZipFile(p) as z:
        names = z.namelist()
        opf = next((n for n in names if n.lower().endswith(".opf")), None)
        title, order, cover = p.stem, [], None
        if opf:
            opf_xml = z.read(opf).decode("utf-8", "replace")
            m = re.search(r"<dc:title[^>]*>(.*?)</dc:title>", opf_xml, re.S | re.I)
            if m:
                title = _html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip() or title
            base = opf.rsplit("/", 1)[0] + "/" if "/" in opf else ""
            for item in re.finditer(r"<item\b[^>]*>", opf_xml, re.I):
                tag = item.group(0)
                href = re.search(r'href="([^"]+)"', tag)
                if not href:
                    continue
                media = re.search(r'media-type="([^"]+)"', tag)
                mt = media.group(1).lower() if media else ""
                if "image" in mt and ("cover" in tag.lower() or cover is None):
                    full = (base + href.group(1)).replace("\\", "/")
                    if full in names and cover is None:
                        cover = z.read(full)
            for itemref in re.finditer(r'<itemref\b[^>]*idref="([^"]+)"', opf_xml, re.I):
                for item in re.finditer(r"<item\b[^>]*>", opf_xml, re.I):
                    tag = item.group(0)
                    if f'id="{itemref.group(1)}"' not in tag:
                        continue
                    href = re.search(r'href="([^"]+)"', tag)
                    if href:
                        order.append((base + href.group(1)).replace("\\", "/"))
            if not order:
                order = [n for n in names if n.lower().endswith((".xhtml", ".html", ".htm"))]
        paras: list[str] = []
        for name in order:
            if name not in names:
                continue
            try:
                paras.extend(_html_to_paras(z.read(name).decode("utf-8", "replace")))
            except Exception:  # noqa: BLE001
                continue
        if not paras:
            raise EbookError("EPUB 里没读到正文")
        return title, paras, cover


def _read_docx(p: Path) -> tuple[str, list[str], None]:
    with zipfile.ZipFile(p) as z:
        xml = z.read("word/document.xml").decode("utf-8", "replace")
    paras = []
    for pm in re.finditer(r"(?s)<w:p\b.*?</w:p>", xml):
        chunk = pm.group(0)
        texts = [t.group(1) for t in re.finditer(r"(?s)<w:t[^>]*>(.*?)</w:t>", chunk)]
        line = _html.unescape("".join(texts)).strip()
        if line:
            paras.append(line)
    if not paras:
        raise EbookError("DOCX 里没读到正文")
    return p.stem, paras, None


def _read_pdf(p: Path, pymupdf) -> tuple[str, list[str], None]:
    doc = pymupdf.open(p)
    paras: list[str] = []
    for page in doc:
        for line in page.get_text().splitlines():
            if line.strip():
                paras.append(line.strip())
    doc.close()
    if not paras:
        raise EbookError("PDF 里没有可提取的文字（可能是扫描件）")
    return p.stem, paras, None


def _read_fb2(p: Path) -> tuple[str, list[str], None]:
    xml = _read_text(p)
    title = p.stem
    m = re.search(r"(?is)<book-title>(.*?)</book-title>", xml)
    if m:
        title = _html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip() or title
    paras = []
    for pm in re.finditer(r"(?is)<p\b[^>]*>(.*?)</p>", xml):
        line = _html.unescape(re.sub(r"<[^>]+>", "", pm.group(1))).strip()
        if line:
            paras.append(line)
    if not paras:
        raise EbookError("FB2 里没读到正文")
    return title, paras, None


def read_book(src: Path, pymupdf=None) -> tuple[str, list[str], bytes | None]:
    ext = src.suffix.lower()
    if ext in TEXT_IN:
        text = _read_text(src)
        return src.stem, [ln for ln in text.splitlines() if ln.strip()], None
    if ext in HTML_IN:
        return src.stem, _html_to_paras(_read_text(src)), None
    if ext == ".epub":
        return _read_epub(src)
    if ext == ".docx":
        return _read_docx(src)
    if ext == ".fb2":
        return _read_fb2(src)
    if ext == ".pdf":
        if pymupdf is None:
            raise EbookError("PDF 输入需要 PyMuPDF")
        return _read_pdf(src, pymupdf)
    raise EbookError(f"{ext} 需要 Calibre 才能读取")


# ---------------- 写 ----------------
def _write_epub(title: str, paras: list[str], cover: bytes | None, dst: Path) -> None:
    book_id = str(uuid.uuid4())
    chapter = "\n".join(f"<p>{_html.escape(p)}</p>" for p in paras)
    xhtml = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<html xmlns="http://www.w3.org/1999/xhtml"><head><meta charset="utf-8"/>'
        f"<title>{_html.escape(title)}</title></head><body><h1>{_html.escape(title)}</h1>"
        f"{chapter}</body></html>"
    )
    has_cover = cover is not None
    manifest_cover = ('<item id="cover-img" href="cover.jpg" media-type="image/jpeg"/>' if has_cover else "")
    guide_cover = ('<reference type="cover" href="cover.xhtml" title="Cover"/>' if has_cover else "")
    cover_xhtml = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<html xmlns="http://www.w3.org/1999/xhtml"><head><meta charset="utf-8"/>'
        '<title>Cover</title></head><body><div><img src="cover.jpg" alt="cover"/></div></body></html>'
    )
    opf = f"""<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid">
 <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
  <dc:identifier id="bookid">urn:uuid:{book_id}</dc:identifier>
  <dc:title>{_html.escape(title)}</dc:title>
  <dc:language>zh</dc:language>
  <meta property="dcterms:modified">{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}</meta>
 </metadata>
 <manifest>
  <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>
  <item id="text" href="text.xhtml" media-type="application/xhtml+xml"/>
  {manifest_cover}
 </manifest>
 <spine>
  {'<itemref idref="cover"/>' if has_cover else ''}
  <itemref idref="text"/>
 </spine>
 <guide>{guide_cover}</guide>
</package>"""
    if has_cover:
        opf = opf.replace('<item id="text"', '<item id="cover" href="cover.xhtml" media-type="application/xhtml+xml"/>\n  <item id="text"', 1)
    nav = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">'
        f"<head><meta charset=\"utf-8\"/><title>{_html.escape(title)}</title></head><body>"
        f'<nav epub:type="toc"><ol><li><a href="text.xhtml">{_html.escape(title)}</a></li></ol></nav>'
        "</body></html>"
    )
    container = """<?xml version="1.0" encoding="utf-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
 <rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>"""
    with zipfile.ZipFile(dst, "w") as z:
        # mimetype 必须是第一项且不压缩
        z.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml", container, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/content.opf", opf, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/nav.xhtml", nav, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/text.xhtml", xhtml, compress_type=zipfile.ZIP_DEFLATED)
        if has_cover:
            z.writestr("OEBPS/cover.xhtml", cover_xhtml, compress_type=zipfile.ZIP_DEFLATED)
            z.writestr("OEBPS/cover.jpg", cover, compress_type=zipfile.ZIP_DEFLATED)


def _write_html(title: str, paras: list[str], dst: Path) -> None:
    dst.write_text(
        "<!DOCTYPE html><html><head><meta charset='utf-8'>"
        f"<title>{_html.escape(title)}</title></head><body><h1>{_html.escape(title)}</h1>"
        f"{_paras_to_html(paras)}</body></html>",
        encoding="utf-8",
    )


def _write_txt(paras: list[str], dst: Path) -> None:
    dst.write_text("\n".join(paras), encoding="utf-8")


def _rtf_escape(s: str) -> str:
    out = []
    for ch in s:
        if ch in "\\{}":
            out.append("\\" + ch)
        elif ord(ch) < 128:
            out.append(ch)
        else:
            code = ord(ch)
            if code > 32767:
                code -= 65536
            out.append(f"\\u{code}?")
    return "".join(out)


def _write_rtf(title: str, paras: list[str], dst: Path) -> None:
    body = "".join(f"\\pard {_rtf_escape(p)}\\par\n" for p in paras)
    header = (r"{\rtf1\ansi\deff0{\fonttbl{\f0 SimSun;}}"
              "\\viewkind4\\uc1\\f0\\fs22 ")
    dst.write_text(header + f"\\pard\\qc\\b\\fs36 {_rtf_escape(title)}\\b0\\fs22\\par\\par\n"
                   + body + "}", encoding="ascii", errors="ignore")


def _write_docx(title: str, paras: list[str], dst: Path) -> None:
    def p(text: str, bold: bool = False) -> str:
        rpr = "<w:rPr><w:b/></w:rPr>" if bold else ""
        return (f'<w:p><w:r>{rpr}<w:t xml:space="preserve">{_html.escape(text)}</w:t></w:r></w:p>')

    document = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
                + p(title, True) + "".join(p(x) for x in paras)
                + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/></w:sectPr></w:body></w:document>')
    content_types = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                     '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                     '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                     '<Default Extension="xml" ContentType="application/xml"/>'
                     '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                     "</Types>")
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            "</Relationships>")
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", rels)
        z.writestr("word/document.xml", document)


def _write_zip_html(title: str, paras: list[str], dst: Path, inner: str, index_name: str) -> None:
    page = ("<!DOCTYPE html><html><head><meta charset='utf-8'>"
            f"<title>{_html.escape(title)}</title></head><body><h1>{_html.escape(title)}</h1>"
            f"{_paras_to_html(paras)}</body></html>")
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(index_name, page)
        if inner == "oeb":
            opf = (f'<?xml version="1.0" encoding="utf-8"?><package xmlns="http://www.idpf.org/2007/opf" '
                   f'version="2.0" unique-identifier="id"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
                   f'<dc:title>{_html.escape(title)}</dc:title></metadata><manifest>'
                   f'<item id="t" href="{index_name}" media-type="text/html"/></manifest>'
                   f'<spine><itemref idref="t"/></spine></package>')
            z.writestr("content.opf", opf)


def _write_fb2(title: str, paras: list[str], dst: Path) -> None:
    body = "\n".join(f"<p>{_html.escape(p)}</p>" for p in paras)
    dst.write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<FictionBook xmlns="http://www.gribuser.ru/xml/fictionbook/2.0">'
        f"<description><title-info><book-title>{_html.escape(title)}</book-title></title-info></description>"
        f"<body><section><title><p>{_html.escape(title)}</p></title>{body}</section></body>"
        "</FictionBook>",
        encoding="utf-8",
    )


def write_book(target: str, title: str, paras: list[str], cover: bytes | None, dst: Path,
               pymupdf=None, py_pdf_writer=None) -> None:
    target = target.lower()
    if target == "epub":
        _write_epub(title, paras, cover, dst)
    elif target == "fb2":
        _write_fb2(title, paras, dst)
    elif target == "txt":
        _write_txt(paras, dst)
    elif target == "txtz":
        with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("index.txt", "\n".join(paras))
    elif target in ("html", "htm"):
        _write_html(title, paras, dst)
    elif target == "zip":            # 站点把这一项写作 HTML（zip 包 HTML）
        _write_zip_html(title, paras, dst, "html", "index.html")
    elif target == "htmlz":
        _write_zip_html(title, paras, dst, "html", "index.html")
    elif target == "oeb":
        _write_zip_html(title, paras, dst, "oeb", "index.html")
    elif target == "rtf":
        _write_rtf(title, paras, dst)
    elif target in ("docx", "doc"):
        if target == "doc":
            # .doc 是二进制老格式，写不出来就别写；塞 docx 数据进去会误导人
            raise EbookError("doc（Word 97 二进制）需要 LibreOffice，请改选 docx 或 rtf")
        _write_docx(title, paras, dst)
    elif target == "pdf":
        if py_pdf_writer is None:
            raise EbookError("电子书转 PDF 需要 PyMuPDF")
        py_pdf_writer("\n".join(paras), dst)
    elif target in ("jpg", "jpeg", "png"):
        _write_cover_image(title, paras, cover, dst)
    else:
        raise EbookError(f"{target} 需要 Calibre")


def _write_cover_image(title: str, paras: list[str], cover: bytes | None, dst: Path) -> None:
    """电子书转图片：有封面就出封面，没有就把标题+开头几行排成一张卡片。"""
    from PIL import Image, ImageDraw, ImageFont
    import io

    if cover:
        try:
            im = Image.open(io.BytesIO(cover))
            im.load()
            im.convert("RGB").save(dst)
            return
        except Exception:  # noqa: BLE001
            pass
    font_path = next((f for f in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simsun.ttc",
                                 r"C:\Windows\Fonts\msyhbd.ttc") if Path(f).exists()), None)
    W, H = 1000, 1400
    img = Image.new("RGB", (W, H), (250, 248, 244))
    d = ImageDraw.Draw(img)
    d.rectangle([40, 40, W - 40, H - 40], outline=(180, 170, 155), width=3)
    f_title = ImageFont.truetype(font_path, 54) if font_path else ImageFont.load_default()
    f_body = ImageFont.truetype(font_path, 26) if font_path else ImageFont.load_default()
    y = 150
    for line in _wrap(title, 16)[:3]:
        d.text((W // 2, y), line, font=f_title, fill=(40, 36, 32), anchor="mm")
        y += 74
    y += 60
    for line in paras[:16]:
        d.text((90, y), line[:34], font=f_body, fill=(70, 66, 60))
        y += 46
        if y > H - 120:
            break
    img.save(dst)


def _wrap(text: str, n: int) -> list[str]:
    return [text[i:i + n] for i in range(0, len(text), n)] or [text]
