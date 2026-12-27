# 文件格式转换器（File Format Converter）

把 `aconvert.com` 的九类转换搬到自己电脑上跑：文件不上传、不限制大小、不限次数。

## 界面

**桌面主界面（`/forge`，窗口默认打开这一页）** —— 四块面板：文件区域 / 文件类型按钮区域 / 文件格式转换加工区域 / 转换后文件存放区域。类型区按「文档 · 图片 · 视频 · 音频 · 其他」五组排列，每个格式用自己的图形图标，实测不可用的直接灰掉。

![桌面主界面（中文）](docs/screenshots/forge-zh.jpg)

![桌面主界面（English）](docs/screenshots/forge-en.jpg)

**网页工作台（`/`）** —— 九类转换入口、快捷转换、23 件工具箱，以及文档编辑器 / Base64 / 大小写 / 图片编辑四页。

![网页工作台（中文）](docs/screenshots/workbench-zh.png)

![网页工作台（English）](docs/screenshots/workbench-en.png)

![文档编辑器](docs/screenshots/editor-en.png)

![Base64 编解码](docs/screenshots/base64-en.png)

右上角的按钮切换中英双语（按钮上显示的是要切过去的语言），网页与桌面窗口共用同一个设置。

## 启动

双击 `start.bat`（首次会自动打开浏览器到 `http://127.0.0.1:8770/`）。

## 现在能做什么



下表全部是**实测数字**，来源是 `work/audit_cover.py`（按九类全目标逐条真跑，再和程序自己的声明对照）；界面上的"可用 X / Y 种"也读同一个来源，不是手写。

| 分类   | 输出格式数 | 引擎                                          | 实测可产出                                                              |
| ---- | ----- | ------------------------------------------- | ------------------------------------------------------------------ |
| 视频   | 16    | FFmpeg                                      | **16/16**（含 `rm` 走 rv20+real\_144、`swf` 走 flv1+mp3、`m2ts`/`vob`） |
| 音频   | 14    | FFmpeg                                      | **14/14**（含 `ra` 走 real\_144）                                       |
| 图片   | 90    | ImageMagick + Pillow + WPF + 自写编码器          | **82/90**（差 `rfg eits fpx jbig ttf woff woff2 eot`）                  |
| 文档   | 28    | PyMuPDF + Chrome + LibreOffice               | **20/28**（差 `ppt pptx odp mht xps oxps msg ldif`）                    |
| 电子书  | 22    | 内置 EPUB/OPF 引擎 + LibreOffice + Calibre      | **22/22**（专有格式由 Calibre 接管）                                          |
| 压缩包  | 4     | 标准库 + py7zr + wimlib                        | **4/4**（`wim` 走 wimlib-imagex）                                           |
| PDF  | 24    | pikepdf + PyMuPDF + LibreOffice             | **14/24**（差 `csv xls xlsx ppt pptx odp ods swf xps psd`）             |
| 图标   | 1     | ImageMagick                                 | **1/1**                                                            |
| 网页   | 3     | Chrome headless                             | **3/3**                                                            |
| **合计** | **202** | —                                        | **176/202**                                                        |
| 快捷转换 | 28    | 自动路由                                        | **14/14 抽样通过**（站点每页顶部那个框；按源扩展名自动派类）                              |
| 工具箱  | 23    | FFmpeg / ImageMagick / pikepdf / PyMuPDF    | **23/23 全部走 HTTP 全链路通过**                                           |

## 数字口径（怎么保证界面和实测不打架）

1. **唯一数字来源**：`app/engines.py` 的 `availability()`。它按当前机器真实具备的能力（是否存在 ffmpeg、ImageMagick、wimlib、`ebook-convert`、LibreOffice，以及各格式的编码器清单）算出「每类总数 / 能产出数 / 缺哪些及原因」，通过 `/api/config` 交给前端。
2. **界面完全跟随它**：分类卡显示「可用 X / Y 种」，非满格加"部分可用"角标；目标下拉里把缺的打灰并直接写明原因（例如"不可用：需要 Calibre（未安装）"、"不可用：LibreOffice 也没有能产出它的导出过滤器"），不会让你选了以后才失败。
3. **实测脚本对着它审**：`work/audit_cover.py` 直连引擎把 202 个目标逐个真跑一遍，再和 `availability()` 逐项比对，不一致就以退出码 1 报错。当前输出：**合计 实测 176/202，声明 175/202，声明与实测完全一致**。
4. **工具箱单独审**：`work/audit_tools.py` 走 HTTP（上传 → 建任务 → GET 轮询 → 下载）把 23 件工具全过一遍，当前 **23/23**。

## LibreOffice 是怎么装进来的

`winget` 装不了（返回 1602），官方源 `download.documentfoundation.org` 只有约 119 B/s，**清华镜像 `mirrors.tuna.tsinghua.edu.cn/libreoffice/` 是通的**（实测 40 MB/s 级），从那里取了 26.2.7 的 Windows x86-64 包（373,121,024 字节，Authenticode 签名核过：`CN=The Document Foundation`，状态 Valid）。

