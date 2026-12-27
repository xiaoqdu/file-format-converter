"""aconvert 复刻版数据层：格式矩阵与参数档位。

所有取值均来自对 aconvert.com 页面 <select><option value> 的原样提取，
见 D:/aconvert-spec/crawl/参数档位.md，不做增删。
"""

# ---------- 视频 ----------
VIDEO_TARGETS = [
    ("mp4", "MP4"), ("avi", "AVI"), ("mpg", "MPG"), ("mkv", "MKV"),
    ("wmv", "WMV"), ("m2ts", "M2TS"), ("webm", "WEBM"), ("flv", "FLV"),
    ("asf", "ASF"), ("mov", "MOV"), ("m4v", "M4V"), ("rm", "RM"),
    ("vob", "VOB"), ("ogv", "OGV"), ("swf", "SWF"), ("gif", "GIF"),
]

VIDEO_SIZES = [
    ("0", "No change"), ("1", "Custom"),
    ("160x112", "160x112"), ("176x144", "176x144"), ("220x176", "220x176"),
    ("320x240", "320x240"), ("352x240", "352x240"), ("352x288", "352x288"),
    ("368x208", "368x208"), ("480x272", "480x272"), ("480x320", "480x320"),
    ("480x480", "480x480"), ("480x576", "480x576"), ("512x384", "512x384"),
    ("640x480", "640x480 (480p)"), ("720x480", "720x480"), ("720x576", "720x576"),
    ("1080x720", "1080x720 (720p)"), ("1440x1080", "1440x1080"),
    ("1920x1080", "1920x1080 (1080p)"), ("1920x1200", "1920x1200"),
    ("2048x1536", "2048x1536"), ("2560x1440", "2560x1440"),
    ("2560x1600", "2560x1600"), ("3840x2160", "3840x2160"),
]

VIDEO_BITRATES = [
    ("0", "No change"), ("1", "Custom"),
    ("64k", "64k"), ("96k", "96k"), ("112k", "112k"), ("128k", "128k"),
    ("160k", "160k"), ("192k", "192k"), ("256k", "256k"), ("384k", "384k"),
    ("512k", "512k"), ("768k", "768k"), ("1024k", "1024k"), ("2000k", "2000k"),
    ("4000k", "4000k"), ("5000k", "5000k"), ("6000k", "6000k"),
    ("8000k", "8000k"), ("10000k", "10000k"), ("12000k", "12000k"),
]

FRAME_RATES = [
    ("0", "No change"), ("1", "Custom"),
    ("8", "8"), ("10", "10"), ("12", "12"), ("15", "15"), ("20", "20"),
    ("23.976", "23.976"), ("24", "24"), ("25", "25"), ("29.97", "29.97"),
    ("30", "30"), ("50", "50"), ("60", "60"),
]

VIDEO_ASPECTS = [("0", "No change"), ("16:9", "16:9"), ("4:3", "4:3"), ("9:16", "9:16")]

AUDIO_BITRATES_10 = [
    ("0", "No change"), ("1", "Custom"),
    ("32k", "32k"), ("64k", "64k"), ("96k", "96k"), ("128k", "128k"),
    ("160k", "160k"), ("192k", "192k"), ("224k", "224k"), ("256k", "256k"),
    ("320k", "320k"),
]

# ---------- 音频 ----------
AUDIO_TARGETS = [
    ("mp3", "MP3"), ("wav", "WAV"), ("wma", "WMA"), ("ogg", "OGG"),
    ("aac", "AAC"), ("au", "AU"), ("flac", "FLAC"), ("m4a", "M4A"),
    ("mka", "MKA"), ("aiff", "AIFF"), ("opus", "OPUS"), ("ac3", "AC3"),
    ("ra", "RA"), ("amr", "AMR"),
]
AUDIO_SAMPLE_RATES = [
    ("0", "No change"), ("1", "Custom"),
    ("11025", "11025"), ("22050", "22050"), ("44100", "44100"), ("48000", "48000"),
]

