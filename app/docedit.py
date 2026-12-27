"""在线文档编辑器：把文件读成可编辑 HTML，再把编辑结果存回去。

对应站点 /document/edit/（引擎码 80030 载入 / 80031 保存）。
站点声明支持的输入：html doc docx xls xlsx ppt pptx txt rtf odt ods odp。
docx / xlsx / pptx / odt / ods / odp 都是 zip+XML，自己解即可；
doc / xls / ppt 是 OLE 二进制老格式，交给 LibreOffice 先转成 html 再载入。
"""
from __future__ import annotations

import html as _html
import os
import re
import shutil
import zipfile
from pathlib import Path

from ebook import EbookError, _html_to_paras, _read_docx, _read_text, read_book


def _esc(s: str) -> str:
    return _html.escape(s, quote=False)


def _paras_html(paras: list[str], title: str = "") -> str:
    body = "\n".join(f"<p>{_esc(p)}</p>" for p in paras)
    head = f"<h1>{_esc(title)}</h1>\n" if title else ""
    return head + body


# ---------- ODF（odt / ods / odp）----------
def _odf_xml(p: Path) -> str:
    with zipfile.ZipFile(p) as z:
        return z.read("content.xml").decode("utf-8", "replace")


def _odt_to_html(p: Path) -> str:
    xml = _odf_xml(p)
    out = []
    for m in re.finditer(r"(?s)<text:(h|p)\b[^>]*>(.*?)</text:\1>", xml):
        kind, chunk = m.group(1), m.group(2)
        text = _html.unescape(re.sub(r"<[^>]+>", "", chunk)).strip()
        if not text:
            out.append("<p>&nbsp;</p>")
            continue
        out.append(f"<h2>{_esc(text)}</h2>" if kind == "h" else f"<p>{_esc(text)}</p>")
    return "\n".join(out) or "<p></p>"


def _ods_to_html(p: Path) -> str:
    xml = _odf_xml(p)
    rows = []
    for rm in re.finditer(r"(?s)<table:table-row\b[^>]*>(.*?)</table:table-row>", xml):
        cells = []
        for cm in re.finditer(r"(?s)<table:table-cell\b[^>]*>(.*?)</table:table-cell>", rm.group(1)):
            txt = _html.unescape(re.sub(r"<[^>]+>", " ", cm.group(1))).strip()
            cells.append(f"<td>{_esc(txt)}</td>")
        if cells:
            rows.append("<tr>" + "".join(cells) + "</tr>")
    if not rows:
        return "<p></p>"
    return '<table border="1" style="border-collapse:collapse">' + "".join(rows) + "</table>"


def _odp_to_html(p: Path) -> str:
    xml = _odf_xml(p)
    pages = []
    for pm in re.finditer(r"(?s)<draw:page\b[^>]*>(.*?)</draw:page>", xml):
        lines = [_html.unescape(re.sub(r"<[^>]+>", "", m)).strip()
                 for m in re.findall(r"(?s)<text:p\b[^>]*>(.*?)</text:p>", pm.group(1))]
        lines = [ln for ln in lines if ln]
        if lines:
            pages.append("<hr/>" + "".join(f"<p>{_esc(ln)}</p>" for ln in lines))
    return "".join(pages) or "<p></p>"


# ---------- OOXML（docx / xlsx / pptx）----------
def _docx_to_html(p: Path) -> str:
    title, paras, _ = _read_docx(p)
    return _paras_html(paras)


def _xlsx_to_html(p: Path) -> str:
    with zipfile.ZipFile(p) as z:
        names = z.namelist()
        shared = []
        if "xl/sharedStrings.xml" in names:
            sx = z.read("xl/sharedStrings.xml").decode("utf-8", "replace")
            for m in re.finditer(r"(?s)<si>(.*?)</si>", sx):
                shared.append(_html.unescape(re.sub(r"<[^>]+>", "", m.group(1))))
        sheets = sorted(n for n in names if re.match(r"xl/worksheets/sheet\d+\.xml$", n))
        parts = []
        for name in sheets:
            xml = z.read(name).decode("utf-8", "replace")
            rows = []
            for rm in re.finditer(r"(?s)<row\b[^>]*>(.*?)</row>", xml):
                cells = []
                for cm in re.finditer(r"(?s)<c\b([^>]*)>(.*?)</c>", rm.group(1)):
                    attrs, chunk = cm.group(1), cm.group(2)
                    vm = re.search(r"(?s)<v>(.*?)</v>", chunk)
                    val = vm.group(1) if vm else ""
                    if 't="s"' in attrs and val.isdigit():
                        idx = int(val)
                        val = shared[idx] if idx < len(shared) else ""
                    else:
                        tm = re.search(r"(?s)<is>.*?<t[^>]*>(.*?)</t>", chunk)
                        if tm:
                            val = _html.unescape(tm.group(1))
                    cells.append(f"<td>{_esc(val)}</td>")
                if cells:
                    rows.append("<tr>" + "".join(cells) + "</tr>")
            if rows:
                parts.append(f"<p><b>{_esc(Path(name).stem)}</b></p>"
                             '<table border="1" style="border-collapse:collapse">'
                             + "".join(rows) + "</table>")
        return "".join(parts) or "<p></p>"


def _pptx_to_html(p: Path) -> str:
    with zipfile.ZipFile(p) as z:
        slides = sorted((n for n in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)),
                        key=lambda n: int(re.search(r"(\d+)", Path(n).stem).group(1)))
        parts = []
        for i, name in enumerate(slides, 1):
            xml = z.read(name).decode("utf-8", "replace")
            lines = [_html.unescape(m) for m in re.findall(r"(?s)<a:t>(.*?)</a:t>", xml)]
            lines = [ln.strip() for ln in lines if ln.strip()]
            if lines:
                parts.append(f"<h2>第 {i} 页</h2>" + "".join(f"<p>{_esc(x)}</p>" for x in lines))
        return "".join(parts) or "<p></p>"