`msiexec /i ... /qn` 需要管理员权限，当前账号没有，所以改用 **MSI 管理安装解包**：`msiexec /a <msi> /qn TARGETDIR=bin\lo`，把整套程序解到项目目录里，**不需要管理员权限、不写注册表、可整块删除**。`app/engines.py` 的 `SOFFICE` 探测顺序改成先找 `bin/lo/program`，再找 `C:\Program Files\LibreOffice\program`，所以装上装不上都能自动识别。

装上之后多出来的能力（都已实测，产物过魔数核对）：

- **文档**：`doc`（Word 97）、`odt`（走 docx 中转）、`xls`/`xlsx`/`ods`（走 CSV 中转）；另外补了三条自己写的小路：纯文本 → `csv`（一行一格）、`json`/`yaml`（行列表）、`eml`（MIME 邮件）。
- **PDF**：`docx`/`rtf`（PyMuPDF 抽文字后用自己的写入器重排，属"文本版"，保留文字与页码不保留原版式）、`doc`/`odt`（再经 LibreOffice 一趟）、`xml`。
- **电子书**：`doc`（先写 docx 再转 Word 97 二进制）。
- **文档编辑器**：`.doc`/`.xls`/`.ppt` 现在能直接载入（`app/docedit.py` 转成文本/CSV 再铺开），不再只报"请另存为 docx"。

**它仍然做不到的**（不是偷懒，是这版 LibreOffice 里没有对应导出过滤器，实测报 `no export filter`）：`mht`/`xps`/`oxps`（文档）、`ppt`/`pptx`/`odp`（文本转演示文稿，需要模板），`msg`/`ldif`；PDF 侧的 `xls`/`xlsx`/`ods`/`csv`/`ppt`/`pptx`/`odp`/`swf`/`xps`（PDF 里没有表格结构，LibreOffice 也只能把 PDF 当图形导入）。这些在下拉里就是灰色的，并写明原因。


**电子书这一类的实际口径**：电子书绝大多数本质是「zip 容器 + XHTML 正文 + OPF 元数据」，所以没等 Calibre，直接自己实现了一层 `app/ebook.py`：



* **读**：`epub`（解析 container.xml → OPF → spine 顺序，顺带取封面图）、`docx`（解 `word/document.xml`）、`pdf`（PyMuPDF 抽文字）、`html`、`txt`、`fb2`

* **写**：`epub`（3.0 规范：mimetype 必须首项且 STORED、container.xml、OPF、nav.xhtml、cover）、`txt`、`txtz`、`html`、`zip`（站点标作 HTML）、`htmlz`、`oeb`、`rtf`（中文走 `\uNNNN?` 转义）、`docx`（自己拼 OOXML 三个 part）、`pdf`、`fb2`、`jpg`/`png`（有封面出封面，没有就把书名和前 16 行排成封面卡）

**13/22 是自己能产的**，逐个验证方式：EPUB 首项是未压缩的 `mimetype`、内容 `application/epub+zip`、OPF 声明齐全，且**回读对比正文段数与原文一致**（只多一行标题）；DOCX 用同一套 reader 回读，79 段全部对上；RTF 检查中文 unicode 转义与 `}` 收尾；`doc` 由 LibreOffice 收尾，产物头是 `D0 CF 11 E0`（真 OLE 复合文档）。

剩下 9 种 `azw3 lit lrf mobi pdb pmlz rb snb tcr` 交给 Calibre，**现在已经在跑**：`audit_cover` 实测电子书 **22/22**，抽查产物头都对得上（`lit` → `ITOLITLS`、`snb` → `SNBP000B`、`lrf` → `L\0R\0F\0`、`tcr` → `!!8-Bit!!`、`mobi`/`azw3` → PalmDOC 头，`pmlz` → zip）。

Calibre 是这么装进来的：源站 `download.calibre-ebook.com` 慢到 3–24 KB/s，186,881,288 字节拖了几轮后台续传才下完（签名核过：`CN=Kovid Goyal`，Valid）；装法是**便携版**——直接跑安装器并给目标目录 `<installer> bin\calibre --silent`，它会自己解出 `Calibre Portable\Calibre\ebook-convert.exe`，不需要管理员权限、不写注册表。`engines.py` 的 `EBOOK_CONVERT` 现在按 `bin\calibre\Calibre Portable\Calibre` → `bin\calibre\Calibre` → `C:\Program Files\Calibre2` 的顺序找，找到谁就用谁；没装的时候会自动退回内置引擎，不报错。