# ---------- 图片（90 种，原样顺序） ----------
IMAGE_TARGETS = [
    ("jpg", "JPG"), ("png", "PNG"), ("svg", "SVG"), ("gif", "GIF"), ("webp", "WEBP"),
    ("dds", "DDS"), ("heic", "HEIC"), ("tiff", "TIFF"), ("bmp", "BMP"), ("eps", "EPS"),
    ("avif", "AVIF"), ("pcl", "PCL"), ("tga", "TGA"), ("jxr", "JXR"), ("jxl", "JXL"),
    ("ico", "ICO"), ("icns", "ICNS"), ("pnm", "PNM"), ("apng", "APNG"), ("psd", "PSD"),
    ("ps", "PS"), ("ps2", "PS2"), ("ps3", "PS3"), ("wdp", "WDP"), ("qoi", "QOI"),
    ("ppm", "PPM"), ("ptif", "PTIF"), ("rad", "RAD"), ("pict", "PICT"), ("pam", "PAM"),
    ("pbm", "PBM"), ("pcx", "PCX"), ("pdb", "PDB"), ("pdf", "PDF"), ("pcd", "PCD"),
    ("pfm", "PFM"), ("pgm", "PGM"), ("palm", "PALM"), ("vicar", "VICAR"),
    ("viff", "VIFF"), ("wbmp", "WBMP"), ("xbm", "XBM"), ("xpm", "XPM"), ("xwd", "XWD"),
    ("uyvy", "UYVY"), ("uil", "UIL"), ("rfg", "RFG"), ("sgi", "SGI"), ("sun", "SUN"),
    ("aai", "AAI"), ("dcx", "DCX"), ("dib", "DIB"), ("dpx", "DPX"), ("epdf", "EPDF"),
    ("epi", "EPI"), ("eps2", "EPS2"), ("eps3", "EPS3"), ("epsi", "EPSI"), ("avs", "AVS"),
    ("cin", "CIN"), ("cmyk", "CMYK"), ("cmyka", "CMYKA"), ("epsf", "EPSF"),
    ("ept", "EPT"), ("exr", "EXR"), ("fax", "FAX"), ("j2c", "J2C"), ("j2k", "J2K"),
    ("jpeg", "JPEG"), ("miff", "MIFF"), ("mono", "MONO"), ("mng", "MNG"), ("mpc", "MPC"),
    ("mtv", "MTV"), ("otb", "OTB"), ("jpt", "JPT"), ("jp2", "JP2"), ("eits", "FITS"),
    ("fpx", "FPX"), ("gray", "GRAY"), ("hdr", "HDR"), ("jng", "JNG"), ("jbig", "JBIG"),
    ("info", "INFO"), ("hrz", "HRZ"), ("p7", "P7"), ("ttf", "TTF"), ("woff", "WOFF"),
    ("woff2", "WOFF2"), ("eot", "EOT"),
]

IMAGE_SIZE_MODES = [
    ("option1", "Keep original image size"),
    ("option2", "Change width and height"),
    ("option3", "Change width only"),
    ("option4", "Change height only"),
    ("option5", "Change percentage of original"),
    ("option6", "Change DPI of vector graphics"),
]

# ---------- 文档 / 电子书 / 压缩包 / PDF ----------
DOC_TARGETS = [
    ("pdf", "PDF"), ("doc", "DOC"), ("docx", "DOCX"), ("xls", "XLS"), ("xlsx", "XLSX"),
    ("ppt", "PPT"), ("pptx", "PPTX"), ("txt", "TXT"), ("html", "HTML"), ("mht", "MHTML"),
    ("md", "MARKDOWN"), ("csv", "CSV"), ("rtf", "RTF"), ("odt", "ODT"), ("ods", "ODS"),
    ("odp", "ODP"), ("xps", "XPS"), ("oxps", "OXPS"), ("json", "JSON"), ("yaml", "YAML"),
    ("jpg", "JPG"), ("png", "PNG"), ("webp", "WEBP"), ("bmp", "BMP"), ("tiff", "TIFF"),
    ("eml", "EML"), ("msg", "MSG"), ("ldif", "LDIF"),
]

EBOOK_TARGETS = [
    ("pdf", "PDF"), ("azw3", "AZW3"), ("epub", "EPUB"), ("doc", "DOC"), ("docx", "DOCX"),
    ("fb2", "FB2"), ("zip", "HTML"), ("htmlz", "HTMLZ"), ("oeb", "OEB"), ("lit", "LIT"),
    ("lrf", "LRF"), ("mobi", "MOBI"), ("pdb", "PDB"), ("pmlz", "PMLZ"), ("rb", "RB"),
    ("rtf", "RTF"), ("snb", "SNB"), ("tcr", "TCR"), ("txt", "TXT"), ("txtz", "TXTZ"),
    ("jpg", "JPG"), ("png", "PNG"),
]
EBOOK_FONTS = [("0", "Auto"), ("1", "Embed all fonts"), ("2", "Subset embedded fonts")]

ARCHIVE_TARGETS = [("zip", "ZIP"), ("7z", "7Z"), ("tar", "TAR"), ("wim", "WIM")]

PDF_TARGETS = [
    ("pdf", "PDF"), ("docx", "DOCX"), ("doc", "DOC"), ("rtf", "RTF"), ("xls", "XLS"),
    ("xlsx", "XLSX"), ("ppt", "PPT"), ("pptx", "PPTX"), ("xml", "XML"), ("csv", "CSV"),
    ("odt", "ODT"), ("ods", "ODS"), ("odp", "ODP"), ("xps", "XPS"), ("html", "HTML"),
    ("txt", "TXT"), ("swf", "SWF"), ("jpg", "JPG"), ("tiff", "TIFF"), ("png", "PNG"),
    ("bmp", "BMP"), ("pcx", "PCX"), ("pnm", "PNM"), ("psd", "PSD"),
]

