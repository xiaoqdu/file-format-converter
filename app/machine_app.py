"""aconvert 加工机 —— 独立桌面窗口（不经过浏览器，没有地址栏和标签页）。

启动时先在后台线程里跑本地服务（默认 8770），再用系统自带的 WebView2 开一个窗口，
直接落在 /machine 那个「机器」界面上。关掉窗口，进程和服务一起退出。

用法：
    .venv\\Scripts\\pythonw.exe app\\machine_app.py        （无控制台，日常用这个）
    .venv\\Scripts\\python.exe  app\\machine_app.py --debug （带日志，排查用）
    app\\machine_app.py --page machine                （打开旧的「加工机」页面）
"""
from __future__ import annotations

import os
import socket
import sys
import threading
import time
from pathlib import Path

APP = Path(__file__).resolve().parent


def _home() -> Path:
    """外部引擎（ffmpeg/ImageMagick/LibreOffice/Calibre/Tesseract/wimlib）所在的程序根目录。"""
    env = os.environ.get("ACONVERT_HOME")
    if env:
        return Path(env)
    start = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else APP.parent
    # 打包后 exe 常在 dist\xxx\ 里，往上找几层，认「同时有 bin 和 app」的那个目录
    for base in [start, *start.parents][:4]:
        if (base / "bin").is_dir() and (base / "app").is_dir():
            return base
    return start


ROOT = _home()
os.environ.setdefault("ACONVERT_HOME", str(ROOT))
sys.path.insert(0, str(APP))

PORT = int(os.environ.get("ACONVERT_PORT", "8770"))
TITLE = "文件格式转换器"
SIZE = (1400, 940)
PAGES = {"forge": "/forge", "machine": "/machine"}


def port_open(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.25)
        return s.connect_ex(("127.0.0.1", port)) == 0


def start_server() -> bool:
    """已经在跑就直接用；否则起一个后台服务线程。返回是否由本进程启动。"""
    if port_open(PORT):
        return False
    import server

    # 打包后静态目录可能被塞到别的位置，按 machine.html 实际存在的位置校正一次
    if not (server.STATIC / "machine.html").exists():
        for cand in (APP / "static",
                     Path(getattr(sys, "_MEIPASS", "") or ".") / "app" / "static",
                     Path(getattr(sys, "_MEIPASS", "") or ".") / "static"):
            if (cand / "machine.html").exists():
                server.STATIC = cand
                break

    srv = server.ThreadingHTTPServer(("127.0.0.1", PORT), server.Handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    for _ in range(120):                      # 等它真的能连上再开窗
        if port_open(PORT):
            break
        time.sleep(0.05)
    return True


def main() -> int:
    import webview

    argv = sys.argv[1:]
    page = "forge"
    if "--page" in argv:
        page = argv[argv.index("--page") + 1]
    url = f"http://127.0.0.1:{PORT}" + PAGES.get(page, "/forge")
    start_server()                            # 已经在跑就复用，没跑就起一个
    if "--url" in argv:                       # 只换打开的地址，服务照起
        url = argv[argv.index("--url") + 1]
    own = True

    webview.create_window(
        TITLE, url,
        width=SIZE[0], height=SIZE[1], min_size=(1100, 720),
        background_color="#040b12", text_select=False,
    )
    try:
        webview.start()                       # 阻塞到窗口关闭
    finally:
        if own and port_open(PORT):
            pass                              # 服务是守护线程，进程退出即结束
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