**文档这一类的实际口径**（为什么是 20/28）：文本类输入（`txt md csv json yaml html`）能自己产出的有 15 种 —— `pdf html txt md docx rtf jpg png webp bmp tiff csv json yaml eml`，PDF 由 PyMuPDF 排版（中文用 `china-s` 字体）或 Chrome 打印，图片由 PDF 首页渲染；装了 LibreOffice 后再多 5 种 —— `doc odt xls xlsx ods`（`doc`/`odt` 走 docx 中转，表格三兄弟走 CSV 中转）。差的 8 种是 `ppt pptx odp`（文本转演示文稿要模板）、`mht xps oxps`（这版 LibreOffice 没有对应导出过滤器）、`msg ldif`（Outlook 二进制 / 通讯录格式）。输入是 `.docx/.doc/.xls...` 时现在直接交给 LibreOffice 解析，坏文件会明确说"打不开（可能已损坏）"，不会假装成功。

**PDF 这一类为什么是 14/24**：24 个目标里 10 个差 —— `csv xls xlsx ods`（PDF 里没有表格结构可还原）、`ppt pptx odp`、`swf`、`xps`、`psd`（Pillow 只有读取器）。真正实现的 14 个是：`pdf`（原样重写）、`txt` / `html`（PyMuPDF 逐页抽文本，输出带"第 N 页"分节；**扫描件自动走 OCR**）、`jpg png tiff bmp pnm pcx`（逐页渲染）、`docx rtf`（抽文字后用自己的写入器重排，文本版）、`doc odt`（再经 LibreOffice 一趟）、`xml`。PDF 的**操作类**能力（合并/拆分/旋转/加密/解密/压缩/抽内容）不在这 24 个目标里，属于工具箱那 23 件，全部通过。

**扫描件 PDF 转文档不再报错（2026-12-26）**：`单页手机拍照的扫描 PDF` 这种单页手机拍照、只有一张图、没有文字层的 PDF，以前转 `doc`/`docx`/`odt` 会直接说"没有可抽取的文字层"，转 `doc` 还会因为路径里的中文被 LibreOffice 塞成乱码而报 `no export filter for …èé….doc`。现在两条都改掉了：

* `engines._docx_from_page_images()`：没有文字层时，用 PyMuPDF 按 200 dpi 把每页渲成 PNG，再**纯手写 OOXML**（zip + `word/document.xml` + `word/media/pageN.png`，页面尺寸取原 PDF 的 pt 值）打成 docx，读起来和原件一模一样；`doc`/`odt`/`rtf` 再交给 LibreOffice 降级。实测：同一份签字页 PDF → docx 2.90 MB / doc 2.93 MB（头 `D0 CF 11 E0`）/ odt 2.98 MB，回渲 PDF 仍是 A4 单页 1 张图。
* `engines.office_convert()`：先复制成**纯 ASCII 临时名**在临时目录里转，转完再搬到目标中文名，彻底避开 soffice 的乱码路径；`txt`/`csv` 这类纯文本源导不出 `doc`/`xls`/`ppt` 时，按 `LEGACY_ALT` 先转成 `docx`/`xlsx`/`pptx` 再降级。实测中文名：`txt→doc/docx/odt` 全 OK、`docx→doc/odt/rtf/pdf` 全 OK。
* `engines.pdf_to_any()`：PDF 进来时**按目标格式分派引擎**，不再一律丢给 soffice（LibreOffice 把 PDF 当图形导入，导不出 docx，会报"没有对应的导出过滤器"）。`docx/doc/odt/rtf` → `pdf_to_doc`，`txt/html` → 抽文本、图片 → 逐页渲染、`xls/xlsx/ods/csv` → 明确拒绝并说明 PDF 没有表格结构。`convert_document()` 和 `quick_convert()` 都在入口处转到它，所以「文件类型区点 DOCX 再加工」和「PDF 分类下选 DOCX」两条路都对。实测同一份 9 页文字版 PDF：`document/docx`、`document/doc`、`pdf/docx`、`pdf/doc` 四种组合全部 done（docx 12.4 KB / 302 段、doc 34.3 KB）。

**OCR 已经真的能用了**（Tesseract 5.5.6，装在 `bin\ocr`）。规则三条：

* **留空 OCR 语言** → 先按正常路径抽文字层，抽出来是空的（扫描件）才自动落 OCR，用 `eng+chi_sim`。

* **选了语言** → 直接强行走 OCR（哪怕原 PDF 有文字层），按选的语言识别；站点那 40 项编号在 `engines.OCR_LANG_MAP` 里翻成 Tesseract 语言码（`49`→`chi_sim`、`50`→`chi_tra`、`47`→`jpn`、`48`→`kor`…）。选一个本机没有的语言会明确报错，不会悄悄退回英文。

* **实现**：页面按 300 dpi 用 PyMuPDF 渲成 PNG，再逐页喂给 `tesseract <png> stdout -l <lang> --psm 3`，中间图放临时目录、跑完删掉。