# PDF 的 ocrlan：128 项自研编号，此处保留前若干常用项与完整映射入口
OCR_LANGS = [
    ("0", "English"), ("3", "Spanish"), ("2", "French"), ("1", "German"),
    ("49", "Chinese Simplified"), ("50", "Chinese Traditional"), ("47", "Japanese"),
    ("4", "Italian"), ("26", "Russian"), ("9", "Dutch"), ("5", "British"),
    ("6", "Swedish"), ("48", "Korean"), ("126", "Arabic"), ("10", "Portuguese"),
    ("7", "Danish"), ("8", "Norwegian"), ("11", "Brazilian"), ("12", "Galician"),
    ("13", "Icelandic"), ("14", "Greek"), ("15", "Czech"), ("16", "Hungarian"),
    ("17", "Polish"), ("18", "Romanian"), ("19", "Slovak"), ("20", "Croatian"),
    ("21", "Serbian"), ("22", "Slovenian"), ("24", "Finnish"), ("25", "Turkish"),
    ("28", "Ukrainian"), ("30", "Bulgarian"), ("43", "Indonesian"), ("44", "Malay"),
    ("46", "Tagalog"), ("103", "Latin"), ("127", "Farsi"), ("115", "Esperanto"),
]

ICON_TYPES = [("1", "Create multi-resolution icon"), ("0", "Create one icon for each size")]

WEB_FILETYPES = [("PDF", "PDF"), ("IMG", "JPG"), ("PNG", "PNG")]
WEB_SETTING_TYPES = [("0", "Use default settings"), ("1", "Customize settings")]
WEB_PAGE_SIZES = [
    ("A0", "A0 (841 x 1189 mm)"), ("A1", "A1 (594 x 841 mm)"), ("A2", "A2 (420 x 594 mm)"),
    ("A3", "A3 (297 x 420 mm)"), ("A4", "A4 (210 x 297 mm)"), ("A5", "A5 (148 x 210 mm)"),
    ("A6", "A6 (105 x 148 mm)"), ("A7", "A7 (74 x 105 mm)"), ("A8", "A8 (52 x 74 mm)"),
    ("A9", "A9 (37 x 52 mm)"), ("B0", "B0 (1000 x 1414 mm)"), ("B1", "B1 (707 x 1000 mm)"),
    ("B2", "B2 (500 x 707 mm)"), ("B3", "B3 (353 x 500 mm)"), ("B4", "B4 (250 x 353 mm)"),
    ("B5", "B5 (176 x 250 mm)"), ("B6", "B6 (125 x 176 mm)"), ("B7", "B7 (88 x 125 mm)"),
    ("B8", "B8 (62 x 88 mm)"), ("B9", "B9 (33 x 62 mm)"), ("B10", "B10 (31 x 44 mm)"),
    ("C5E", "C5E (163 x 229 mm)"), ("Comm10E", "Comm10E (105 x 241 mm)"),
    ("DLE", "DLE (110 x 220 mm)"), ("Executive", "Executive (190.5 x 254 mm)"),
    ("Folio", "Folio (210 x 330 mm)"), ("Ledger", "Ledger (431.8 x 279.4 mm)"),
    ("Legal", "Legal (215.9 x 355.6 mm)"), ("Letter", "Letter (215.9 x 279.4 mm)"),
    ("Tabloid", "Tabloid (279.4 x 431.8 mm)"),
]
WEB_ORIENTATION = [("Portrait", "Portrait"), ("Landscape", "Landscape")]

# ---------- 分类 ----------
CATEGORIES = [
    {"id": "video", "name": "视频", "en": "Video", "targets": VIDEO_TARGETS},
    {"id": "audio", "name": "音频", "en": "Audio", "targets": AUDIO_TARGETS},
    {"id": "image", "name": "图片", "en": "Image", "targets": IMAGE_TARGETS},
    {"id": "document", "name": "文档", "en": "Document", "targets": DOC_TARGETS},
    {"id": "ebook", "name": "电子书", "en": "Ebook", "targets": EBOOK_TARGETS},
    {"id": "archive", "name": "压缩包", "en": "Archive", "targets": ARCHIVE_TARGETS},
    {"id": "pdf", "name": "PDF", "en": "PDF", "targets": PDF_TARGETS},
    {"id": "icon", "name": "图标", "en": "Icon", "targets": [("ico", "ICO")]},
    {"id": "webpage", "name": "网页", "en": "Webpage", "targets": WEB_FILETYPES},
]
