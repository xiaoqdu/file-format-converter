"""引擎层：把 aconvert 的 9 类转换映射到本地工具。

原则：能力不足时明确报 unsupported，不产出假的成功结果。
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
import tarfile
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
# 打包成 exe 后 __file__ 在临时解包目录里，外部引擎按 ACONVERT_HOME 找（由启动器指到 exe 所在目录）
ROOT = Path(os.environ.get("ACONVERT_HOME") or APP_DIR.parent)
BIN = ROOT / "bin"


# ---------------- 工具定位 ----------------
def _find(names: list[str], extra_dirs: list[Path]) -> str | None:
    for n in names:
        p = shutil.which(n)
        if p:
            # Windows 自带的 convert.exe 不是 ImageMagick
            if n == "convert" and not p.lower().startswith(str(BIN).lower()):
                continue
            return p
    for d in extra_dirs:
        for n in names:
            for cand in (d / n, d / f"{n}.exe"):
                if cand.exists():
                    return str(cand)
    return None


FFMPEG = _find(["ffmpeg"], [Path(r"C:\ffmpeg\bin"), BIN / "ffmpeg"])
FFPROBE = _find(["ffprobe"], [Path(r"C:\ffmpeg\bin"), BIN / "ffmpeg"])
MAGICK = _find(
    ["magick"],
    [BIN / "imagemagick", BIN / "ImageMagick", Path(r"C:\Program Files\ImageMagick-7.1.2-Q16-HDRI")],
)
SOFFICE = _find(
    ["soffice"],
    [
        BIN / "lo" / "program",          # MSI 管理安装解包出来的绿色版（无需管理员权限）
        Path(r"C:\Program Files\LibreOffice\program"),
        Path(r"C:\Program Files (x86)\LibreOffice\program"),
    ],
)
EBOOK_CONVERT = _find(
    ["ebook-convert"],
    [
        BIN / "calibre" / "Calibre Portable" / "Calibre",   # 便携版解包位置
        BIN / "calibre" / "Calibre",
        Path(r"C:\Program Files\Calibre2"),
    ],
)
WIMLIB = _find(
    ["wimlib-imagex"],
    [BIN / "wimlib", Path(r"C:\Program Files\wimlib"), Path(r"C:\Program Files (x86)\wimlib")],
)
TESSERACT = _find(
    ["tesseract"],
    [
        BIN / "ocr" / "Library" / "bin",     # conda-forge 包解出来的（自带 125 种语言）
        Path(r"C:\Program Files\Tesseract-OCR"),
        Path(r"C:\Program Files (x86)\Tesseract-OCR"),
    ],
)
TESSDATA = next(
    (p for p in (BIN / "ocr" / "share" / "tessdata", Path(r"C:\Program Files\Tesseract-OCR\tessdata") if TESSERACT else None)
     if p and p.is_dir()),
    None,
)
CHROME = _find(
    ["chrome"],
    [
        Path(r"C:\Program Files\Google\Chrome\Application"),
        Path(r"C:\Program Files (x86)\Google\Chrome\Application"),
        Path(os.environ.get("LOCALAPPDATA", "")) / "Google/Chrome/Application",
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application"),
    ],
)

try:
    import pikepdf  # noqa: F401
    HAS_PIKEPDF = True
except Exception:
    HAS_PIKEPDF = False

try:
    import pymupdf  # noqa: F401
    HAS_PYMUPDF = True
except Exception:
    try:
        import fitz as pymupdf  # type: ignore
        HAS_PYMUPDF = True
    except Exception:
        HAS_PYMUPDF = False

try:
    from PIL import Image  # noqa: F401
    HAS_PIL = True
except Exception:
    HAS_PIL = False

try:
    import py7zr
    HAS_PY7ZR = True
except Exception:
    HAS_PY7ZR = False


def capabilities() -> dict:
    return {
        "ffmpeg": FFMPEG,
        "magick": MAGICK,
        "soffice": SOFFICE,
        "calibre": EBOOK_CONVERT,
        "wimlib": WIMLIB,
        "tesseract": TESSERACT,
        "chrome": CHROME,
        "pikepdf": HAS_PIKEPDF,
        "pymupdf": HAS_PYMUPDF,
        "pillow": HAS_PIL,
        "py7zr": HAS_PY7ZR,
    }


# ---------------- 可用性声明 ----------------
# 界面上的「可用 X / Y」和 README 的覆盖表都以 availability() 为准；
# work/audit_cover.py 会把每个目标真跑一遍，和这里逐项对照，不一致就退出码 1。
IMAGE_NO_ENCODER = {
    "rfg": "ImageMagick 没有这个编码器（历史遗留项，无格式定义）",
    "eits": "ImageMagick 没有这个编码器（历史遗留项，无格式定义）",
    "fpx": "FlashPix 无维护中的开源写入器",
    "jbig": "缺 jbigkit，ImageMagick 编不出来",
    "ttf": "字体格式，ImageMagick 只读不写（图片转字体不成立）",
    "woff": "字体格式，ImageMagick 只读不写",
    "woff2": "字体格式，ImageMagick 只读不写",
    "eot": "字体格式，ImageMagick 只读不写",
}
# 文本源（分类页最常用的输入）能自己写出的目标
TEXT_DOC_READY = {"txt", "html", "md", "pdf", "docx", "rtf", "csv", "json", "yaml", "eml",
                  "jpg", "png", "webp", "bmp", "tiff"}
# 这三个只有彼此之间互转（csv↔json↔yaml），纯文本进去还得靠 LibreOffice
TEXT_DOC_PAIRWISE = {"csv", "json", "yaml"}
# 电子书里自己能读写的
EBOOK_READY = {"pdf", "epub", "docx", "fb2", "zip", "htmlz", "oeb",
               "rtf", "txt", "txtz", "jpg", "png"}
EBOOK_NEED_CALIBRE = {"azw3", "lit", "lrf", "mobi", "pdb", "pmlz", "rb", "snb", "tcr"}
PDF_READY_RENDER = {"jpg", "jpeg", "png", "tiff", "bmp", "pnm", "pcx"}
PDF_NEED_SOFFICE = {"docx", "doc", "rtf", "xls", "xlsx", "ppt", "pptx", "xml", "csv",
                    "odt", "ods", "odp", "xps", "swf"}


def availability() -> dict:
    """每个分类：总目标数、当前真能产出的数、产不出来的目标及原因。"""
    import formats

    def entry(cat: str, ready: set[str], why) -> dict:
        c = next(x for x in formats.CATEGORIES if x["id"] == cat)
        tgts = [t[0] if isinstance(t, tuple) else t for t in c["targets"]]
        missing = {}
        for t in tgts:
            if t.lower() not in ready:
                missing[t] = why(t) if callable(why) else why
        return {"total": len(tgts), "ready": len(tgts) - len(missing), "missing": missing}

    all_t = lambda cat: {  # noqa: E731
        (t[0] if isinstance(t, tuple) else t).lower()
        for c in formats.CATEGORIES if c["id"] == cat for t in c["targets"]
    }
    out = {}
    out["video"] = entry("video", all_t("video") if FFMPEG else set(), "未找到 ffmpeg")
    out["audio"] = entry("audio", all_t("audio") if FFMPEG else set(), "未找到 ffmpeg")
    out["image"] = entry("image", all_t("image") - set(IMAGE_NO_ENCODER),
                         lambda t: IMAGE_NO_ENCODER.get(t, "无编码器"))
    out["document"] = entry(
        "document", TEXT_DOC_READY | (TEXT_DOC_SOFFICE if SOFFICE else set()),
        lambda t: "只有 csv/json/yaml 之间能互转，纯文本转它需要 LibreOffice"
        if t.lower() in TEXT_DOC_PAIRWISE
        else ("需要 LibreOffice（未安装）" if not SOFFICE else "LibreOffice 转不出这个目标"))
    pdf_ready = {"pdf", *PDF_READY_RENDER, "txt", "html", "docx", "rtf"}
    pdf_ready |= {"doc", "odt", "xml"} if SOFFICE else set()
    out["pdf"] = entry("pdf", pdf_ready,
                       lambda t: "PSD 只有读取器，没有写入器" if t.lower() == "psd"
                       else ("需要 LibreOffice（未安装）" if not SOFFICE else "LibreOffice 也没有能产出它的导出过滤器"))
    # 有 Calibre 就全部可产（它会接管专有格式），没有就只能用自己写的那些
    ebook_ready = all_t("ebook") if EBOOK_CONVERT else set(EBOOK_READY)
    if SOFFICE:
        ebook_ready = ebook_ready | {"doc"}
    out["ebook"] = entry(
        "ebook", ebook_ready,
        lambda t: f"{t} 需要 Calibre（未安装）" if t.lower() in EBOOK_NEED_CALIBRE
        else "这个格式需要 Calibre 或 LibreOffice")
    has_wim = bool(WIMLIB)
    archive_ready = {"zip", "7z", "tar"} | ({"wim"} if has_wim else set())
    out["archive"] = entry("archive", archive_ready, "wim 需要 wimlib（未安装）")
    out["icon"] = entry("icon", {"ico"} if MAGICK else set(), "需要 ImageMagick")
    out["webpage"] = entry("webpage", {t.lower() for t in ("PDF", "IMG", "PNG")} if CHROME else set(),
                           "需要 Chrome")
    return out


def run(cmd: list[str], timeout: int = 3600, env: dict | None = None) -> tuple[int, str]:
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    p = subprocess.run(
        cmd,
        capture_output=True,
        timeout=timeout,
        creationflags=flags,
        env={**os.environ, **env} if env else None,
    )
    out = (p.stdout or b"").decode("utf-8", "replace") + (p.stderr or b"").decode("utf-8", "replace")
    return p.returncode, out[-4000:]


class Unsupported(Exception):
    pass


# 产物魔数校验：引擎找不到编码器时常常静默改写别的格式，
# 这类"假成功"必须报出来，而不是当成结果交给用户。
MAGIC: dict[str, list[bytes]] = {
    "jpg": [b"\xff\xd8\xff"], "jpeg": [b"\xff\xd8\xff"],
    "png": [b"\x89PNG\r\n\x1a\n"], "gif": [b"GIF87a", b"GIF89a"],
    "bmp": [b"BM"], "dib": [b"BM"],
    "tiff": [b"II*\x00", b"MM\x00*"], "ptif": [b"II*\x00", b"MM\x00*"],
    "webp": [b"RIFF"], "pdf": [b"%PDF"], "epdf": [b"%PDF"],
    "ico": [b"\x00\x00\x01\x00"], "icns": [b"icns"],
    "psd": [b"8BPS"], "jp2": [b"\x00\x00\x00\x0cjP  "], "j2k": [b"\xff\x4f\xff\x51"],
    "j2c": [b"\xff\x4f\xff\x51", b"\x00\x00\x00\x0cjP  "], "exr": [b"v/1\x01"], "dds": [b"DDS "],
    "pcx": [b"\x0a"], "fits": [b"SIMPLE"], "eits": [b"SIMPLE"],
    "woff": [b"wOFF"], "woff2": [b"wOF2"], "ttf": [b"\x00\x01\x00\x00", b"true", b"ttcf"],
    "pnm": [b"P1", b"P2", b"P3", b"P4", b"P5", b"P6"], "ppm": [b"P3", b"P6"],
    "pgm": [b"P2", b"P5"], "pbm": [b"P1", b"P4"], "pam": [b"P7"], "p7": [b"P7"],
    "hdr": [b"#?RADIANCE"], "rad": [b"#?RADIANCE"],
    "xwd": [b"\x00\x00\x00\x64", b"\x00\x00\x00\xe8"],
    "jpt": [b"\x00\x00\x00\x0cjP  "],    "heic": [b"\x00\x00\x00\x1cftypheic", b"\x00\x00\x00\x18ftypheic"],
    "heif": [b"ftypheic", b"ftypmif1", b"ftypheix"],
    "jxr": [b"II\xbc\x01"], "wdp": [b"II\xbc\x01"],
 "zip": [b"PK\x03\x04"], "7z": [b"7z\xbc\xaf\x27\x1c"],
    "mp4": [b"\x00\x00\x00\x18ftyp", b"\x00\x00\x00\x20ftyp", b"ftyp"],
    "mkv": [b"\x1aE\xdf\xa3"], "webm": [b"\x1aE\xdf\xa3"], "ogg": [b"OggS"],
    "flac": [b"fLaC"], "mp3": [b"ID3", b"\xff\xfb", b"\xff\xf3"],
    "wav": [b"RIFF"], "avi": [b"RIFF"], "aiff": [b"FORM"], "au": [b".snd"],
    "rm": [b".RMF"], "swf": [b"FWS", b"CWS", b"ZWS"], "mpg": [b"\x00\x00\x01\xba"],
    "vob": [b"\x00\x00\x01\xba"], "m2ts": [b"G", b"\x47"], "wmv": [b"0&\xb2u"],
    "asf": [b"0&\xb2u"], "mov": [b"\x00\x00\x00\x14ftyp", b"ftyp", b"\x00\x00\x00\x08wide"],
    "m4v": [b"\x00\x00\x00\x18ftyp", b"ftyp"], "ogv": [b"OggS"],
    "flv": [b"FLV"], "ac3": [b"\x0b\x77"], "opus": [b"OpusHead", b"OggS"],
    "amr": [b"#!AMR"], "ra": [b".ra\xfd", b".RMF"], "mka": [b"\x1aE\xdf\xa3"],
    "m4a": [b"\x00\x00\x00\x20ftyp", b"ftyp"], "wma": [b"0&\xb2u"],
    "gif": [b"GIF87a", b"GIF89a"], "ts": [b"\x47"],
}


def check_magic(dst: Path, expect: str | None = None) -> None:
    """产物与目标格式不符时抛 Unsupported。没有魔数定义的格式直接放过。"""
    target = (expect or dst.suffix.lstrip(".")).lower()
    sigs = MAGIC.get(target)
    head = dst.read_bytes()[:16]
    # 通用假成功检测：目标是别的格式，产物却是 PNG/JPEG/GIF 位图
    raster = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"GIF87a", b"GIF89a")
    bitmap_ok = ("jpg", "jpeg", "png", "gif", "apng", "ico", "bmp", "tiff", "webp", "ptif", "dib")
    if any(head.startswith(s) for s in raster) and target not in bitmap_ok:
        raise Unsupported(f"{target} 无可用编码器：引擎把位图数据写成了 {target}，已拒绝")
    if target == "m2ts":
        # M2TS 是 192 字节包，前 4 字节是到达时间戳，同步字节在偏移 4
        if len(head) >= 5 and head[4] == 0x47:
            return
        raise Unsupported(f"产物不是 M2TS（偏移 4 头 {head[4:5]!r}）")
    if not sigs:
        return
    # ISO BMFF 家族（mp4/m4a/m4v/mov）的 ftyp box 长度不固定，按偏移 4 判断
    if target in ("mp4", "m4a", "m4v", "mov") and b"ftyp" in head[3:12]:
        return
    if target in ("heic", "heif") and b"ftyp" in head[:8]:
        return
    if target == "webp" and not head.startswith(b"RIFF"):
        raise Unsupported(f"产物不是 WEBP（实际头 {head[:4]!r}）")
    if any(head.startswith(s) for s in sigs):
        return
    raise Unsupported(
        f"{target} 产物与格式不符（头 {head[:8]!r}），已拒绝"
    )


# ---------------- 视频 / 音频 ----------------
# 目标容器 -> (视频编码器, 音频编码器, 额外参数)
VIDEO_CODECS: dict[str, tuple[str | None, str | None, list[str]]] = {
    "mp4": ("libx264", "aac", ["-movflags", "+faststart", "-pix_fmt", "yuv420p"]),
    "m4v": ("libx264", "aac", ["-pix_fmt", "yuv420p"]),
    "mov": ("libx264", "aac", ["-pix_fmt", "yuv420p"]),
    "mkv": ("libx264", "aac", []),
    "avi": ("mpeg4", "libmp3lame", []),
    "mpg": ("mpeg2video", "mp2", ["-f", "mpeg"]),
    "wmv": ("wmv2", "wmav2", []),
    "asf": ("wmv2", "wmav2", []),
    "flv": ("libx264", "aac", ["-pix_fmt", "yuv420p"]),
    "webm": ("libvpx-vp9", "libopus", ["-b:v", "0", "-crf", "32"]),
    "ogv": ("libtheora", "libvorbis", []),
    "m2ts": ("libx264", "ac3", ["-f", "mpegts", "-pix_fmt", "yuv420p"]),
    "vob": ("mpeg2video", "ac3", ["-f", "vob"]),
    "gif": ("gif", None, []),
    "rm": ("rv20", "real_144", ["-f", "rm"]),
    "swf": ("flv1", "libmp3lame", ["-f", "swf"]),
}

AUDIO_CODECS: dict[str, tuple[str | None, list[str]]] = {
    "mp3": ("libmp3lame", []),
    "wav": ("pcm_s16le", []),
    "wma": ("wmav2", []),
    "ogg": ("libvorbis", []),
    "aac": ("aac", []),
    "au": ("pcm_s16be", ["-f", "au"]),
    "flac": ("flac", []),
    "m4a": ("aac", ["-f", "ipod"]),
    "mka": ("libmp3lame", ["-f", "matroska"]),
    "aiff": ("pcm_s16be", ["-f", "aiff"]),
    "opus": ("libopus", ["-f", "opus"]),
    "ac3": ("ac3", []),
    "ra": ("real_144", ["-f", "rm"]),
    "amr": ("libopencore_amrnb", ["-ar", "8000", "-ac", "1"]),
}


def _opt_value(v: str | None) -> str | None:
    if v is None or v in ("", "0", "option1"):
        return None
    return v


def convert_media(src: Path, dst: Path, opts: dict) -> str:
    """视频或音频转换。opts 对应 aconvert 的表单字段名。"""
    if not FFMPEG:
        raise Unsupported("FFmpeg 未安装")
    target = dst.suffix.lstrip(".").lower()
    is_video = target in VIDEO_CODECS

    if is_video:
        vcodec, acodec, extra = VIDEO_CODECS[target]
        if vcodec is None:
            raise Unsupported(f"FFmpeg 不支持输出 {target}（站点支持，本地引擎无编码器）")
        cmd = [FFMPEG, "-y", "-i", str(src)]
        filters: list[str] = []

        size = _opt_value(opts.get("videosizetype"))
        if size == "1":
            w, h = opts.get("customwidth"), opts.get("customheight")
            if w and h:
                filters.append(f"scale={int(w)}:{int(h)}")
        elif size:
            w, h = size.split("x")
            filters.append(f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2")

        aspect = _opt_value(opts.get("videoaspect"))
        if aspect:
            ref = {"16:9": 16 / 9, "4:3": 4 / 3, "9:16": 9 / 16}.get(aspect)
            if ref:
                filters.append(f"crop='min(iw,ih*{ref})':'min(ih,iw/{ref})'")

        fps = _opt_value(opts.get("frameratetype"))
        if fps == "1":
            fps = opts.get("customframerate") or None

        if filters:
            cmd += ["-vf", ",".join(filters)]
        cmd += ["-c:v", vcodec]
        bitrate = _opt_value(opts.get("videobitratetype"))
        if bitrate == "1":
            bitrate = opts.get("customvideobitrate")
        if bitrate and bitrate not in ("no change",):
            cmd += ["-b:v", bitrate if bitrate.endswith("k") else f"{bitrate}k"]
        if fps and target not in ("gif",):
            cmd += ["-r", fps]
        cmd += extra

        if acodec:
            cmd += ["-c:a", acodec]
            abr = _opt_value(opts.get("videoaudiobitratetype"))
            if abr == "1":
                abr = opts.get("customaudiobitrate")
            if abr:
                cmd += ["-b:a", abr if abr.endswith("k") else f"{abr}k"]
        else:
            cmd += ["-an"]
        cmd.append(str(dst))
    else:
        if target not in AUDIO_CODECS:
            raise Unsupported(f"未知音频目标格式 {target}")
        codec, extra = AUDIO_CODECS[target]
        if codec is None:
            raise Unsupported(f"FFmpeg 不支持输出 {target}")
        cmd = [FFMPEG, "-y", "-i", str(src), "-vn", "-c:a", codec]
        abr = _opt_value(opts.get("audiobitratetype"))
        if abr == "1":
            abr = opts.get("customaudiobitrate")
        if abr and codec not in ("flac", "pcm_s16le", "pcm_s16be"):
            cmd += ["-b:a", abr if abr.endswith("k") else f"{abr}k"]
        sr = _opt_value(opts.get("audiosamplingtype"))
        if sr == "1":
            sr = opts.get("customsamplingrate")
        if sr:
            cmd += ["-ar", str(sr)]
        cmd += extra
        cmd.append(str(dst))

    code, out = run(cmd)
    if code != 0 or not dst.exists() or dst.stat().st_size == 0:
        raise Unsupported(f"FFmpeg 转换失败：{out[-600:]}")
    return out


def ffmpeg_op(src: Path, dst: Path, op: str, p: dict) -> str:
    """视频/音频的 12 个操作页。"""
    if not FFMPEG:
        raise Unsupported("FFmpeg 未安装")
    cmd = [FFMPEG, "-y"]
    if op == "split":
        start = p.get("startposition") or "00:00:00"
        dur = p.get("duration") or "00:00:01"
        cmd += ["-ss", start, "-t", dur, "-i", str(src), "-c", "copy"]
    elif op == "compress":
        mode = str(p.get("conversiontype", "0"))
        cmd += ["-i", str(src)]
        if mode == "0":
            cmd += ["-c", "copy"]
        elif mode == "1":
            cmd += ["-b:v", f"{p.get('compressoption1', 60)}k"]
        else:
            cmd += ["-crf", str(p.get("compressoption2", 28)), "-c:v", "libx264"]
    elif op == "extract":
        kind = str(p.get("codectype", "0"))
        cmd += ["-i", str(src)]
        if kind == "0":
            cmd += ["-vn", "-c:a", "copy"]
        elif kind == "1":
            cmd += ["-an", "-c:v", "copy"]
        else:
            cmd += ["-map", "0:s:0", "-c:s", "copy"]
    elif op == "rotate":
        t = str(p.get("transposition", "2"))
        vf = {
            "0": "vflip", "1": "hflip", "2": "transpose=1", "3": "transpose=2",
            "4": "transpose=1,vflip", "5": "transpose=2,vflip",
            "6": "transpose=1,hflip", "7": "transpose=2,hflip",
        }.get(t, "null")
        cmd += ["-i", str(src), "-vf", vf]
    elif op == "crop":
        w = int(float(p.get("cropwidth") or 0))
        h = int(float(p.get("cropheight") or 0))
        x = int(float(p.get("cropleft") or 0))
        y = int(float(p.get("croptop") or 0))
        cmd += ["-i", str(src), "-vf", f"crop={w}:{h}:{x}:{y}"]
    elif op == "pad":
        t, r, b, l = (int(float(p.get(k) or 0)) for k in ("padtop", "padright", "padbottom", "padleft"))
        color = (p.get("padcolor") or "#000000").lstrip("#")
        cmd += ["-i", str(src), "-vf", f"pad=iw+{l + r}:ih+{t + b}:{l}:{t}:0x{color}"]
    else:
        raise Unsupported(f"未实现的操作 {op}")
    cmd.append(str(dst))
    code, out = run(cmd)
    if code != 0 or not dst.exists() or dst.stat().st_size == 0:
        raise Unsupported(f"操作失败：{out[-600:]}")
    return out


def media_merge(files: list[Path], dst: Path) -> str:
    """无损拼接：同编码时走 concat demuxer。"""
    if not FFMPEG:
        raise Unsupported("FFmpeg 未安装")
    listfile = dst.with_suffix(dst.suffix + ".txt")
    listfile.write_text(
        "\n".join("file '%s'" % str(f).replace("'", r"'\''") for f in files), encoding="utf-8"
    )
    cmd = [FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(listfile), "-c", "copy", str(dst)]
    code, out = run(cmd)
    if code != 0 or not dst.exists():
        raise Unsupported(f"合并失败（源文件编码不一致时需要重编）：{out[-600:]}")
    return out


# ---------------- 图片 ----------------
IM_TARGETS_OK = {
    "jpg", "jpeg", "png", "gif", "webp", "tiff", "bmp", "tga", "ico", "pnm", "ppm", "pgm",
    "pbm", "pam", "pcx", "xbm", "xpm", "xwd", "pdf", "ps", "eps", "psd", "dds", "dib",
    "sgi", "sun", "viff", "miff", "mtv", "palm", "pict", "qoi", "avif", "jp2", "j2k",
    "hdr", "exr", "fits", "mng", "p7", "pfm", "ras", "svg", "icns", "jxl", "heic", "jxr",
}


PIL_WRITE = {
    "jpg": "JPEG", "jpeg": "JPEG", "png": "PNG", "webp": "WEBP", "gif": "GIF",
    "bmp": "BMP", "tiff": "TIFF", "ico": "ICO", "ppm": "PPM", "pgm": "PPM",
    "pbm": "PPM", "pnm": "PPM", "tga": "TGA", "pcx": "PCX", "jp2": "JPEG2000",
    "j2k": "JPEG2000", "dds": "DDS", "psd": "PSD", "pdf": "PDF", "apng": "PNG",
    "dib": "BMP", "sgi": "SGI", "sun": "SUN", "msp": "MSP", "xbm": "XBM",
}


def encode_jxr(src: Path, dst: Path) -> str:
    """JPEG XR（.wdp/.jxr）：借 Windows 自带的 WPF WmpBitmapEncoder，绕开缺 jxrlib 的问题。"""
    if sys.platform != "win32":
        raise Unsupported("JXR 编码依赖 Windows 的 JPEG XR 组件")
    script = Path(__file__).with_name("jxr_encode.ps1")
    if not script.exists():
        raise Unsupported(f"缺少 JXR 编码脚本：{script}")
    # 脚本带 BOM，5.1 也能读；优先 pwsh 7（更快，且不怕 BOM 缺失）
    ps = shutil.which("pwsh") or shutil.which("powershell") or \
        r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"
    code, out = run([ps, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                     "-File", str(script), "-Src", str(src.resolve()), "-Dst", str(dst.resolve())],
                    timeout=300)
    if not dst.exists() or dst.stat().st_size == 0:
        raise Unsupported(f"JPEG XR 编码失败：{out[-300:]}")
    return "wpf:WmpBitmapEncoder"


def _save_heif(src: Path, dst: Path, opts: dict) -> str:
    """HEIC/HEIF 写入：ImageMagick 的 libheif 只带解码器，改用 pillow-heif（自带 x265）。"""
    try:
        from PIL import Image as PILImage
        import pillow_heif
    except Exception as e:  # noqa: BLE001
        raise Unsupported(f"HEIC 写入需要 pillow-heif（{e}）")
    pillow_heif.register_heif_opener()
    img = PILImage.open(src).convert("RGB")
    q = opts.get("quality")
    kwargs = {"quality": int(q)} if q else {"quality": 80}
    img.save(dst, format="HEIF", **kwargs)
    if not dst.exists() or dst.stat().st_size == 0:
        raise Unsupported("pillow-heif 未产出文件")
    return "pillow-heif"


def convert_image_pil(src: Path, dst: Path, opts: dict) -> str:
    """ImageMagick 不在时的兜底：覆盖约 25 种常见输出。"""
    if not HAS_PIL:
        raise Unsupported("既没有 ImageMagick，也没有 Pillow")
    target = dst.suffix.lstrip(".").lower()
    fmt = PIL_WRITE.get(target)
    if not fmt:
        raise Unsupported(f"{target} 需要 ImageMagick（Pillow 不支持写入）")
    from PIL import Image as PILImage

    img = PILImage.open(src)
    mode = opts.get("imagesize") or "option1"
    try:
        if mode == "option2" and opts.get("customwidth") and opts.get("customheight"):
            img = img.resize((int(opts["customwidth"]), int(opts["customheight"])))
        elif mode == "option3" and opts.get("customwidth"):
            w = int(opts["customwidth"])
            img = img.resize((w, max(1, round(img.height * w / img.width))))
        elif mode == "option4" and opts.get("customheight"):
            h = int(opts["customheight"])
            img = img.resize((max(1, round(img.width * h / img.height)), h))
        elif mode == "option5" and opts.get("custompercent"):
            k = float(opts["custompercent"]) / 100
            img = img.resize((max(1, int(img.width * k)), max(1, int(img.height * k))))
    except Exception as e:  # noqa: BLE001
        raise Unsupported(f"缩放失败：{e}")

    kwargs = {}
    if fmt in ("JPEG", "WEBP"):
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        q = opts.get("quality")
        kwargs["quality"] = int(q) if q else 85
        if fmt == "JPEG":
            kwargs["optimize"] = True
    elif fmt == "ICO":
        kwargs["sizes"] = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
    img.save(dst, fmt, **kwargs)
    if not dst.exists() or dst.stat().st_size == 0:
        raise Unsupported("Pillow 未产出文件")
    return f"pillow:{fmt}"


def write_xwd(src: Path, dst: Path) -> str:
    """X11 窗口转储（XWD v7，ZPixmap / TrueColor 24 位）。IM 这个 build 不支持，自己按 X 协议写。"""
    from PIL import Image as PILImage
    import struct as _struct

    img = PILImage.open(src).convert("RGB")
    w, h = img.size
    px = img.load()
    lines = []
    for y in range(h):
        row = bytearray()
        for x in range(w):
            r, g, b = px[x, y][:3]
            row += bytes((0, r, g, b))  # 高位字节填充，红在 16-23 位
        lines.append(bytes(row))
    header = _struct.pack(
        ">25I",
        100,          # header_size
        7,            # version
        2,            # pixmap_format = ZPixmap
        24,           # pixmap_depth
        w, h,
        0,            # xoffset
        1,            # byte_order = MSB
        32,           # bitmap_unit
        1,            # bitmap_bit_order = MSB
        32,           # bitmap_pad
        32,           # bits_per_pixel
        w * 4,        # bytes_per_line
        4,            # visual_class = TrueColor
        0x00FF0000,   # red_mask
        0x0000FF00,   # green_mask
        0x000000FF,   # blue_mask
        8,            # bits_per_rgb
        0,            # colormap_entries
        0,            # ncolors
        w, h,         # window_width / height
        0, 0, 0,      # window x / y / border
    )
    dst.write_bytes(header + b"".join(lines))
    return "xwd:handwritten"


def write_icns(src: Path, dst: Path) -> str:
    """Apple ICNS：自己拼容器，各档位塞 PNG（icp4…ic14）。"""
    from PIL import Image as PILImage
    import io as _io
    import struct as _struct

    # (类型, 像素边长)
    slots = [("icp4", 16), ("icp5", 32), ("icp6", 64), ("ic07", 128),
             ("ic08", 256), ("ic09", 512), ("ic10", 1024),
             ("ic11", 32), ("ic12", 64), ("ic13", 256), ("ic14", 512)]
    base = PILImage.open(src).convert("RGBA")
    body = b""
    for kind, size in slots:
        im = base.resize((size, size), PILImage.LANCZOS)
        buf = _io.BytesIO()
        im.save(buf, "PNG", optimize=True)
        data = buf.getvalue()
        body += kind.encode("ascii") + _struct.pack(">I", len(data) + 8) + data
    dst.write_bytes(b"icns" + _struct.pack(">I", len(body) + 8) + body)
    return "icns:handwritten"


def convert_image(src: Path, dst: Path, opts: dict) -> str:
    target = dst.suffix.lstrip(".").lower()
    # 需要指定 coder 或自写编码器的格式，先拦下来
    if target == "icns":
        return write_icns(src, dst)
    if target == "xwd":
        return write_xwd(src, dst)
    if target in ("heic", "heif"):
        return _save_heif(src, dst, opts)
    if target in ("jxr", "wdp"):
        return encode_jxr(src, dst)
    if target == "rad":
        if not MAGICK:
            raise Unsupported("rad（Radiance）需要 ImageMagick 的 HDR 编码器")
        code, out = run([MAGICK, str(src), f"hdr:{dst}"])
        if code != 0 or not dst.exists():
            raise Unsupported(f"Radiance 编码失败：{out[-300:]}")
        return "magick:hdr"
    if target == "jpt":
        if not MAGICK:
            raise Unsupported("jpt 需要 ImageMagick 的 JPEG-2000 编码器")
        code, out = run([MAGICK, str(src), f"jp2:{dst}"])
        if code != 0 or not dst.exists():
            raise Unsupported(f"JPT（JPEG-2000）编码失败：{out[-300:]}")
        return "magick:jp2"
    if target == "p7":
        if not MAGICK:
            raise Unsupported("p7（PAM）需要 ImageMagick")
        code, out = run([MAGICK, str(src), f"pam:{dst}"])
        if code != 0 or not dst.exists():
            raise Unsupported(f"PAM 编码失败：{out[-300:]}")
        return "magick:pam"
    if not MAGICK:
        return convert_image_pil(src, dst, opts)
    cmd = [MAGICK, str(src)]
    mode = opts.get("imagesize") or "option1"
    if mode == "option2":
        w, h = opts.get("customwidth"), opts.get("customheight")
        if w and h:
            cmd += ["-resize", f"{int(w)}x{int(h)}!"]
    elif mode == "option3":
        if opts.get("customwidth"):
            cmd += ["-resize", f"{int(opts['customwidth'])}"]
    elif mode == "option4":
        if opts.get("customheight"):
            cmd += ["-resize", f"x{int(opts['customheight'])}"]
    elif mode == "option5":
        if opts.get("custompercent"):
            cmd += ["-resize", f"{float(opts['custompercent'])}%"]
    elif mode == "option6":
        if opts.get("customdpi"):
            cmd += ["-density", str(int(opts["customdpi"]))]
    if opts.get("quality"):
        cmd += ["-quality", str(int(opts["quality"]))]
    cmd.append(str(dst))
    code, out = run(cmd)
    if code == 0 and dst.exists() and dst.stat().st_size > 0:
        try:
            check_magic(dst, target)
        except Unsupported:
            dst.unlink(missing_ok=True)
            code = 1
    if code != 0 or not dst.exists() or dst.stat().st_size == 0:
        # 交给 Pillow 再试一次
        try:
            return convert_image_pil(src, dst, opts)
        except Unsupported:
            pass
        hint = "" if target in IM_TARGETS_OK else f"（{target} 需要额外 delegate）"
        raise Unsupported(f"图片转换失败{hint}：{out[-400:]}")
    return out


def magick_op(src: Path, dst: Path, op: str, p: dict) -> str:
    if not MAGICK:
        # 兜底：用 Pillow 完成 resize / rotate
        if not HAS_PIL:
            raise Unsupported("ImageMagick 未安装，且没有 Pillow")
        from PIL import Image as PILImage

        img = PILImage.open(src)
        if op == "resize":
            if str(p.get("resizetype", "0")) == "1":
                k = float(p.get("custompercent") or 100) / 100
                img = img.resize((max(1, int(img.width * k)), max(1, int(img.height * k))))
            else:
                fw = str(p.get("fitwith", "0"))
                if fw == "0" and p.get("customwidth") and p.get("customheight"):
                    img = img.resize((int(p["customwidth"]), int(p["customheight"])))
                elif fw == "1" and p.get("customwidth"):
                    w = int(p["customwidth"])
                    img = img.resize((w, max(1, round(img.height * w / img.width))))
                elif fw == "2" and p.get("customheight"):
                    h = int(p["customheight"])
                    img = img.resize((max(1, round(img.width * h / img.height)), h))
                else:
                    raise Unsupported("请填写宽度或高度")
        elif op == "rotate":
            t = str(p.get("rotatetype", "0"))
            if t == "0":
                img = img.rotate(-float(p.get("rotatedegree") or 90), expand=True)
            elif t == "1":
                img = img.transpose(PILImage.FLIP_TOP_BOTTOM)
            else:
                img = img.transpose(PILImage.FLIP_LEFT_RIGHT)
        elif op == "compress":
            pass
        elif op == "crop":
            w, h = p.get("cropwidth"), p.get("cropheight")
            if not (w and h):
                raise Unsupported("请填写裁剪宽高")
            x, y = int(float(p.get("cropleft") or 0)), int(float(p.get("croptop") or 0))
            img = img.crop((x, y, x + int(float(w)), y + int(float(h))))
        else:
            raise Unsupported(f"未实现 {op}")
        kwargs = {}
        if dst.suffix.lower() in (".jpg", ".jpeg", ".webp"):
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")
            kwargs["quality"] = int(p.get("quality") or 90)
        img.save(dst, **kwargs)
        if not dst.exists():
            raise Unsupported("Pillow 未产出文件")
        return "pillow"
    cmd = [MAGICK, str(src)]
    if op == "resize":
        if str(p.get("resizetype", "0")) == "1":
            cmd += ["-resize", f"{float(p.get('custompercent') or 100)}%"]
        else:
            fw = {"0": "both", "1": "width", "2": "height"}.get(str(p.get("fitwith", "0")), "both")
            w, h = p.get("customwidth"), p.get("customheight")
            if fw == "both" and w and h:
                geom = f"{int(w)}x{int(h)}{'' if str(p.get('preserveaspect')) == '' else ''}"
            elif fw == "width":
                geom = f"{int(w)}"
            elif fw == "height":
                geom = f"x{int(h)}"
            else:
                raise Unsupported("请填写宽度或高度")
            cmd += ["-resize", geom]
            if str(p.get("preserveaspect")) == "":
                cmd[-1] = geom + "!"
    elif op == "rotate":
        t = str(p.get("rotatetype", "0"))
        if t == "0":
            cmd += ["-rotate", str(p.get("rotatedegree") or 90)]
        elif t == "1":
            cmd += ["-flip"]
        else:
            cmd += ["-flop"]
    elif op == "compress":
        cmd += ["-quality", str(int(p.get("quality") or 60))]
    elif op == "crop":
        w, h = p.get("cropwidth"), p.get("cropheight")
        x, y = p.get("cropleft") or 0, p.get("croptop") or 0
        if not (w and h):
            raise Unsupported("请填写裁剪宽高")
        cmd += ["-crop", f"{int(float(w))}x{int(float(h))}+{int(float(x))}+{int(float(y))}", "+repage"]
    else:
        raise Unsupported(f"未实现 {op}")
    cmd.append(str(dst))
    code, out = run(cmd)
    if code != 0 or not dst.exists():
        raise Unsupported(f"操作失败：{out[-500:]}")
    return out


def image_merge(files: list[Path], dst: Path, mergetype: str = "0") -> str:
    if not MAGICK:
        if not HAS_PIL:
            raise Unsupported("需要 ImageMagick 或 Pillow")
        from PIL import Image as PILImage

        imgs = [PILImage.open(f) for f in files]
        horiz = str(mergetype) == "1"
        if horiz:
            w = sum(i.width for i in imgs)
            h = max(i.height for i in imgs)
        else:
            w = max(i.width for i in imgs)
            h = sum(i.height for i in imgs)
        canvas = PILImage.new("RGB", (w, h), (255, 255, 255))
        x = y = 0
        for i in imgs:
            canvas.paste(i.convert("RGB") if i.mode != "RGB" else i, (x, y))
            if horiz:
                x += i.width
            else:
                y += i.height
        canvas.save(dst)
        return "pillow"
    flag = {"0": "-append", "1": "+append", "2": "-append"}.get(str(mergetype), "-append")
    cmd = [MAGICK] + [str(f) for f in files] + [flag, str(dst)]
    code, out = run(cmd)
    if code != 0 or not dst.exists():
        raise Unsupported(f"拼接失败：{out[-500:]}")
    return out


def make_icon(src: Path, dst: Path, icontype: str = "1") -> str:
    if not MAGICK:
        raise Unsupported("ImageMagick 未安装")
    if str(icontype) == "1":
        cmd = [MAGICK, str(src), "-define", "icon:auto-resize=256,128,64,48,32,16", str(dst)]
    else:
        cmd = [MAGICK, str(src), "-resize", "256x256", str(dst)]
    code, out = run(cmd)
    if code != 0 or not dst.exists():
        raise Unsupported(f"图标生成失败：{out[-500:]}")
    return out


# ---------------- PDF ----------------
def parse_pages(spec: str, total: int) -> list[int]:
    """解析 "1-end"、"1-3,5"、"2" 这类页码表达式，返回 1 基页码列表。"""
    spec = (spec or "1-end").strip().lower()
    out: list[int] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if part in ("end", "last"):
            out.append(total)
        elif "-" in part:
            a, b = part.split("-", 1)
            a = total if a.strip() in ("", "end") else int(a)
            b = total if b.strip() in ("", "end") else int(b)
            out.extend(range(min(a, b), max(a, b) + 1))
        else:
            out.append(int(part))
    return [p for p in out if 1 <= p <= total]


def pdf_op(files: list[Path], dst: Path, op: str, p: dict) -> str:
    if not HAS_PIKEPDF and not HAS_PYMUPDF:
        raise Unsupported("缺少 pikepdf / PyMuPDF")
    if op == "merge":
        with pikepdf.Pdf.new() as out:
            for f in files:
                with pikepdf.open(f) as src:
                    out.pages.extend(src.pages)
            out.save(dst)
        return "merged"
    if op == "split":
        with pikepdf.open(files[0]) as src:
            keep = parse_pages(p.get("pages") or "1-end", len(src.pages))
            with pikepdf.Pdf.new() as out:
                for n in keep:
                    out.pages.append(src.pages[n - 1])
                out.save(dst)
        return "split"
    if op == "rotate":
        with pikepdf.open(files[0]) as src:
            keep = parse_pages(p.get("pages") or "1-end", len(src.pages))
            for n in keep:
                src.pages[n - 1].rotate(90, relative=True)
            src.save(dst)
        return "rotated"
    if op == "lock":
        user_pw = p.get("userpassword") or ""
        owner_pw = p.get("ownerpassword") or user_pw
        with pikepdf.open(files[0]) as src:
            perms = pikepdf.Permissions()
            src.save(
                dst,
                encryption=pikepdf.Encryption(user=user_pw, owner=owner_pw, R=6, allow=perms),
            )
        return "locked"
    if op == "unlock":
        with pikepdf.open(files[0], password=p.get("userpassword") or "") as src:
            src.save(dst)
        return "unlocked"
    if op == "compress":
        if not HAS_PYMUPDF:
            raise Unsupported("PDF 压缩需要 PyMuPDF")
        doc = pymupdf.open(files[0])
        doc.save(dst, garbage=4, deflate=True, clean=True)
        doc.close()
        return "compressed"
    if op == "extract":
        kind = str(p.get("extractiontype", "1"))
        if kind == "1":
            doc = pymupdf.open(files[0])
            dst.with_suffix(".txt").write_text(
                "\n".join(page.get_text() for page in doc), encoding="utf-8"
            )
            doc.close()
            return "text"
        if kind == "2":
            doc = pymupdf.open(files[0])
            n = 0
            for pno in range(len(doc)):
                for img in doc[pno].get_images(full=True):
                    pix = pymupdf.Pixmap(doc, img[0])
                    if pix.n > 4:
                        pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
                    pix.save(dst.with_name(f"{dst.stem}_{pno}_{n}.png"))
                    n += 1
            doc.close()
            return f"{n} images"
        if kind == "3":
            doc = pymupdf.open(files[0])
            fonts = sorted({f[3] for pno in range(len(doc)) for f in doc.get_page_fonts(pno)})
            dst.with_suffix(".txt").write_text("\n".join(fonts), encoding="utf-8")
            doc.close()
            return "fonts"
        if kind == "4":
            doc = pymupdf.open(files[0])
            for i, info in enumerate(doc.embfile_names() and doc.embfile_info(n) or [] for n in doc.embfile_names()):
                doc.embfile_get(info["name"]) and dst.with_name(info["name"]).write_bytes(doc.embfile_get(info["name"]))
            doc.close()
            return "attachments"
        raise Unsupported("未知提取类型")
    raise Unsupported(f"未实现的 PDF 操作 {op}")


def pdf_render(src: Path, dst: Path, dpi: int = 150) -> str:
    """PDF -> 图片，用 PyMuPDF 直接渲染，不依赖 ImageMagick。"""
    if not HAS_PYMUPDF:
        raise Unsupported("PDF 转图片需要 PyMuPDF")
    fmt = dst.suffix.lstrip(".").lower()
    doc = pymupdf.open(src)
    if len(doc) == 0:
        raise Unsupported("PDF 没有页面")
    page = doc[0]
    pix = page.get_pixmap(dpi=dpi)
    if fmt in ("jpg", "jpeg"):
        pix.save(str(dst))
    elif fmt == "png":
        pix.save(str(dst))
    else:
        # tiff/bmp/psd 等：先转 PNG 再交给 Pillow
        tmp = dst.with_suffix(".png")
        pix.save(str(tmp))
        if not HAS_PIL:
            raise Unsupported(f"{fmt} 需要 Pillow")
        from PIL import Image as PILImage

        img = PILImage.open(tmp)
        save_fmt = {"tiff": "TIFF", "bmp": "BMP", "pcx": "PCX",
                    "pnm": "PPM", "gif": "GIF", "webp": "WEBP"}.get(fmt)
        if not save_fmt:
            # PSD 是只读的：Pillow 能读不能写，别写出一个打不开的文件
            raise Unsupported(f"暂不支持输出 {fmt}（这个格式没有可用的写入器）")
        img.save(dst, save_fmt)
        tmp.unlink(missing_ok=True)
    doc.close()
    if not dst.exists():
        raise Unsupported("渲染未产出文件")
    return "rendered"


def _pdf_pages(src: Path) -> list[str]:
    """按页抽文本；没有文字层就明确报错，不返回空壳。"""
    if not HAS_PYMUPDF:
        raise Unsupported("PDF 抽文本需要 PyMuPDF")
    doc = pymupdf.open(src)
    try:
        pages = [p.get_text("text").strip() for p in doc]
    finally:
        doc.close()
    pages = [p for p in pages if p]
    if not pages:
        raise Unsupported("这个 PDF 没有可抽取的文字层（可能是扫描件，需要 OCR）")
    return pages


def _docx_from_page_images(src: Path, dst: Path) -> None:
    """扫描件/图片版 PDF → docx：每页渲染成图放进文档，读起来和原件一样。

    纯自研写入器（zip + OOXML），不依赖 LibreOffice。
    """
    if not HAS_PYMUPDF:
        raise Unsupported("扫描件转文档需要 PyMuPDF（把页面渲染成图）")
    doc = pymupdf.open(src)
    try:
        if len(doc) == 0:
            raise Unsupported("PDF 没有页面")
        tmp = Path(tempfile.mkdtemp(prefix="pdfimg_"))
        imgs = []
        for i, page in enumerate(doc, 1):
            pix = page.get_pixmap(dpi=200)
            png = tmp / f"p{i}.png"
            pix.save(str(png))
            rect = page.rect
            imgs.append((png, float(rect.width)))
        page_w = max(w for _, w in imgs)
        page_h = float(doc[0].rect.height)
    finally:
        doc.close()

    EMU_PT = 12700
    margin_pt = 18
    page_w = max(page_w, 1.0)
    page_h = max(page_h, 1.0)
    W = int(page_w * EMU_PT)
    H = int(page_h * EMU_PT)
    draw_w = int((page_w - margin_pt * 2) * EMU_PT)
    draw_h = int((page_h - margin_pt * 2) * EMU_PT)
    body = []
    rels = []
    for idx, (png, _w) in enumerate(imgs, 1):
        break_msgs = '<w:r><w:br w:type="page"/></w:r>' if idx > 1 else ""
        body.append(
            f'<w:p><w:pPr><w:jc w:val="center"/></w:pPr>{break_msgs}<w:r><w:drawing>'
            f'<wp:inline distT="0" distB="0" distL="0" distR="0">'
            f'<wp:extent cx="{draw_w}" cy="{draw_h}"/>'
            f'<wp:docPr id="{idx}" name="page{idx}"/>'
            f'<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            f'<pic:pic><pic:nvPicPr><pic:cNvPr id="{idx}" name="page{idx}.png"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="rId{idx + 10}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{draw_w}" cy="{draw_h}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>'
            f'</a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>'
        )
        rels.append(
            f'<Relationship Id="rId{idx + 10}" '
            f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" '
            f'Target="media/page{idx}.png"/>'
        )
    sect = (
        f'<w:sectPr><w:pgSz w:w="{int(page_w * 20)}" w:h="{int(page_h * 20)}"/>'
        f'<w:pgMar w:top="360" w:right="360" w:bottom="360" w:left="360" '
        f'w:header="0" w:footer="0" w:gutter="0"/></w:sectPr>'
    )
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
        'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        "<w:body>" + "".join(body) + sect + "</w:body></w:document>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Default Extension="png" ContentType="image/png"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        "</Relationships>"
    )
    doc_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(rels) +
        "</Relationships>"
    )
    dst.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", root_rels)
        z.writestr("word/document.xml", document)
        z.writestr("word/_rels/document.xml.rels", doc_rels)
        for idx, (png, _w) in enumerate(imgs, 1):
            z.write(png, f"word/media/page{idx}.png")
    shutil.rmtree(tmp, ignore_errors=True)


def pdf_to_doc(src: Path, dst: Path, target: str) -> str:
    """PDF → docx / rtf / odt / doc：先抽文字，再用自己的写入器重排一遍。

    说明：这是「文本版」转换，保留文字和分页标记，不保留原 PDF 的版式与图。
    扫描件（没有文字层）改走「整页图片」路线，产出的文档看着和原件一致。
    """
    try:
        pages = _pdf_pages(src)
    except Unsupported as e:
        if "文字层" not in str(e):
            raise
        # 扫描件：整页渲染成图放进 docx，再按需降级成 doc/odt/rtf
        if target == "docx" or not SOFFICE:
            _docx_from_page_images(src, dst)
            return "image-pages"
        tmp = Path(tempfile.mkdtemp(prefix="pdfscan_"))
        try:
            mid = tmp / "scan.docx"
            _docx_from_page_images(src, mid)
            return office_convert(mid, dst)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    try:
        import ebook as _ebook
    except Exception as e:  # noqa: BLE001
        raise Unsupported(f"写 {target} 需要 ebook 模块：{e}")
    paras: list[str] = []
    for i, page in enumerate(pages, 1):
        paras.append(f"第 {i} 页")
        paras.extend(l for l in page.split("\n") if l.strip())
    title = _clean_stem(src)
    if target in ("docx", "rtf"):
        _ebook.write_book(target, title, paras, None, dst,
                          pymupdf if HAS_PYMUPDF else None, text_to_pdf)
        return target
    if not SOFFICE:
        raise Unsupported(f"PDF 转 {target} 需要 LibreOffice")
    tmp = dst.parent / f".lo_{os.getpid()}_{dst.stem}.docx"
    try:
        _ebook.write_book("docx", title, paras, None, tmp,
                          pymupdf if HAS_PYMUPDF else None, text_to_pdf)
        return office_convert(tmp, dst)
    finally:
        tmp.unlink(missing_ok=True)


# ---------------- OCR（Tesseract） ----------------
# 站点 ocrlan 是自研编号，这里翻到 Tesseract 的语言码；没收录的原样透传，
# Tesseract 认不出就明确报错，不静默退回英文。
OCR_LANG_MAP = {
    "0": "eng", "1": "deu", "2": "fra", "3": "spa", "4": "ita", "5": "eng",
    "6": "swe", "7": "dan", "8": "nor", "9": "nld", "10": "por", "11": "por",
    "12": "glg", "13": "isl", "14": "ell", "15": "ces", "16": "hun", "17": "pol",
    "18": "ron", "19": "slk", "20": "hrv", "21": "srp", "22": "slv", "24": "fin",
    "25": "tur", "26": "rus", "28": "ukr", "30": "bul", "43": "ind", "44": "msa",
    "46": "fil", "47": "jpn", "48": "kor", "49": "chi_sim", "50": "chi_tra",
    "103": "lat", "115": "epo", "126": "ara", "127": "fas",
}


def pdf_to_any(src: Path, dst: Path, target: str) -> str:
    """PDF 进来时按目标格式选对引擎（别一律丢给 soffice）。"""
    t = (target or dst.suffix.lstrip(".")).lower()
    if t in ("docx", "doc", "odt", "rtf"):
        return pdf_to_doc(src, dst, t)
    if t in ("txt", "html", "htm"):
        return pdf_extract_text(src, dst, {})
    if t in ("jpg", "jpeg", "png", "tiff", "bmp", "pnm", "pcx", "gif", "webp"):
        return pdf_render(src, dst)
    if t == "pdf":
        return pdf_op([src], dst, "compress", {})
    if t in ("xls", "xlsx", "ods", "csv"):
        raise Unsupported(f"PDF 内部没有表格结构，转不出 {t}（LibreOffice 也只能把 PDF 当图形导入）")
    return office_convert(src, dst)


def ocr_langs() -> list[str]:
    """本机 Tesseract 实际带哪些语言（界面下拉按这个来）。"""
    if not TESSERACT:
        return []
    rc, out = run([TESSERACT, "--list-langs"], timeout=60, env=_tess_env())
    if rc != 0:
        return []
    return sorted(x.strip() for x in out.splitlines()[1:] if x.strip() and "." not in x)


def _tess_env() -> dict:
    return {"TESSDATA_PREFIX": str(TESSDATA)} if TESSDATA else {}


def _tess_lang(ocrlan: str) -> str:
    code = str(ocrlan or "").strip()
    if not code:
        return "eng+chi_sim"          # 什么都不选时中英混排都能认
    lang = OCR_LANG_MAP.get(code, code)
    have = ocr_langs()
    if have and all(x not in have for x in lang.split("+")):
        raise Unsupported(f"OCR 语言 {code}（{lang}）不在本机 Tesseract 语言包里")
    return lang


def _ocr_one(img: Path, lang: str) -> str:
    rc, out = run([TESSERACT, str(img), "stdout", "-l", lang, "--psm", "3"], timeout=600, env=_tess_env())
    if rc != 0:
        raise Unsupported(f"OCR 失败：{out.strip()[:200]}")
    text = _strip_status(out)
    if text:
        return text
    # 手机拍的纸面、低对比度扫描件：先去色按直方图拉伸、纠偏、放大，再认一遍
    pre = _ocr_preprocess(img)
    if pre is None:
        return ""
    rc2, out2 = run([TESSERACT, str(pre), "stdout", "-l", lang, "--psm", "3"], timeout=600, env=_tess_env())
    return _strip_status(out2) if rc2 == 0 else ""


_OCR_STATUS = ("Empty page!!", "Estimating resolution as", "Detected ", "Warning")


def _strip_status(out: str) -> str:
    """去掉 tesseract 的诊断行（Empty page!! / Estimating resolution 之类），只留正文。"""
    lines = [ln for ln in out.replace("\r\n", "\n").split("\n")
             if ln.strip() and not any(ln.strip().startswith(s) for s in _OCR_STATUS)]
    return "\n".join(lines).strip()


def _ocr_preprocess(img: Path) -> Path | None:
    """给 OCR 做一版增强图（灰度 + 归一化 + 纠偏 + 锐化 + 放大 + 色阶拉伸）。"""
    if not MAGICK:
        return None
    out = img.with_name(img.stem + "_prep.png")
    rc, _ = run([MAGICK, str(img), "-colorspace", "Gray", "-normalize",
                 "-deskew", "40%", "-sharpen", "0x1", "-resize", "200%",
                 "-level", "12%,88%", str(out)], timeout=300)
    return out if rc == 0 and out.exists() and out.stat().st_size else None


def ocr_image(src: Path, dst: Path, lang: str = "") -> str:
    """图片 → txt。站点 image 分类没有 txt 目标，这条走工具箱/OCR 页。"""
    if not TESSERACT:
        raise Unsupported("OCR 需要 Tesseract（bin\\ocr）")
    text = _ocr_one(src, _tess_lang(lang))
    if not text:
        raise Unsupported("这张图里没识别出文字")
    dst.write_text(text + "\n", encoding="utf-8")
    return "txt"


def ocr_pdf(src: Path, ocrlan: str = "", dpi: int = 300) -> list[str]:
    """扫描件 PDF → 逐页文字：先按 dpi 渲染成图再交给 Tesseract。"""
    if not TESSERACT:
        raise Unsupported("这个 PDF 没有文字层，需要 OCR，但本机没装 Tesseract")
    if not HAS_PYMUPDF:
        raise Unsupported("PDF 页面渲染需要 PyMuPDF")
    lang = _tess_lang(ocrlan)
    doc = pymupdf.open(src)
    pages: list[str] = []
    tmp = Path(tempfile.mkdtemp(prefix="ocr_"))
    try:
        for i, page in enumerate(doc, 1):
            pix = page.get_pixmap(dpi=dpi)
            png = tmp / f"p{i}.png"
            pix.save(png)
            pages.append(_ocr_one(png, lang))
    finally:
        doc.close()
        shutil.rmtree(tmp, ignore_errors=True)
    if not any(pages):
        raise Unsupported("OCR 跑完了但一个字都没认出来（可能是空白页或图片质量太低）")
    return pages


def pdf_extract_text(src: Path, dst: Path, opts: dict | None = None) -> str:
    """PDF → txt / html：PyMuPDF 按页抽文本；要 OCR 或没有文字层时走 Tesseract。"""
    opts = opts or {}
    fmt = dst.suffix.lstrip(".").lower()
    want_ocr = bool(str(opts.get("ocrlan", "")).strip())
    pages: list[str] = []
    if not want_ocr:
        try:
            pages = _pdf_pages(src)
        except Unsupported:
            pages = []          # 扫描件：自动落到 OCR
    if not "".join(pages).strip():
        pages = ocr_pdf(src, opts.get("ocrlan", ""))     # 有文字层但抽出来是空的（整页是图）
        if not "".join(pages).strip():
            raise Unsupported(
                "这份 PDF 抽不到文字，OCR 也没认出来（可能是整页图片/扫描件或清晰度太低）。"
                "可以先转成图片，再用 PDF 工具里的 OCR 指定语言识别一次")
    if fmt in ("html", "htm"):
        esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        body = "\n".join(f"<h3>第 {i} 页</h3><pre>{esc(p)}</pre>" for i, p in enumerate(pages, 1))
        dst.write_text(f"<html><meta charset='utf-8'><body>{body}</body></html>", encoding="utf-8")
    else:
        dst.write_text("\n\n".join(pages), encoding="utf-8")
    return fmt


# ---------------- 压缩包 ----------------
def make_archive(files: list[Path], dst: Path) -> str:
    target = dst.suffix.lstrip(".").lower()
    if target == "zip":
        with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
            for f in files:
                z.write(f, f.name)
        return "zip"
    if target == "tar":
        with tarfile.open(dst, "w") as t:
            for f in files:
                t.add(f, f.name)
        return "tar"
    if target == "7z":
        if not HAS_PY7ZR:
            raise Unsupported("需要 py7zr")
        with py7zr.SevenZipFile(dst, "w") as z:
            for f in files:
                z.write(f, f.name)
        return "7z"
    if target == "wim":
        # wim 只能整目录捕获，所以先把文件摆进临时目录再 capture
        if not WIMLIB:
            raise Unsupported("wim 需要 wimlib（bin\\wimlib\\wimlib-imagex.exe 没找到）")
        stage = Path(tempfile.mkdtemp(prefix="wim_"))
        try:
            root = stage / dst.stem
            root.mkdir()
            for f in files:
                shutil.copy2(f, root / f.name)
            rc, out = run([WIMLIB, "capture", str(root), str(dst), "--compress=LZX", "--quiet"], timeout=1800)
        finally:
            shutil.rmtree(stage, ignore_errors=True)
        if rc != 0 or not dst.exists():
            raise Unsupported(f"wimlib 打包失败：{out.strip()[:200]}")
        if not dst.read_bytes()[:8].startswith(b"MSWIM"):
            raise Unsupported("wimlib 返回成功但产物不是 WIM 容器")
        return "wim"
    raise Unsupported(f"本地无 {target} 打包器")


# ---------------- 文档 / 电子书 / 网页 ----------------
TEXT_DOC_IN = {".txt", ".md", ".markdown", ".csv", ".json", ".yaml", ".yml", ".html", ".htm", ".log", ".xml"}
TEXT_DOC_OUT = {"txt", "html", "htm", "md", "csv", "json", "yaml", "pdf", "eml",
                "docx", "rtf",           # 自己写的 OOXML / RTF，不靠 LibreOffice
                "jpg", "jpeg", "png", "webp", "bmp", "tiff"}  # 先排成 PDF 再渲染首屏
# 装上 LibreOffice 后才多出来的文档目标（实测：xls/xlsx/ods 走 CSV 中转，doc/odt 走 docx 中转）
TEXT_DOC_SOFFICE = {"doc", "odt", "xls", "xlsx", "ods"}


def _text_to_csv(text: str, path: Path) -> None:
    """纯文本落成 CSV：一行一格；行里有 Tab 就按 Tab 分列。"""
    import csv as _csv

    with open(path, "w", newline="", encoding="utf-8") as f:
        w = _csv.writer(f)
        for line in text.replace("\r\n", "\n").split("\n"):
            w.writerow(line.split("\t") if "\t" in line else [line])


def _read_text(p: Path) -> str:
    for enc in ("utf-8-sig", "utf-8", "gbk", "latin-1"):
        try:
            return p.read_text(encoding=enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return p.read_bytes().decode("utf-8", "replace")


def _md_to_html(text: str) -> str:
    import re as _re

    out = []
    for line in text.splitlines():
        if line.startswith("### "):
            out.append(f"<h3>{line[4:]}</h3>")
        elif line.startswith("## "):
            out.append(f"<h2>{line[3:]}</h2>")
        elif line.startswith("# "):
            out.append(f"<h1>{line[2:]}</h1>")
        elif line.startswith(("- ", "* ")):
            out.append(f"<li>{line[2:]}</li>")
        elif not line.strip():
            out.append("")
        else:
            out.append(f"<p>{line}</p>")
    html = "\n".join(out)
    html = _re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html)
    html = _re.sub(r"`(.+?)`", r"<code>\1</code>", html)
    return html


def _html_to_text(html: str) -> str:
    import re as _re

    html = _re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html)
    html = _re.sub(r"(?i)<br\s*/?>|</p>|</div>|</h[1-6]>|</li>", "\n", html)
    text = _re.sub(r"<[^>]+>", "", html)
    text = text.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    return "\n".join(line.strip() for line in text.splitlines() if line.strip())


def text_to_pdf(text: str, dst: Path, title: str = "") -> str:
    """纯文本/HTML 文本落成 PDF：PyMuPDF 排版，中文用系统字体。"""
    if not HAS_PYMUPDF:
        raise Unsupported("文本转 PDF 需要 PyMuPDF")
    doc = pymupdf.open()
    page = doc.new_page()  # A4
    margin, size, leading = 56, 10.5, 16
    y = margin
    for raw in text.splitlines() or [""]:
        line = raw.replace("\t", "    ")
        while True:
            chunk, line = line[:90], line[90:]
            if y > page.rect.height - margin:
                page = doc.new_page()
                y = margin
            try:
                page.insert_text((margin, y), chunk, fontsize=size, fontname="china-s")
            except Exception:
                page.insert_text((margin, y), chunk.encode("latin-1", "replace").decode("latin-1"),
                                 fontsize=size)
            y += leading
            if not line:
                break
    doc.save(dst)
    doc.close()
    return "pdf"


def convert_document(src: Path, dst: Path, opts: dict) -> str:
    """文档分类中不依赖 LibreOffice 的那部分。"""
    out_fmt = dst.suffix.lstrip(".").lower()
    in_ext = src.suffix.lower()
    # PDF 输进来不能直接丢给 soffice：它是当图形导入的，导不出 docx/doc 这类文字格式
    if in_ext == ".pdf":
        return pdf_to_any(src, dst, out_fmt)
    if in_ext not in TEXT_DOC_IN:
        if SOFFICE:
            return office_convert(src, dst)
        raise Unsupported(
            f"{in_ext or '该格式'} 需要 LibreOffice 才能解析（本机未安装，且当前网络下载受限）"
        )
    if out_fmt not in TEXT_DOC_OUT:
        text = _read_text(src)
        rows = [l for l in text.replace("\r\n", "\n").split("\n")]
        # 表格类目标：先落一份 CSV（一行一格），再让 LibreOffice 转 xls/xlsx/ods
        if out_fmt in ("xls", "xlsx", "ods"):
            if not SOFFICE:
                raise Unsupported(f"文本文件转 {out_fmt} 需要 LibreOffice")
            tmp = dst.parent / f".lo_{os.getpid()}_{dst.stem}.csv"
            try:
                _text_to_csv(text, tmp)
                return office_convert(tmp, dst)
            finally:
                tmp.unlink(missing_ok=True)
        if not SOFFICE:
            raise Unsupported(f"文本文件转 {out_fmt} 需要 LibreOffice")
        # 其余：先用自己的 docx 写入器做一份中转文件，再交给 LibreOffice 转目标格式
        tmp = dst.parent / f".lo_{os.getpid()}_{dst.stem}.docx"
        try:
            import ebook as _ebook
        except Exception as e:  # noqa: BLE001
            raise Unsupported(f"写中转 docx 需要 ebook 模块：{e}")
        paras = [l for l in rows if l.strip()]
        _ebook.write_book("docx", src.stem, paras, None, tmp,
                          pymupdf if HAS_PYMUPDF else None, text_to_pdf)
        try:
            return office_convert(tmp, dst)
        finally:
            tmp.unlink(missing_ok=True)

    text = _read_text(src)
    if in_ext in (".html", ".htm"):
        plain = _html_to_text(text)
        if out_fmt == "pdf":
            if CHROME:
                return url_to_file(src.resolve().as_uri(), dst)
            return text_to_pdf(plain, dst)
        if out_fmt in ("txt", "md"):
            dst.write_text(plain, encoding="utf-8")
            return out_fmt
        if out_fmt in ("html", "htm"):
            dst.write_text(text, encoding="utf-8")
            return "html"
    if in_ext in (".csv",):
        import csv as _csv

        rows = list(_csv.reader(text.splitlines()))
        if out_fmt == "json":
            head = rows[0] if rows else []
            dst.write_text(json.dumps([dict(zip(head, r)) for r in rows[1:]], ensure_ascii=False, indent=1),
                           encoding="utf-8")
            return "json"
        if out_fmt == "html":
            body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>\n" for r in rows)
            dst.write_text(f"<table border=1>{body}</table>", encoding="utf-8")
            return "html"
    if in_ext in (".json",) and out_fmt in ("yaml",):
        try:
            import yaml  # type: ignore
        except Exception:
            raise Unsupported("JSON→YAML 需要 pyyaml")
        dst.write_text(yaml.safe_dump(json.loads(text), allow_unicode=True, sort_keys=False), encoding="utf-8")
        return "yaml"
    if in_ext in (".yaml", ".yml") and out_fmt == "json":
        try:
            import yaml  # type: ignore
        except Exception:
            raise Unsupported("YAML→JSON 需要 pyyaml")
        dst.write_text(json.dumps(yaml.safe_load(text), ensure_ascii=False, indent=1), encoding="utf-8")
        return "json"

    # 自己写 OOXML / RTF：文本段落直接拼，不用 LibreOffice
    if out_fmt in ("docx", "rtf"):
        try:
            import ebook as _ebook
        except Exception as e:  # noqa: BLE001
            raise Unsupported(f"写 {out_fmt} 需要 ebook 模块：{e}")
        paras = [l for l in text.replace("\r\n", "\n").split("\n") if l.strip()]
        _ebook.write_book(out_fmt, src.stem, paras, None, dst,
                          pymupdf if HAS_PYMUPDF else None, text_to_pdf)
        return out_fmt
    # 文本 → 图片：先按 A4 排成 PDF，再渲染首页
    if out_fmt in ("jpg", "jpeg", "png", "webp", "bmp", "tiff"):
        tmp = dst.with_suffix(".pdf")
        text_to_pdf(text, tmp, src.stem)
        try:
            pdf_render(tmp, dst)
        finally:
            tmp.unlink(missing_ok=True)
        return out_fmt
    # 剩下的是文本 → 文本/PDF/HTML
    if out_fmt == "pdf":
        if in_ext in (".md", ".markdown"):
            tmp = dst.with_suffix(".rendered.html")
            tmp.write_text(f"<html><meta charset='utf-8'><body>{_md_to_html(text)}</body></html>",
                           encoding="utf-8")
            try:
                if CHROME:
                    return url_to_file(tmp.resolve().as_uri(), dst)
                return text_to_pdf(_html_to_text(text), dst)
            finally:
                tmp.unlink(missing_ok=True)
        return text_to_pdf(text, dst)
    if out_fmt in ("html", "htm"):
        if in_ext in (".md", ".markdown"):
            dst.write_text(f"<html><meta charset='utf-8'><body>{_md_to_html(text)}</body></html>",
                           encoding="utf-8")
        else:
            esc = text.replace("&", "&amp;").replace("<", "&lt;")
            dst.write_text(f"<html><meta charset='utf-8'><body><pre>{esc}</pre></body></html>",
                           encoding="utf-8")
        return "html"
    if out_fmt in ("txt", "md"):
        dst.write_text(_html_to_text(text) if in_ext in (".md", ".markdown") else text, encoding="utf-8")
        return out_fmt
    if out_fmt == "csv" and in_ext in (".json",):
        data = json.loads(text)
        if isinstance(data, list) and data and isinstance(data[0], dict):
            import csv as _csv

            with open(dst, "w", newline="", encoding="utf-8") as f:
                w = _csv.DictWriter(f, fieldnames=list(data[0].keys()))
                w.writeheader()
                w.writerows(data)
            return "csv"
    if out_fmt == "csv":
        _text_to_csv(text, dst)
        return "csv"
    # 行列表类：纯文本转成 JSON 数组 / YAML 列表（一行一项，去掉首尾空行）
    if out_fmt in ("json", "yaml"):
        lines = [l for l in text.replace("\r\n", "\n").split("\n") if l.strip()]
        if out_fmt == "json":
            dst.write_text(json.dumps(lines, ensure_ascii=False, indent=1), encoding="utf-8")
            return "json"
        try:
            import yaml  # type: ignore
        except Exception:
            raise Unsupported("转 YAML 需要 pyyaml")
        dst.write_text(yaml.safe_dump(lines, allow_unicode=True, sort_keys=False), encoding="utf-8")
        return "yaml"
    # 纯文本转邮件：写一封带正文的 .eml（MIME，UTF-8，base64 正文）
    if out_fmt == "eml":
        import base64
        import email.message

        msg = email.message.EmailMessage()
        msg["Subject"] = src.stem
        msg["From"] = "aconvert-local@localhost"
        msg["To"] = "aconvert-local@localhost"
        plain = text if in_ext in (".txt", ".md", ".markdown") else _html_to_text(text)
        msg.set_content(plain, charset="utf-8", cte="base64")
        dst.write_bytes(msg.as_bytes())
        return "eml"
    raise Unsupported(f"{in_ext} → {out_fmt} 这条组合需要 LibreOffice")


def ebook_convert(src: Path, dst: Path, opts: dict | None = None) -> str:
    """电子书：能自己读写的先自己来，专有格式交给 Calibre。"""
    target = dst.suffix.lstrip(".").lower()
    try:
        import ebook as _ebook
    except Exception:  # noqa: BLE001
        _ebook = None
    if _ebook is not None:
        try:
            title, paras, cover = _ebook.read_book(src, pymupdf if HAS_PYMUPDF else None)
            _ebook.write_book(target, title, paras, cover, dst,
                              pymupdf if HAS_PYMUPDF else None, text_to_pdf)
            if dst.exists() and dst.stat().st_size:
                return f"builtin:{target}"
        except Exception as e:  # noqa: BLE001
            builtin_err = str(e)
        else:
            builtin_err = ""
    else:
        builtin_err = "内置电子书模块不可用"
    if SOFFICE and target in ("doc", "odt"):
        # 先用自己的写入器做一份 docx，再让 LibreOffice 转成 Word 97 / ODT
        try:
            title, paras, cover = _ebook.read_book(src, pymupdf if HAS_PYMUPDF else None)
        except Exception as e:  # noqa: BLE001
            raise Unsupported(f"读不了这个电子书：{e}")
        tmp = dst.parent / f".lo_{os.getpid()}_{dst.stem}.docx"
        try:
            _ebook.write_book("docx", title, paras, cover, tmp,
                              pymupdf if HAS_PYMUPDF else None, text_to_pdf)
            return office_convert(tmp, dst)
        finally:
            tmp.unlink(missing_ok=True)
    if EBOOK_CONVERT:
        code, out = run([EBOOK_CONVERT, str(src), str(dst)], timeout=900)
        if dst.exists() and dst.stat().st_size:
            return out
        raise Unsupported(f"Calibre 转换失败：{out[-400:]}")
    raise Unsupported(f"电子书转 {target} 需要 Calibre（未安装）：{builtin_err}")


def _soffice_convert(src: Path, fmt: str, outdir: Path) -> Path | None:
    """跑一次 soffice，返回产物路径（没有就是 None）。"""
    code, out = run(
        [SOFFICE, "--headless", "--convert-to", fmt, "--outdir", str(outdir), str(src)],
        timeout=600,
    )
    p = outdir / (src.stem + "." + fmt)
    if p.exists() and p.stat().st_size:
        return p
    _soffice_convert.last = out          # 给上层拼错误信息
    return None


_soffice_convert.last = ""


LEGACY_ALT = {"doc": "docx", "xls": "xlsx", "ppt": "pptx"}


def office_convert(src: Path, dst: Path) -> str:
    if not SOFFICE:
        raise Unsupported("需要 LibreOffice（未安装）：文档与电子书转换依赖它")
    fmt = dst.suffix.lstrip(".")
    # soffice 对非 ASCII 文件名/路径很不稳（会报 no export filter，路径里全是乱码），
    # 所以统一先复制成纯 ASCII 名在临时目录里转，转完再搬回目标名
    tmp = Path(tempfile.mkdtemp(prefix="lo_"))
    try:
        safe = tmp / ("in" + src.suffix.lower())
        shutil.copyfile(src, safe)
        produced = _soffice_convert(safe, fmt, tmp)
        # txt/csv 这类纯文本源导不出 doc/xls/ppt，先转成对应的 OOXML 再降级
        if produced is None and fmt in LEGACY_ALT:
            mid = _soffice_convert(safe, LEGACY_ALT[fmt], tmp)
            if mid is not None:
                produced = _soffice_convert(mid, fmt, tmp)
        if produced is None:
            out = _soffice_convert.last or ""
            if "could not be loaded" in out:
                raise Unsupported(
                    f"LibreOffice 打不开这个文件（可能已损坏，或者不是真正的 {src.suffix[1:]} 文件）"
                )
            raise Unsupported(
                f"LibreOffice 转不出 {fmt}（源文件是 {src.suffix.lstrip('.').lower() or '未知'}，"
                f"这一步没有对应的导出过滤器）"
            )
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(produced), str(dst))
        return _soffice_convert.last or ""
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------- 站点顶部「快捷转换」（任意文件 → 28 种格式） ----------------
QFORMAT_GROUPS: list[tuple[str, list[str]]] = [
    ("文档格式", ["pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "html", "txt"]),
    ("图片格式", ["jpg", "png", "gif", "bmp", "webp", "svg", "ico"]),
    ("视频格式", ["mp4", "mov", "mkv", "wmv", "webm", "avi"]),
    ("音频格式", ["mp3", "m4a", "wav", "wma", "ogg", "aac"]),
]
_EXT_CAT: dict[str, str] = {}
for _e in ("mp4 mov mkv avi wmv flv webm rm swf mpg mpeg m4v ts m2ts mts 3gp vob ogv asf divx").split():
    _EXT_CAT["." + _e] = "video"
for _e in ("mp3 m4a wav wma ogg aac flac amr ra au aiff aif opus ac3 ape mka").split():
    _EXT_CAT["." + _e] = "audio"
for _e in ("jpg jpeg png gif bmp tif tiff webp svg psd dds exr hdr jp2 j2k ppm pgm pbm "
           "pnm xbm xpm tga pcx cur heic heif avif dng cr2 nef arw raf").split():
    _EXT_CAT["." + _e] = "image"
for _e in "doc docx xls xlsx ppt pptx odt ods odp rtf txt md markdown html htm csv json yaml yml xml log".split():
    _EXT_CAT["." + _e] = "document"
for _e in "epub mobi azw azw3 fb2 lit pdb rb lrf cbr cbz".split():
    _EXT_CAT["." + _e] = "ebook"
for _e in "zip 7z rar tar gz bz2 xz tgz".split():
    _EXT_CAT["." + _e] = "archive"
_EXT_CAT[".pdf"] = "pdf"


def guess_category(ext: str) -> str:
    return _EXT_CAT.get(ext.lower(), "")


def _clean_stem(p: Path) -> str:
    import re as _re

    return _re.sub(r"^[0-9a-f]{12}_", "", p.stem)


def quick_convert(src: Path, od: Path, target: str, opts: dict | None = None) -> Path:
    """站点每页顶部那个「任意文件 → 指定格式」的快捷框。"""
    opts = opts or {}
    src_cat = guess_category(src.suffix)
    stem = _clean_stem(src)
    dst = od / (stem + "." + target)
    if not src_cat:
        raise Unsupported(f"不认识的输入格式 {src.suffix or '(无扩展名)'}，请用分类页")

    if target in ("doc", "docx", "xls", "xlsx", "ppt", "pptx"):
        dst = od / (_clean_stem(src) + "." + target)
        if src_cat == "pdf":
            pdf_to_any(src, dst, target)
        elif src_cat == "document":
            convert_document(src, dst, opts)
        else:
            office_convert(src, dst)
        return dst
    if target == "pdf":
        if src_cat in ("video", "audio"):
            raise Unsupported("音视频转 PDF 不支持，请先截图或用文档/图片分类")
        if src_cat == "pdf":
            dst = od / (_clean_stem(src) + "_compressed.pdf")
            pdf_op([src], dst, "compress", opts)
        elif src_cat == "image":
            convert_image(src, dst, opts)
        elif src_cat == "ebook":
            ebook_convert(src, dst)
        else:
            convert_document(src, dst, opts)
        return dst
    if target in ("html", "txt"):
        if src_cat == "document":
            convert_document(src, dst, opts)
        elif src_cat == "pdf":
            pdf_op([src], dst.with_suffix(".txt"), "extract", {"extractiontype": "1"})
            return dst.with_suffix(".txt")
        elif src_cat == "ebook":
            ebook_convert(src, dst)
        else:
            raise Unsupported(f"{src.suffix} 转 {target} 不支持")
        return dst
    if target in ("jpg", "png", "gif", "bmp", "webp", "svg"):
        if src_cat == "pdf":
            pdf_render(src, dst)
        elif src_cat == "video" and target == "gif":
            vf = ("fps=10,scale=480:-1:flags=lanczos,split[a][b];"
                  "[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer")
            code, out = run([FFMPEG, "-y", "-i", str(src), "-vf", vf, "-loop", "0", str(dst)], timeout=900)
            if not dst.exists():
                raise Unsupported(f"GIF 生成失败：{out[-400:]}")
            return dst
        elif src_cat == "video":
            run([FFMPEG, "-y", "-i", str(src), "-frames:v", "1", "-f", "image2", str(dst)], timeout=300)
        elif src_cat == "image":
            convert_image(src, dst, opts)
        elif src_cat == "ebook":
            ebook_convert(src, dst)
        else:
            raise Unsupported(f"{src.suffix} 转 {target} 不支持")
        return dst
    if target == "ico":
        make_icon(src, dst, opts.get("icontype", "2"))
        return dst
    if target in VIDEO_CODECS:
        convert_media(src, dst, opts)
        return dst
    if target in AUDIO_CODECS:
        convert_media(src, dst, opts)
        return dst
    raise Unsupported(f"快捷转换不支持 {target}")


def url_to_file(url: str, dst: Path) -> str:
    if not CHROME:
        raise Unsupported("网页转 PDF 需要 Chrome/Edge（未找到）")
    fmt = dst.suffix.lstrip(".").lower()
    cmd = [CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--no-pdf-header-footer",
           f"--print-to-pdf={dst}", url]
    if fmt in ("png", "jpg", "img"):
        cmd = [CHROME, "--headless=new", "--disable-gpu", f"--screenshot={dst}", "--window-size=1440,900", url]
    code, out = run(cmd, timeout=180)
    if not dst.exists():
        raise Unsupported(f"网页抓取失败：{out[-500:]}")
    return out