装法：`digi.bib.uni-mannheim.de` 的官方 Windows 目录直接 403（各种 UA 都不行），改走 **conda-forge**——`conda create -y -p bin\ocr -c https://mirrors.tuna.tsinghua.edu.cn/anaconda/cloud/conda-forge --override-channels tesseract`，装出 `bin\ocr\Library\bin\tesseract.exe` 和 `bin\ocr\share\tessdata`（**自带 125 种语言**，含 `chi_sim`/`chi_tra`/`jpn`/`kor`/`osd`，正好覆盖站点那 128 项里的常用项）。程序调它时会显式设 `TESSDATA_PREFIX`，不依赖系统环境变量。踩过的坑：语言包不能中途断点重下——半截文件大小看着正常，`tesseract` 会报 `Error opening data file`；`eng`/`osd` 就是这样被覆盖坏的，从 conda 包缓存里找不到原件（是硬链接），最后重新完整下载才修好。

OCR 自测两份：`work/probe_ocr.py`（直连引擎：扫描件自动 OCR、强制中/英文、单图识别、未知语言必须报错）与 `work/probe_ocr_http.py`（走 HTTP 全链路：上传 → 建任务 → GET 轮询 → 下载 txt 验字），当前都是全 OK。

**`wim` 也能打了**（wimlib 1.14.4，装在 `bin\wimlib`）。WIM 只能整目录捕获，所以做法是：把要打包的文件先摆进一个临时目录 `<stem>\`，再 `wimlib-imagex capture <dir> <dst> --compress=LZX --quiet`，跑完删临时目录。校验两道：产物开头必须是 `MSWIM\0\0\0`，并且 `wimlib-imagex apply` 回读后与原件**逐字节相同**（`src_image.png` 16451 B、`doc_sample.txt` 3520 B 都对上）。压缩包这一类因此从 3/4 变 **4/4**，九类合计 **176/202**。

**快捷转换**（对应站点每页顶部的 `qformat` 框）：拖一个任意文件，选 28 种常见格式里的一个，程序按源文件扩展名自动判断类别并派给对应引擎。四组选项与站点完全一致 —— 文档 9（pdf doc docx xls xlsx ppt pptx html txt）、图片 7（jpg png gif bmp webp svg ico）、视频 6（mp4 mov mkv wmv webm avi）、音频 6（mp3 m4a wav wma ogg aac）。视频转 GIF 走 `palettegen`+`paletteuse` 双 pass，不是抽单帧。

图片这一类的缺口从 16 种收到 8 种：`rfg eits fpx jbig ttf woff woff2 eot`。

程序对任何做不到的格式**明确报错而不是写假文件**——`check_magic()` 会核对产物魔数，一旦发现引擎把 PNG 数据塞进 `.ttf`/`.eot` 这类容器就拒绝并报 "无可用编码器"。这是刻意设计：宁可说做不到，也不交付坏文件。

### 这轮补上的 8 种，各自怎么做的



| 格式              | 做法                                                                                                     | 有效性怎么验的                                                       |
| --------------- | ------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------- |
| `heic` / `heif` | ImageMagick 的 libheif 只带解码器，改用 **pillow-heif**（自带 x265 编码）                                             | IM 回读：800×600 srgb                                            |
| `jxr` / `wdp`   | IM 的 jxr 走 `JXREncApp.exe`（jxrlib，本机没有），改用 **Windows 自带 WPF&#x20;**`WmpBitmapEncoder`（它就是 JPEG XR 编码器） | WPF `BitmapDecoder` 回读：800×600 Bgr32                          |
| `xwd`           | IM 这个 build 不认 xwd，**按 X11 XWD v7 规范自己写编码器**（ZPixmap / TrueColor 24 位）                                 | 另写独立解码器（不复用编码代码）：头部字段、数据长度、中心像素 `(255,200,60)` 与源图完全一致        |
| `icns`          | **自己拼 ICNS 容器**，11 档尺寸各塞一张 PNG（icp4…ic14）                                                              | 逐 chunk 解析，11 段 PNG 全部可被 Pillow 打开                            |
| `rad`           | 用 IM 的 `hdr:` coder 写（Radiance RGBE），扩展名保持 `.rad`                                                      | IM 回读 800×600；中心像素 57%/3.9% 即 sRGB 200/60 的**线性值**，符合 RGBE 语义 |
| `jpt`           | 用 IM 的 `jp2:` coder 写 JPEG-2000，扩展名 `.jpt`                                                             | 改名为 `.jp2` 后 IM 正常识别 `JP2 800×600`                            |
| `p7`            | `p7` 就是 Netpbm **PAM**（文件以 `P7` 开头），走 `pam:` coder                                                     | IM 回读 800×600 srgb                                            |

剩下 8 种为什么不做，逐条说清：



* `ttf` / `woff` / `woff2` / `eot`：这是**字体**格式。ImageMagick 对它们只有读能力（`-list format` 里是 `r--`），"图片转字体" 本身不成立，站点也没有对应的 `/format/` 说明页 —— 下拉里出现这几项，是因为站点那份清单直接来自 IM 的格式表。

* `fpx`（FlashPix）：OLE 复合文档容器，没有任何在维护的开源写入器。

* `jbig`：JBIG1 编码器（jbigkit）不在本机，pip 也没有可直接用的包。

* `rfg` / `eits`：站点下拉里的历史遗留项，没有 `/format/` 说明页，也没有可对应的公开格式定义。

工具箱 23 件（`work/audit_tools.py` 实测 **23/23**）：视频切割 / 合并 / 压缩 / 提取轨道 / 旋转 / 裁剪 / 加边框，音频切割 / 合并 / 压缩 / 提取，图片缩放 / 旋转 / 压缩 / 裁剪 / 拼接，PDF 合并 / 拆分 / 旋转 / 加密 / 解密 / 压缩 / 内容提取（文本・图片・字体・附件）。

冒烟测试 `work/smoke.py` 覆盖 43 个用例，当前 **43/43 通过**；数字口径的两把尺子是 `work/audit_cover.py`（九类 202 个目标直连引擎 + 与 `availability()` 对照，不一致退出 1）和 `work/audit_tools.py`（23 件工具走 HTTP 全链路）。另有 `work/probe_doc.py`（文档 12 例）、`work/probe_quick.py`（快捷转换 14 例）、`work/probe_image.py`（图片 90 种探测）、`work/probe_av.py`（音视频）、`work/probe_text.py`（Base64/大小写/图片编辑 23 例）、`work/probe_docedit.py`（编辑器载入 7 类 + 保存 5 类）。

> 2026-12-26 复核（装 LibreOffice + Calibre + Tesseract 之后重跑）：`smoke 43/43`、`probe_text 23/23`、`probe_doc 12/12`、`probe_quick 14/14`、`probe_image 82/90`、`probe_av 16/16 + 14/14`、`probe_ebook 22/22`、`probe_ocr` 全 OK（含中文 6/6 命中）、`probe_ocr_http` 全链路 OK、`probe_docedit` 载入/保存全 OK、`audit_cover 实测 176/202 = 声明 176/202`、`audit_tools 23/23`，界面「可用 X / Y 种」与 README 表格同源于 `availability()`。

产物结果区每个文件后面有 “打开文件夹”，会直接在资源管理器里选中该文件（`/api/reveal`）。

## 批量队列

一次拖入多个文件时，不再是一个个等也看不到进度，而是：



* 每个文件一行，独立显示 **待上传 → 上传中 → 排队中 → 处理中 → ✓ / ✗**

* 上传并发 3 路，转换任务各自独立；某个文件失败只标红它自己（附报错原因），不影响其他

* 成功的行直接给下载链接 + “打开” 按钮；状态区是汇总 “完成 3 个，失败 1 个”

* 产物名会去掉内部的 12 位上传 id 前缀，用回原文件名

`app/static/_qtest.html` 是自测页：打开就用 4 个临时 txt 跑一遍批量队列，验证队列逻辑（日常使用不需要它）。

## 文档编辑器（对应站点 `/document/edit/`）

站点这一页用的是 TinyMCE + 一个 textarea：Load File 把文档转成可编辑 HTML，Save File 存成一个 HTML 文件，然后让你拿那个 HTML 再去转换器转别的格式。本地版按同样思路做，但把最后那步省了：直接就能存成别的格式。

**载入**（`app/docedit.py`）：`html` `txt/md/csv` `docx` `xlsx` `pptx` `odt` `ods` `odp` `rtf` `pdf` `epub`。



* `docx` / `xlsx` / `pptx` / `odt` / `ods` / `odp` 都是 zip + XML，自己解：docx 取 `word/document.xml` 的 `w:p`，xlsx 读 `sharedStrings.xml` 还原共享字符串再逐行还原，pptx 按 `slideN.xml` 分页取 `a:t`，odt/ods/odp 读 `content.xml`

* `rtf` 反解 `\uNNNN?`（我们自己写 RTF 时用的就是这套转义，回读能对上）

* `doc` / `xls` / `ppt` 是 Word/Excel 97 的 OLE 二进制老格式，直接报错并提示 "先另存为 .docx 再载入"—— 和站点那一栏列了这些格式不同，我们宁可说清做不到

**编辑**：没有引入 TinyMCE（离线不能用 CDN），用 `contenteditable` + 一套自己的工具栏：加粗 / 斜体 / 下划线、H1/H2 / 正文、有序无序列表、三种对齐、清格式、一键切换查看原始 HTML。右下角实时显示字数和段数。

**保存**：`HTML`（站点原样行为）、`TXT`、`MD`、`PDF`（PyMuPDF 排版，中文走 `china-s`）、`DOCX`（自己拼 OOXML）。5 种都实测通过。

### 顺手修掉一个会影响所有中文文件名的 bug

保存 "我的文档.html" 时服务端直接崩了：`Content-Disposition` 里把 UTF-8 文件名原样塞进 header，Python 用 latin-1 编码时抛 `UnicodeEncodeError`，连接被断开。改成 RFC 5987 规范写法（`filename` 给 ASCII 兜底，`filename*=UTF-8''` 给百分号编码的真名）。这个 bug 影响的不只是编辑器 —— 任何中文名的产物（比如批量队列里的 "甲.pdf"）下载都会中招，现在一并好了。同一轮还修了 `/api/jobs/<id>` 不做 URL 解码的问题（文件名带空格时前端轮询直接 404）。实测三个中英混合名 `甲 测试.txt`、`my file(v2).txt`、`普通.txt` 转 PDF 后都能正常下载，产物魔数确认为 `%PDF-`。

## 文本三页：Base64 / 大小写 / 图片编辑

站点这三页（`/document/base/`、`/document/case/`、`/image/edit/`）分别靠服务端往返和第三方编辑器（Toast UI ImageEditor）实现。本地版都自己重写，都不联网。

**Base64**（`app/texttools.py`）：左边源区、中间两个按钮、右边结果区，跟站点一样。编码按 UTF-8 输出、每 76 字符换行；解码相对站点更宽容 —— 换行 / 空格随便、缺 padding 自动补、URL-safe 的 `-` `_` 认，非 Base64 字符会明确报错而不是返回乱码。另加了个「结果转源」按钮，省得来回复制。

**大小写**：站点 7 个按钮全做（Sentence / Upper / Lower / Capitalized / Title / Alternating / Inverse），中文和标点原样不动。几处细则：句子切分认 `. ! ? 。！？` 和换行；Title 模式首尾词一定大写、中间的 `a/an/the/of/in…` 小写（站点没给规则，这是英文排版惯例）；交替模式只对字母计数，非字母不参与。「载入文件」走文档解析（docx/pdf/html/txt…），「存成 TXT」直接落盘。

**图片编辑器**：站点那套是 Toast UI，功能表是 Crop、Flip、Rotate、Draw、Shape、Text、Filter、Mask、Icon。本地版用一块 canvas 自己实现，没引库：



| 功能                                     | 状态 |
| -------------------------------------- | -- |
| 加载 / 拖入图片、显示实际尺寸与缩放比                   | ✅  |
| 撤销 / 重做 / 重置（24 步历史）                   | ✅  |
| 左转右转 90°、水平垂直翻转                        | ✅  |
| 裁剪：拖框看虚线预览，再点「应用裁剪」                    | ✅  |
| 画笔（颜色 + 粗细）、直线、矩形、椭圆                   | ✅  |
| 文字（点位置后输入，颜色 / 字号跟着工具栏）                | ✅  |
| 滤镜：灰度、反色、复古、模糊、锐化、提亮、压暗、像素化、浮雕         | ✅  |
| 保存 PNG / JPG / WEBP（JPG 自动垫白底，避免透明变黑块） | ✅  |

保存走 `/api/img/save`：浏览器把 canvas 的 dataURL 交给服务端，服务端校验魔数（PNG 头、JPEG `FFD8FF`、WEBP `RIFF…WEBP`）后落盘，所以 "存了但是坏图" 这种情况会在界面上直接报错。存完给下载链接和「打开文件夹」。

Site 的 Mask（用另一张图当蒙版）和 Icon（内置图标库）没做 —— 前者需要引入蒙版合成逻辑、后者要打包图标资源，价值比不大，README 里记一笔而不是做个半成品。

## 与站点的差异



1. **不做**：`rar` 压缩、格式百科 `/format/` 76 页（纯说明页）。

2. **已补**：快捷转换 `qformat` 框（28 格式，与站点同分组）；文档编辑器、Base64、大小写、图片编辑器四个独立页。

3. **图片有 8 种缺口**：`rfg eits fpx jbig ttf woff woff2 eot`—— 理由见上表；程序会明确报 "无可用编码器"，不会写假文件。

4. **Office 文档 / 电子书**：需要 LibreOffice 与 Calibre。本机尝试装 LibreOffice 时 MSI 返回 1602（需管理员交互），且 `download.documentfoundation.org` 实测只有 **119 B/s**，350 MB 安装包在当前网络下不现实，因此这两块按 “缺引擎就明确报错” 处理。

5. **做了但更强**：单文件不限大小（站点 200 MB 上限）、可批量、结果直接落盘。

6. **参数**：尺寸 25 档、码率 20 档、帧率 14 档、宽高比、音频码率、PDF 页面范围等，全部照站点原始取值。

## 目录



```
app/
  server.py     本地服务（标准库 http.server，无框架依赖）
  engines.py    引擎派发：ffmpeg / ImageMagick / pikepdf / PyMuPDF / py7zr / pillow-heif / WPF
  jxr_encode.ps1 JPEG XR 编码（借 Windows WPF 的 WmpBitmapEncoder，脚本带 BOM 才能被 5.1 正确解析）
  ebook.py      电子书引擎：EPUB/DOCX/FB2/PDF 解析 + EPUB/DOCX/RTF/FB2 等写出
  docedit.py    文档编辑器：ODF/OOXML/RTF/PDF 转可编辑 HTML，再存回 HTML/TXT/MD/PDF/DOCX
  texttools.py  Base64 编解码 + 七种大小写
  formats.py    格式矩阵与参数档位（从站点页面原样提取）
  static/       前端（原生 HTML/CSS/JS，无构建）：app.js 首页与八类转换，extras.js 三个文本/图片页
