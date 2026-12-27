"""aconvert 复刻版 · 本地服务（仅标准库 + 上面两个模块）。

前端不发送 multipart：文件用原始字节 POST /api/upload 落盘，
再用 JSON 提交任务，避免 cgi 模块在 Python 3.13+ 被移除的问题。
"""
from __future__ import annotations

import base64
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import threading
import traceback
import uuid
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

APP = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("ACONVERT_HOME") or APP.parent)
UPLOADS = ROOT / "work" / "uploads"
OUTPUTS = ROOT / "work" / "outputs"
STATIC = APP / "static"
for d in (UPLOADS, OUTPUTS):
    d.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(APP))
import formats  # noqa: E402
import engines  # noqa: E402

JOBS: dict[str, dict] = {}
LOCK = threading.Lock()


def coverage_map() -> dict:
    """逐格式实测结果（work/coverage.json，由 work/audit_cover.py 生成）。

    界面据此把「实测可用」和「缺引擎」分开显示，避免把没接引擎的格式画成可用。
    """
    for cand in (ROOT / "work" / "coverage.json", APP / "static" / "coverage.json"):
        try:
            if cand.exists():
                return json.loads(cand.read_text("utf-8"))
        except Exception:
            continue
    return {}
POOL = ThreadPoolExecutor(max_workers=max(2, (os.cpu_count() or 4) // 2))

def T(tid, name, cat, engine, params=None, multi=False):
    return {"id": tid, "name": name, "category": cat, "engine": engine,
            "params": params or [], "multi": multi}


TOOLS = [
    # 视频 / 音频
    T("video_split", "视频切割", "video", "ffmpeg_split",
      [{"n": "startposition", "label": "开始时间", "type": "text", "def": "00:00:00", "hint": "hh:mm:ss"},
       {"n": "duration", "label": "时长", "type": "text", "def": "00:00:01", "hint": "hh:mm:ss"}]),
    T("audio_split", "音频切割", "audio", "ffmpeg_split",
      [{"n": "startposition", "label": "开始时间", "type": "text", "def": "00:00:00"},
       {"n": "duration", "label": "时长", "type": "text", "def": "00:00:01"}]),
    T("video_merge", "视频合并", "video", "media_merge", multi=True),
    T("audio_merge", "音频合并", "audio", "media_merge", multi=True),
    T("video_compress", "视频压缩", "video", "ffmpeg_compress",
      [{"n": "conversiontype", "label": "方式", "type": "select", "def": "0",
        "options": [("0", "无损压缩（仅换容器）"), ("1", "降低视频码率"), ("2", "按 CRF 重编码")]},
       {"n": "compressoption1", "label": "目标码率 kbps", "type": "text", "def": "60"},
       {"n": "compressoption2", "label": "CRF 值", "type": "text", "def": "28"}]),
    T("audio_compress", "音频压缩", "audio", "ffmpeg_compress",
      [{"n": "conversiontype", "label": "方式", "type": "select", "def": "1",
        "options": [("1", "降低音频码率"), ("0", "无损（仅换容器）")]},
       {"n": "compressoption1", "label": "目标码率 kbps", "type": "text", "def": "60"}]),
    T("video_extract", "提取轨道", "video", "ffmpeg_extract",
      [{"n": "codectype", "label": "提取", "type": "select", "def": "0",
        "options": [("0", "音频"), ("1", "视频"), ("2", "字幕")]}]),
    T("audio_extract", "提取音频", "audio", "ffmpeg_extract",
      [{"n": "codectype", "label": "提取", "type": "hidden", "def": "0"}]),
    T("video_rotate", "视频旋转/翻转", "video", "ffmpeg_rotate",
      [{"n": "transposition", "label": "变换", "type": "select", "def": "2",
        "options": [("0", "垂直翻转"), ("1", "水平翻转"), ("2", "顺时针 90°"), ("3", "逆时针 90°"),
                    ("4", "顺时针 90° + 垂直翻转"), ("5", "逆时针 90° + 垂直翻转"),
                    ("6", "顺时针 90° + 水平翻转"), ("7", "逆时针 90° + 水平翻转")]}]),
    T("video_crop", "画面裁剪", "video", "ffmpeg_crop",
      [{"n": "cropleft", "label": "左偏移", "type": "number", "def": "0"},
       {"n": "croptop", "label": "上偏移", "type": "number", "def": "0"},
       {"n": "cropwidth", "label": "宽", "type": "number", "def": ""},
       {"n": "cropheight", "label": "高", "type": "number", "def": ""}]),
    T("video_pad", "加边框", "video", "ffmpeg_pad",
      [{"n": "padtop", "label": "上", "type": "number", "def": "0"},
       {"n": "padright", "label": "右", "type": "number", "def": "0"},
       {"n": "padbottom", "label": "下", "type": "number", "def": "0"},
       {"n": "padleft", "label": "左", "type": "number", "def": "0"},
       {"n": "padcolor", "label": "颜色", "type": "text", "def": "#000000"}]),
    # 图片
    T("image_resize", "图片缩放", "image", "magick_resize",
      [{"n": "resizetype", "label": "方式", "type": "select", "def": "0",
        "options": [("0", "按像素"), ("1", "按百分比")]},
       {"n": "fitwith", "label": "尺寸基准", "type": "select", "def": "0",
        "options": [("0", "宽和高"), ("1", "仅宽"), ("2", "仅高")]},
       {"n": "customwidth", "label": "宽", "type": "number", "def": ""},
       {"n": "customheight", "label": "高", "type": "number", "def": ""},
       {"n": "custompercent", "label": "百分比", "type": "number", "def": ""},
       {"n": "preserveaspect", "label": "保持比例", "type": "checkbox", "def": "1"}]),
    T("image_rotate", "图片旋转/翻转", "image", "magick_rotate",
      [{"n": "rotatetype", "label": "方式", "type": "select", "def": "0",
        "options": [("0", "旋转"), ("1", "垂直翻转"), ("2", "水平翻转")]},
       {"n": "rotatedegree", "label": "角度", "type": "text", "def": "90"}]),
    T("image_compress", "图片压缩", "image", "magick_compress",
      [{"n": "quality", "label": "质量 0-100", "type": "number", "def": "60"}]),
    T("image_crop", "图片裁剪", "image", "magick_crop",
      [{"n": "cropleft", "label": "左偏移", "type": "number", "def": "0"},
       {"n": "croptop", "label": "上偏移", "type": "number", "def": "0"},
       {"n": "cropwidth", "label": "宽", "type": "number", "def": ""},
       {"n": "cropheight", "label": "高", "type": "number", "def": ""}]),
    T("image_merge", "图片拼接", "image", "image_merge",
      [{"n": "mergetype", "label": "方向", "type": "select", "def": "0",
        "options": [("0", "纵向"), ("1", "横向"), ("2", "重叠")]}], multi=True),
    # PDF
    T("pdf_merge", "PDF 合并", "pdf", "pdf_merge", multi=True),
    T("pdf_split", "PDF 拆分", "pdf", "pdf_split",
      [{"n": "pages", "label": "页码范围", "type": "text", "def": "1-end", "hint": "如 1-3,5"}]),
    T("pdf_rotate", "PDF 旋转", "pdf", "pdf_rotate",
      [{"n": "pages", "label": "页码范围", "type": "text", "def": "1-end"}]),
    T("pdf_lock", "PDF 加密", "pdf", "pdf_lock",
      [{"n": "userpassword", "label": "打开密码", "type": "text", "def": ""},
       {"n": "ownerpassword", "label": "所有者密码", "type": "text", "def": ""}]),
    T("pdf_unlock", "PDF 解密", "pdf", "pdf_unlock",
      [{"n": "userpassword", "label": "当前密码", "type": "text", "def": ""}]),
    T("pdf_compress", "PDF 压缩", "pdf", "pdf_compress"),
    T("pdf_extract", "PDF 内容提取", "pdf", "pdf_extract",
      [{"n": "extractiontype", "label": "提取", "type": "select", "def": "1",
        "options": [("1", "文本"), ("2", "图片"), ("3", "字体"), ("4", "附件")]}]),
]
TOOL_IDS = {t["id"] for t in TOOLS}


def tool_payload() -> list[dict]:
    return TOOLS


def safe_name(name: str) -> str:
    name = unquote(name or "file")
    name = re.sub(r"[\\/:*?\"<>|\r\n]+", "_", name).strip() or "file"
    return name[:120]


def orig_stem(p: Path) -> str:
    """去掉上传时加的 12 位 id 前缀，产物用回原文件名。"""
    return re.sub(r"^[0-9a-f]{12}_", "", p.stem)


def _docx_writer():
    """给文档编辑器用的 DOCX 写出函数。"""
    def write(title: str, paras: list[str], cover, dst: Path) -> None:
        import ebook

        ebook.write_book("docx", title, paras, cover, dst)

    return write


def out_dir(job_id: str) -> Path:
    d = OUTPUTS / job_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def execute(job_id: str) -> None:
    with LOCK:
        job = JOBS[job_id]
        job["status"] = "running"
    try:
        srcs = [UPLOADS / f for f in job["files"]]
        od = out_dir(job_id)
        opts = job["opts"]
        kind = job["kind"]

        if kind == "convert":
            cat, target = job["category"], job["target"]
            if cat in ("video", "audio"):
                dst = od / (orig_stem(srcs[0]) + "." + target)
                engines.convert_media(srcs[0], dst, opts)
            elif cat in ("image", "icon"):
                dst = od / (orig_stem(srcs[0]) + "." + target)
                if cat == "icon":
                    engines.make_icon(srcs[0], dst, opts.get("icontype", "1"))
                else:
                    engines.convert_image(srcs[0], dst, opts)
            elif cat == "pdf":
                dst = od / (orig_stem(srcs[0]) + "." + target)
                if target == "pdf":
                    engines.pdf_op(srcs, dst, "compress", opts)
                elif target in ("txt", "html", "htm"):
                    engines.pdf_extract_text(srcs[0], dst, opts)
                elif target in ("jpg", "jpeg", "png", "tiff", "bmp", "pnm", "pcx", "gif", "webp"):
                    engines.pdf_render(srcs[0], dst)
                elif target in ("docx", "rtf", "odt", "doc"):
                    engines.pdf_to_doc(srcs[0], dst, target)
                else:
                    engines.office_convert(srcs[0], dst)
            elif cat == "document":
                dst = od / (orig_stem(srcs[0]) + "." + target)
                engines.convert_document(srcs[0], dst, opts)
            elif cat == "ebook":
                dst = od / (orig_stem(srcs[0]) + "." + target)
                engines.ebook_convert(srcs[0], dst, opts)
            elif cat == "archive":
                dst = od / (orig_stem(srcs[0]) + "." + target)
                engines.make_archive(srcs, dst)
            elif cat == "webpage":
                dst = od / ("page." + target.lower())
                engines.url_to_file(opts.get("url", ""), dst)
            else:
                raise engines.Unsupported(f"未实现分类 {cat}")
            engines.check_magic(dst, target if cat != "webpage" else dst.suffix.lstrip("."))
            job["result"] = dst.name

        elif kind == "quick":
            dst = engines.quick_convert(srcs[0], od, job["target"], opts)
            engines.check_magic(dst, dst.suffix.lstrip("."))
            job["result"] = dst.name

        elif kind == "tool":
            tid = job["tool"]
            engine = next(t["engine"] for t in TOOLS if t["id"] == tid)
            src, od_ = srcs[0], od
            if engine == "media_merge":
                ext = src.suffix
                dst = od_ / ("merged" + ext)
                engines.media_merge(srcs, dst)
            elif engine.startswith("ffmpeg_"):
                op = engine.split("_", 1)[1]
                ext = src.suffix if op != "extract" else (".m4a" if str(opts.get("codectype")) == "0" else src.suffix)
                dst = od_ / (f"{orig_stem(src)}_{op}{ext}")
                if op == "compress":
                    dst = od_ / (f"{orig_stem(src)}_compressed{src.suffix}")
                engines.ffmpeg_op(src, dst, op, opts)
            elif engine.startswith("magick_"):
                op = engine.split("_", 1)[1]
                dst = od_ / (f"{orig_stem(src)}_{op}{src.suffix if src.suffix else '.png'}")
                engines.magick_op(src, dst, op, opts)
            elif engine == "image_merge":
                dst = od_ / ("merged" + (src.suffix or ".png"))
                engines.image_merge(srcs, dst, opts.get("mergetype", "0"))
            elif engine.startswith("pdf_"):
                op = engine.split("_", 1)[1]
                dst = od_ / (f"{orig_stem(src)}_{op}.pdf")
                res = engines.pdf_op(srcs, dst, op, opts)
                if res == "text":
                    dst = dst.with_suffix(".txt")
                elif res == "fonts":
                    dst = dst.with_suffix(".txt")
                elif res.startswith("images"):
                    files = sorted(p.name for p in od_.glob("*.png"))
                    job["result"] = files
                    job["status"] = "done"
                    return
                elif res == "attachments":
                    job["result"] = [p.name for p in od_.iterdir() if p.is_file()]
                    job["status"] = "done"
                    return
            else:
                raise engines.Unsupported(f"未实现工具引擎 {engine}")
            job["result"] = dst.name

        job["status"] = "done"
        # 兜底：产物为空一律算失败，不交付空文件（见过 PDF→TXT 抽不到文字却返回 done 的情况）
        res = job.get("result")
        if isinstance(res, str) and dst.exists() and dst.stat().st_size == 0:
            job["status"] = "error"
            job["error"] = f"转换结果是空文件（0 字节）：{res}。源文件里可能没有可提取的内容"
            job["result"] = None
    except engines.Unsupported as e:
        job["status"] = "error"
        job["error"] = str(e)
    except Exception as e:  # noqa: BLE001
        job["status"] = "error"
        job["error"] = f"{type(e).__name__}: {e}"
        job["trace"] = traceback.format_exc()[-2000:]
    finally:
        with LOCK:
            JOBS[job_id]["updated"] = True


class Handler(BaseHTTPRequestHandler):
    server_version = "aconvert-desktop/1.0"

    def log_message(self, fmt, *args):  # 静音，只写文件
        pass

    # ---------- helpers ----------
    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _file(self, path: Path, download: bool = False):
        if not path.exists():
            self._json({"error": "not found", "path": str(path)}, 404)
            return
        ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(path.stat().st_size))
        # 本地页面随时会被改，别让 WebView2/浏览器拿缓存的旧版
        if not download and ctype.startswith(("text/", "application/javascript", "image/svg")):
            self.send_header("Cache-Control", "no-store, must-revalidate")
            self.send_header("Pragma", "no-cache")
        if download:
            # RFC 5987：filename* 必须百分号编码，否则中文名会让 header 编码失败断连
            ascii_name = path.name.encode("ascii", "ignore").decode() or "download"
            self.send_header(
                "Content-Disposition",
                f'attachment; filename="{ascii_name}"; filename*=UTF-8\'\'{quote(path.name)}')
        self.end_headers()
        with open(path, "rb") as f:
            shutil.copyfileobj(f, self.wfile)

    # ---------- routes ----------
    def do_GET(self):
        u = urlparse(self.path)
        p = u.path
        q = parse_qs(u.query)
        if p == "/api/config":
            self._json({
                "categories": formats.CATEGORIES,
                "caps": engines.capabilities(),
                "availability": engines.availability(),
                "coverage": coverage_map(),
                "tools": tool_payload(),
                "params": {
                    "video_sizes": formats.VIDEO_SIZES,
                    "video_bitrates": formats.VIDEO_BITRATES,
                    "frame_rates": formats.FRAME_RATES,
                    "video_aspects": formats.VIDEO_ASPECTS,
                    "video_audio_bitrates": formats.AUDIO_BITRATES_10,
                    "audio_bitrates": formats.AUDIO_BITRATES_10,
                    "audio_sample_rates": formats.AUDIO_SAMPLE_RATES,
                    "image_size_modes": formats.IMAGE_SIZE_MODES,
                    "ebook_fonts": formats.EBOOK_FONTS,
                    "icon_types": formats.ICON_TYPES,
                    "ocr_langs": formats.OCR_LANGS,
                    "ocr_ready": bool(engines.TESSERACT),
                    "ocr_lang_count": len(engines.ocr_langs()),
                    "web_setting_types": formats.WEB_SETTING_TYPES,
                    "web_page_sizes": formats.WEB_PAGE_SIZES,
                    "web_orientation": formats.WEB_ORIENTATION,
                    "qformat_groups": engines.QFORMAT_GROUPS,
                },
            })
            return
        if p.startswith("/api/jobs/"):
            jid = unquote(p.rsplit("/", 1)[-1])
            job = JOBS.get(jid)
            if not job:
                self._json({"error": "no such job"}, 404)
                return
            out = {k: v for k, v in job.items() if k not in ("trace",)}
            self._json(out)
            return
        if p == "/api/reveal":
            jid = (q.get("job") or [""])[0]
            name = safe_name((q.get("name") or [""])[0])
            target = (OUTPUTS / jid / name)
            if not target.exists():
                self._json({"error": "not found"}, 404)
                return
            if sys.platform == "win32":
                subprocess.Popen(["explorer", "/select,", str(target)])
            self._json({"ok": True, "path": str(target)})
            return
        if p == "/api/download":
            jid = (q.get("job") or [""])[0]
            name = (q.get("name") or [""])[0]
            self._file(OUTPUTS / jid / safe_name(name), download=True)
            return
        if p == "/api/doc/load":
            fid = (q.get("id") or [""])[0]
            src = UPLOADS / safe_name(fid)
            if not src.exists():
                self._json({"error": "上传的文件不存在"}, 404)
                return
            try:
                import docedit

                html_text, kind = docedit.load_as_html(
                    src, engines.pymupdf if engines.HAS_PYMUPDF else None)
                self._json({"html": html_text, "kind": kind})
            except Exception as e:  # noqa: BLE001
                self._json({"error": str(e)}, 400)
            return
        # static
        if p in ("/machine", "/machine/"):
            self._file(STATIC / "machine.html")
            return
        if p in ("/forge", "/forge/"):
            self._file(STATIC / "forge.html")
            return
        rel = p.lstrip("/") or "index.html"
        target = (STATIC / rel).resolve()
        if not str(target).startswith(str(STATIC.resolve())) or not target.exists():
            target = STATIC / "index.html"
        self._file(target)

    def do_POST(self):
        u = urlparse(self.path)
        p, q = u.path, parse_qs(u.query)
        if p == "/api/upload":
            name = safe_name((q.get("name") or ["file"])[0])
            fid = uuid.uuid4().hex[:12]
            dest = UPLOADS / f"{fid}_{name}"
            length = int(self.headers.get("Content-Length") or 0)
            with open(dest, "wb") as f:
                remaining = length
                while remaining > 0:
                    chunk = self.rfile.read(min(1024 * 1024, remaining))
                    if not chunk:
                        break
                    f.write(chunk)
                    remaining -= len(chunk)
            self._json({"id": dest.name, "size": dest.stat().st_size})
            return
        if p == "/api/jobs":
            n = int(self.headers.get("Content-Length") or 0)
            data = json.loads(self.rfile.read(n) or b"{}")
            jid = uuid.uuid4().hex[:12]
            spec = {"id": jid, "status": "queued", "kind": data.get("kind", "convert"),
                    "category": data.get("category"), "target": data.get("target"),
                    "tool": data.get("tool"), "opts": data.get("opts", {}),
                    "files": data.get("files", []), "created": True}
            with LOCK:
                JOBS[jid] = spec
            POOL.submit(execute, jid)
            self._json({"id": jid})
            return
        if p == "/api/doc/save":
            n = int(self.headers.get("Content-Length") or 0)
            data = json.loads(self.rfile.read(n) or b"{}")
            html_text = data.get("html") or ""
            target = (data.get("format") or "html").lower()
            stem = orig_stem(Path(safe_name(data.get("name") or "document"))) or "document"
            jid = uuid.uuid4().hex[:12]
            dst = out_dir(jid) / f"{stem}.{'html' if target == 'htm' else target}"
            try:
                import docedit

                docedit.save_as(html_text, target, dst,
                                engines.pymupdf if engines.HAS_PYMUPDF else None,
                                engines.text_to_pdf, _docx_writer())
                self._json({"job": jid, "name": dst.name})
            except Exception as e:  # noqa: BLE001
                self._json({"error": str(e)}, 400)
            return
        # ---- Base64（站点 /document/base/）----
        if p == "/api/text/base64":
            n = int(self.headers.get("Content-Length") or 0)
            data = json.loads(self.rfile.read(n) or b"{}")
            mode = (data.get("mode") or "encode").lower()
            text = data.get("text") or ""
            try:
                import texttools

                out = texttools.base64_decode(text) if mode == "decode" else texttools.base64_encode(text)
                self._json({"text": out, "mode": mode, "chars": len(out)})
            except Exception as e:  # noqa: BLE001
                self._json({"error": str(e)}, 400)
            return
        # ---- 大小写（站点 /document/case/）----
        if p == "/api/text/case":
            n = int(self.headers.get("Content-Length") or 0)
            data = json.loads(self.rfile.read(n) or b"{}")
            try:
                import texttools

                out = texttools.convert_case(data.get("text") or "", data.get("mode") or "")
                self._json({"text": out, "mode": data.get("mode"), "chars": len(out)})
            except Exception as e:  # noqa: BLE001
                self._json({"error": str(e)}, 400)
            return
        # ---- 图片编辑器存图（站点 /image/edit/ 的 Download）----
        if p == "/api/img/save":
            n = int(self.headers.get("Content-Length") or 0)
            data = json.loads(self.rfile.read(n) or b"{}")
            b64 = data.get("data") or ""
            if "," in b64:
                b64 = b64.split(",", 1)[1]
            fmt = (data.get("format") or "png").lower().lstrip(".")
            if fmt not in ("png", "jpg", "jpeg", "webp"):
                self._json({"error": f"不支持的图片格式 {fmt}"}, 400)
                return
            ext = "jpg" if fmt == "jpeg" else fmt
            stem = orig_stem(Path(safe_name(data.get("name") or "image"))) or "image"
            stem = re.sub(r"\.(png|jpe?g|gif|bmp|webp|svg|tiff?|avif)$", "", stem, flags=re.I)
            jid = uuid.uuid4().hex[:12]
            dst = out_dir(jid) / f"{stem}_edited.{ext}"
            try:
                raw = base64.b64decode(b64, validate=True)
                head = raw[:16]
                ok = {b"png": head.startswith(b"\x89PNG"), b"jpg": head.startswith(b"\xff\xd8\xff"),
                      b"webp": head[:4] == b"RIFF" and head[8:12] == b"WEBP"}
                if not ok.get(ext, True):
                    raise ValueError("画布数据不是有效的图片，浏览器可能没画出来")
                dst.write_bytes(raw)
                self._json({"job": jid, "name": dst.name, "bytes": len(raw)})
            except Exception as e:  # noqa: BLE001
                self._json({"error": str(e)}, 400)
            return
        self._json({"error": "not found"}, 404)


def main():
    port = int(os.environ.get("ACONVERT_PORT", "8770"))
    caps = engines.capabilities()
    print("=" * 58)
    print(" aconvert 本地复刻版")
    print("=" * 58)
    for k, v in caps.items():
        room = "✓" if v else "✗"
        print(f"  {room} {k:10} {v if isinstance(v, str) else ''}")
    print("=" * 58)
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}/"
    print(f"  {url}")
    if "--no-browser" not in sys.argv:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("bye")


if __name__ == "__main__":
    main()