def _rtf_to_html(p: Path) -> str:
    raw = p.read_bytes().decode("latin-1")
    # \uNNNN? 反解成字符，其余控制字去掉
    def uni(m):
        code = int(m.group(1))
        if code < 0:
            code += 65536
        return chr(code)

    raw = re.sub(r"\\u(-?\d+)\?", uni, raw)
    raw = re.sub(r"\\'([0-9a-fA-F]{2})", lambda m: bytes([int(m.group(1), 16)]).decode("latin-1"), raw)
    raw = re.sub(r"\\par\b", "\n", raw)
    raw = re.sub(r"\{\\\*?[^{}]*\}", " ", raw)
    raw = re.sub(r"\\[a-zA-Z]+-?\d* ?", "", raw)
    raw = raw.replace("{", "").replace("}", "")
    paras = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    return _paras_html(paras)


def _html_inner(path: Path) -> str:
    text = _read_text(path)
    m = re.search(r"(?is)<body[^>]*>(.*?)</body>", text)
    inner = m.group(1) if m else text
    return inner.strip() or "<p></p>"


def _office_legacy_to_html(src: Path) -> str:
    """doc / xls / ppt：让 LibreOffice 先转成 html，再当普通 html 载入。"""
    try:
        import engines
    except Exception as e:  # noqa: BLE001
        raise EbookError(f"载入 {src.suffix} 需要 libreoffice 模块：{e}")
    if not engines.SOFFICE:
        raise EbookError(
            f"{src.suffix} 是 Office 97 二进制老格式，需要 LibreOffice 才能解析（未安装）；"
            f"也可以先另存为 {src.suffix}x 再载入"
        )
    tmpdir = src.parent / f".ed_{os.getpid()}"
    tmpdir.mkdir(parents=True, exist_ok=True)
    try:
        if src.suffix.lower() == ".xls":     # 表格：转 CSV 再铺成表格
            out_path = tmpdir / (src.stem + ".csv")
            engines.office_convert(src, out_path)
            rows = [ln.split(",") for ln in out_path.read_text(encoding="utf-8", errors="replace").splitlines()]
            body = "".join("<tr>" + "".join(f"<td>{_esc(c)}</td>" for c in r) + "</tr>\n" for r in rows)
            return f'<table border="1" style="border-collapse:collapse">{body}</table>'
        # 文档/演示：转纯文本，再按段落铺开，避免 LibreOffice 的 HTML 导出一堆字体样式
        out_path = tmpdir / (src.stem + ".txt")
        engines.office_convert(src, out_path)
        raw = out_path.read_bytes()
        for enc in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
            try:
                plain = raw.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        else:
            plain = raw.decode("utf-8", "replace")
        paras = [l for l in plain.splitlines() if l.strip()]
        return _paras_html(paras) or "<p></p>"
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def load_as_html(src: Path, pymupdf=None) -> tuple[str, str]:
    """返回 (html 正文, 说明用的来源类型)。"""
    ext = src.suffix.lower()
    if ext in (".html", ".htm", ".xhtml"):
        text = _read_text(src)
        m = re.search(r"(?is)<body[^>]*>(.*?)</body>", text)
        inner = m.group(1) if m else text
        return inner.strip() or "<p></p>", "html"
    if ext in (".txt", ".text", ".md", ".markdown", ".csv"):
        paras = [ln for ln in _read_text(src).splitlines()]
        return _paras_html([p for p in paras if p.strip()]) or "<p></p>", "text"
    if ext == ".docx":
        return _docx_to_html(src), "docx"
    if ext == ".xlsx":
        return _xlsx_to_html(src), "xlsx"
    if ext == ".pptx":
        return _pptx_to_html(src), "pptx"
    if ext == ".odt":
        return _odt_to_html(src), "odt"
    if ext == ".ods":
        return _ods_to_html(src), "ods"
    if ext == ".odp":
        return _odp_to_html(src), "odp"
    if ext == ".rtf":
        return _rtf_to_html(src), "rtf"
    if ext == ".pdf":
        if pymupdf is None:
            raise EbookError("PDF 载入需要 PyMuPDF")
        title, paras, _ = read_book(src, pymupdf)
        return _paras_html(paras), "pdf"
    if ext in (".doc", ".xls", ".ppt"):
        return _office_legacy_to_html(src), ext.lstrip(".")
    if ext == ".epub":
        title, paras, _ = read_book(src)
        return _paras_html(paras, title), "epub"
    raise EbookError(f"不支持载入 {ext or '(无扩展名)'}")


def save_as(html_text: str, target: str, dst: Path, pymupdf=None, pdf_writer=None,
            docx_writer=None) -> None:
    target = target.lower()
    if target in ("html", "htm"):
        dst.write_text(
            "<!DOCTYPE html><html><head><meta charset='utf-8'>"
            "<title>document</title></head><body>" + html_text + "</body></html>",
            encoding="utf-8")
        return
    paras = _html_to_paras(html_text)
    if target == "txt":
        dst.write_text("\n".join(paras), encoding="utf-8")
    elif target == "md":
        dst.write_text("\n\n".join(paras), encoding="utf-8")
    elif target == "pdf":
        if pdf_writer is None:
            raise EbookError("保存为 PDF 需要 PyMuPDF")
        pdf_writer("\n".join(paras), dst)
    elif target == "docx":
        if docx_writer is None:
            raise EbookError("保存为 DOCX 需要内置电子书模块")
        docx_writer("document", paras, None, dst)
    else:
        raise EbookError(f"保存为 {target} 不支持")