.venv/          Python 3.14 虚拟环境（pikepdf、PyMuPDF、Pillow、py7zr、pillow-heif、pyyaml）
bin/            便携引擎（ImageMagick）
work/           uploads / outputs / 冒烟测试
```

## 待补引擎



| 引擎          | 影响                                                    | 获取方式                                                                  |
| ----------- | ----------------------------------------------------- | --------------------------------------------------------------------- |
| ~~LibreOffice~~ | ~~文档 28 里的 Office 格式、PDF→Office~~ → **已装**（2026-12-26） | 26.2.7 从清华镜像取包，`msiexec /a` 解包到 `bin\lo`，无需管理员权限；`SOFFICE` 会自动认这条路径   |
| Calibre     | ~~电子书剩 9 种专有格式~~ → **已装**（2026-12-26） | 便携版解包到 `bin\calibre\Calibre Portable\Calibre`，`EBOOK_CONVERT` 自动认这条路径 |
| Tesseract   | ~~OCR 128 语言~~ → **已装**（2026-12-26） | conda-forge 装到 `bin\ocr`（自带 125 种语言），`TESSERACT`/`TESSDATA` 都认这个位置，调用时显式设 `TESSDATA_PREFIX` |
| wimlib      | ~~压缩包 `wim`~~ → **已装**（2026-12-26） | 官方 `wimlib-1.14.4-windows-x86_64-bin.zip`（0.72 MB）解到 `bin\wimlib`，`WIMLIB` 认这条路径 |
| jxrlib      | 无（已用 WPF 替代，不需要了）                                     | —                                                                     |

识别路径写死在 `engines.py` 顶部的 `_find(...)`，改一行即可换位置。

## 一个踩过的坑：PowerShell 脚本必须带 BOM

`jxr_encode.ps1` 最初用无 BOM 的 UTF-8 写，注释里有中文。`powershell.exe` 5.1 会把它按 ANSI 读，注释行直接把后面的 `param(...)` 吞掉，结果是 `$Src` 为 null、报 “Value cannot be null. Parameter name: bitmapUri”，看起来像 WPF 不能用，其实是参数没绑上。同一个脚本 `pwsh` 7 读就没问题。现在脚本统一写成 **UTF-8 with BOM**，并在 `engines.py` 里优先用 `pwsh`。


## 加工机（桌面单窗口应用）

把首页那条「选择文件 → 选格式 → 转换」的快捷条，做成一台可以独立双击打开的机器：文件从上方进料口丢进去，齿轮转起来、进度条走完，成品卡片从机器底部的出料口掉到托盘里，点一下下载或打开所在文件夹。

- 页面：`app/static/machine.html`（单文件、零依赖，深色工业风，SVG 现画齿轮，出料翻盖 `rotateX(80deg)`，卡片 `@keyframes drop` 弹入）。浏览器里直接看：<http://127.0.0.1:8770/machine>
- 自测：`/machine?auto=1` 用内置文件跑一遍全流程（上传→建任务→轮询→出料），加 `&still=1` 停住动画方便截图
- 独立窗口：`app/machine_app.py`（pywebview 6.2.1 + WinForms/WebView2）。窗口 1140×880，标题「aconvert 加工机」。它自己起服务：8770 已被占用就复用，否则在当前进程内起一个守护线程；`--url` 只换打开的地址，服务照起
- 打包：`pyinstaller --noconfirm --noconsole --name 文件格式转换器 --add-data "app;app" --paths app --hidden-import webview.platforms.winforms --hidden-import clr --exclude-module tkinter app\machine_app.py`，产物 `dist\文件格式转换器\`（exe 10.4 MB），**不需要装 Python 也能双击跑**
- 启动器：桌面快捷方式「文件格式转换器」→ `dist\文件格式转换器\文件格式转换器.exe`；源码方式用 `启动文件格式转换器.vbs`（pythonw 无控制台）或 `启动文件格式转换器.bat`（优先拉打包版 exe，没有才退回源码）
- 打包版定位外部引擎：`engines.py` / `server.py` 的 `ROOT` 读 `ACONVERT_HOME`，`machine_app._home()` 在 frozen 时从 exe 目录向上最多 4 层找「同时有 bin 和 app」的目录；实测打包版 `caps` 全绿（ffmpeg / ImageMagick / LibreOffice / Calibre / Tesseract / wimlib 全部认到）

打包时踩的两个坑：

1. `--paths app` 会把 `server.py` 摊到 `_internal\` 根下，于是 `server.STATIC` 落到 `_internal\static`，而文件其实在 `_internal\app\static`，窗口打开直接看到 `{"error":"not found","path":...\_internal\static\machine.html"}`。现在 `machine_app.start_server()` 里会按 `machine.html` 真实存在的位置校正一次 `server.STATIC`。
2. `Start-Process ... -WindowStyle Hidden` 会让 pywebview 进程秒退（无输出、无 traceback）。启动时不要加这个参数。


## 文件格式转换器（`/forge`，当前默认页）

> 2026-12-27 改名：程序对外名称统一成「文件格式转换器」（窗口标题、页头 `文件格式转换器 / FILE FORMAT CONVERTER`、exe 与 dist 目录、桌面快捷方式、`启动文件格式转换器.vbs/.bat`）。代码里的分类名、接口、目录结构没动。

按「封面图 1:1 复刻」做的一屏到底的工作台，窗口默认就开这一页。页面 `app/static/forge.html`（单文件自包含），背景 `app/static/img/forge-hall.jpg`（1800×1013，177 KB，生成图压过）。

四块面板，语义按需求固定：

1. **文件区域** —— 整块可拖入、也可点选；顶部搜索 + 类型筛选；表格列出名称/类型/大小/修改日期；底部「共 N · 已选 N · 总大小 · 清空」。点一行即选中，并把文件带到加工区；加工完的行自动从列表撤走
2. **文件类型区域** —— 「常用」8 个大瓦片（doc / xlsx / pdf / jpg / png / mp4 / mp3 / txt）+「全部 202 项 · 实测可用 176」小瓦片网格。**瓦片按 `coverage.json` 的逐格式实测结果着色，不可用的直接灰掉点不动**，hover 写「实测不可用（缺引擎）」
3. **文件格式转换加工区域** —— 源文件卡 → 圆形 dial（跑起来转）→ 目标格式下拉（按类别分组，只列实测可用）→ 进度条 → 五步 读取 / 解析 / 转换 / 生成 / 完成 → 开始加工
4. **转换后文件存放区域** —— 产出表格（带 NEW 标），点行下载，或「打开目录」走 `/api/reveal`

中间那条 hero 是「转换加工画」：生成的科幻车间图当底，叠可动层——圆台辉光、上传光柱、进度环（`stroke-dashoffset` 按椭圆周长递减）、5 个漂浮文件徽标、完成闪光。`placeCore()` 按图片实际绘制高度算平台圆心，换图只要调 `platY` 比例。

自测：`/forge?auto=1` 用内置 `forge_selftest.txt` 跑一遍（上传→建任务→轮询→产出落表），`&still=1` 停动画便于截图；实测产出 `forge_selftest.pdf` 482 B。

窗口：`app/machine_app.py --page forge`（默认），标题「文件格式转换器」，1400×940，`min_size` 1100×720；`--page machine` 仍可打开旧的加工机。

### 空产物不再算成功

实测撞到一次假成功：535 KB 手机拍的 PDF（单页、只有一张图、无文字层）转 TXT，产出 `.txt` 是 0 字节，界面却显示完成。三处收口：

- `server.execute()` 里 `status=done` 之后兜底：产物存在但 0 字节 → 改判 error，写明「转换结果是空文件」
- `engines.pdf_extract_text()`：抽不到文字时转 OCR，OCR 也空就抛 `Unsupported`，不再写空文件
- `engines._ocr_one()`：第一次认不出时用 ImageMagick 做一版增强图（灰度 + 归一化 + 纠偏 + 锐化 + 放大 + 色阶）再认一遍；`_strip_status()` 滤掉 `Empty page!!` 这类诊断行，别把它当正文写进 txt

已知限制：手机拍的低对比度纸面（带红章、倾斜、手写字）用 Tesseract 5 的 fast 语言包仍然认不出，程序会明确报「抽不到文字」，不会再给个空文件。要真正吃这类件，得换更重的模型或加图像分割，属于后续工作。

## 中英文切换（forge 窗口 + 网页工作台共用一套设置）

右上角一个按钮，显示的是**要切过去的语言**：中文界面显示 `EN`，英文界面显示 `中文`。切换后界面文字、按钮、提示、表格表头、状态条全部跟着变，选择记在 `localStorage['forge.lang']`，下次打开保持；窗口和网页是同一个来源 `127.0.0.1:8770`，所以**在一处切换，另一处也跟着变**。

- `app/static/forge.html`：页面内自带 `STR` 中英词典 + `t()` + `applyLang()`。动态内容（瓦片、目标下拉、文件表、产出表、进度文案）全部走 `t()`；`capText()` 统一出「本机能力 实测 176/202 种格式 / 176/202 formats tested」这种带数字的句子，语言切了立刻重算。后端报错是中文的，英文界面下由 `locMsg()` 按规则翻常见几条（LibreOffice 转不出某格式、PDF 没有文字层、空产物等），认不出的原样显示。
- `app/static/i18n-web.js`：网页工作台（`/`）用的翻译层，`index.html` 里在 `app.js` 之前加载。做法是保留页面写出来的中文原文，英文按对照表替换文本节点与 `placeholder`/`title`，切回中文把原文写回；`MutationObserver` 盯着后续插入的卡片和状态文字，所以分类卡、工具箱 23 个工具、内页标题、编辑器和 Base64/大小写/图片编辑三页都不用手改函数。
- 直连英文：`/forge?lang=en`、`/?lang=en`（写进 localStorage）。旧的 `machine.html` 加工机页没做双语。

