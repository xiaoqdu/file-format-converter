/* 网页端（完整工作台）中英切换：与桌面窗口共用 forge.lang 这个设置。
   做法：中文永远是页面自己写出来的原文，英文由本文件按对照表替换文本节点/placeholder/title；
   切回中文时把原文写回去。页面后续动态插入的内容由 MutationObserver 自动翻译。 */
(function () {
  const KEY = 'forge.lang';
  const qsLang = new URLSearchParams(location.search).get('lang');
  let lang = (qsLang || localStorage.getItem(KEY)) === 'en' ? 'en' : 'zh';
  if (qsLang) localStorage.setItem(KEY, lang);

  const DICT = {
    // 顶栏 / 导航
    '首页': 'Home',
    '视频': 'Video', '音频': 'Audio', '图片': 'Images', '文档': 'Documents',
    '电子书': 'Ebooks', '压缩包': 'Archives', 'PDF': 'PDF', '图标': 'Icons', '网页': 'Web pages',
    '文档编辑': 'Document editor', '大小写': 'Letter case', '图片编辑': 'Image editor',
    '文件格式转换器': 'File Format Converter', '本机版': 'local build',
    // 首页
    '在线文件转换，离线跑': 'Convert files online, run offline',
    '快捷转换': 'Quick convert',
    '任意文件 → 28 种常见格式': 'Any file → 28 common formats',
    '工具箱': 'Toolbox', '工具': 'Tools',
    '全部可产出': 'All available', '部分可用': 'partly available', '全部可用': 'all available',
    '浏览器': 'browser',
    '可用': 'available',
    // 通用按钮 / 提示
    '选择文件': 'Choose file', '未选择': 'Not selected', '转换': 'Convert',
    '目标格式': 'Target format', '网页地址': 'Web address',
    '显示更多选项': 'Show more options', '开始转换': 'Start',
    '取消': 'Cancel', '打开': 'Open', '打开文件夹': 'Open folder', '下载': 'Download',
    '移除': 'Remove', '清空': 'Clear', '保存': 'Save', '执行': 'Run',
    '完成': 'Done', '失败': 'Failed', '失败：': 'Failed: ',
    '处理中': 'Processing', '处理中…': 'Processing…',
    '排队中': 'Queued', '排队中…': 'Queued…',
    '上传中': 'Uploading', '上传中…': 'Uploading…', '待上传': 'Waiting to upload',
    '超时': 'Timeout', '未知错误': 'Unknown error', '内容为空': 'Empty content',
    '请填写网址': 'Please enter a URL', '需要一个文件': 'A file is required',
    '先选择文件': 'Choose a file first', '先加载图片': 'Load an image first',
    '先粘点文本或用「载入文件」': 'Paste some text, or use “Load file”',
    '这不是图片文件': 'That is not an image file', '图片读不出来': 'Could not read the image',
    '该分类无额外参数。': 'No extra options for this category.',
    '无参数，直接执行。': 'No options — runs directly.',
    '这个工具可以一次放多个文件（按顺序处理）': 'This tool accepts several files at once (processed in order)',
    '本地转换，不限文件大小；支持一次拖入多个（合并类任务会按拖入顺序处理）':
      'Converts locally with no size limit; drop several files at once (merge tasks use drop order)',
    '不改动其他参数': 'Leave other options unchanged',
    '改尺寸 / 码率 / 帧率': 'Change size / bitrate / frame rate',
    '把文件拖到这里，或': 'Drop files here, or',
    // 表单标签
    '选项模式': 'Option mode', '尺寸方式': 'Size mode', '输出类型': 'Output type',
    '图片方式': 'Image mode', '图标方式': 'Icon mode',
    '尺寸': 'Size', '宽': 'Width', '高': 'Height', '宽高比': 'Aspect ratio',
    '方向': 'Direction', '质量': 'Quality', '百分比': 'Percent', '像素': 'Pixels',
    '采样率': 'Sample rate', '帧率': 'Frame rate',
    '视频码率': 'Video bitrate', '音频码率': 'Audio bitrate',
    '自定义宽': 'Custom width', '自定义高': 'Custom height', '自定义码率': 'Custom bitrate',
    '页面尺寸': 'Page size', '字体嵌入': 'Embed fonts', '所见即所得': 'WYSIWYG',
    'OCR 语言': 'OCR language', '（固定）': '(fixed)',
    '如 1280': 'e.g. 1280', '如 1500': 'e.g. 1500', '如 192': 'e.g. 192',
    '如 300': 'e.g. 300', '如 50': 'e.g. 50', '如 720': 'e.g. 720',
    '编码': 'Encoding', '解码': 'Decoding',
    // 文档编辑器
    '文档编辑器': 'Document editor', '载入文件': 'Load file', '未载入': 'Not loaded',
    '加粗': 'Bold', '斜体': 'Italic', '下划线': 'Underline', '正文': 'Body',
    '• 列表': '• List', '1. 列表': '1. List', '左': 'Left', '中': 'Center', '右': 'Right',
    '清格式': 'Clear formatting', '查看 HTML': 'View HTML', '保存文件': 'Save file',
    '保存中…': 'Saving…',
    '载入 html / docx / xlsx / pptx / odt / ods / odp / rtf / txt / pdf，在浏览器里改，存回 HTML、TXT、MD、PDF 或 DOCX。':
      'Load html / docx / xlsx / pptx / odt / ods / odp / rtf / txt / pdf, edit it in the browser, and save back to HTML, TXT, MD, PDF or DOCX.',
    // Base64
    'Base64 编解码': 'Base64 encode / decode',
    '对应站点 Convert Base64 Online：把文本编成 Base64，或把 Base64 解回文本。纯本地，不联网。':
      'Like Convert Base64 Online: encode text to Base64, or decode Base64 back to text. Fully local, no network.',
    '源内容': 'Source', '文本或 Base64 都粘这里': 'Paste text or Base64 here',
    '粘贴文本或 Base64…': 'Paste text or Base64…',
    '编码 Base64 →': 'Encode to Base64 →', '← 解码成文本': '← Decode to text',
    '↑ 结果转源': '↑ Result to source', '结果': 'Result',
    '结果出现在这里': 'Result appears here', '复制结果': 'Copy result',
    '编码按 UTF-8 处理，输出每 76 字符换行（与站点一致）；解码能容忍换行、空格、缺 padding 和 URL-safe 的':
      'UTF-8 in, wrapped every 76 characters like the site; decoding tolerates line breaks, spaces, missing padding and URL-safe ',
    // 大小写
    '大小写转换': 'Letter case', '句首大写': 'Sentence case', '全大写': 'UPPER',
    '全小写': 'lower', '词首大写': 'Capitalize words', '标题式': 'Title Case',
    '交替': 'aLtErNaTe', '互换': 'InVeRt', '存成 TXT': 'Save as TXT',
    '对应站点 Convert Case Online：粘贴文本或载入文档，点按钮换大小写，再存成 TXT。':
      'Like Convert Case Online: paste text or load a document, pick a case, then save as TXT.',
    '大小写交替': 'Alternating case', '大写变小写、小写变大写': 'Swap case',
    '每个词首字母大写': 'Capitalize each word', '每句首字母大写': 'Capitalize each sentence',
    '全部大写': 'ALL UPPER', '全部小写': 'all lower', '标题式，虚词小写': 'Title case, small words lower',
    '在这里粘贴文本，或用「载入文件」读入 docx / txt / pdf / html / md / csv…':
      'Paste text here, or use “Load file” to open docx / txt / pdf / html / md / csv…',
    // 图片编辑器
    '图片编辑器': 'Image editor', '加载图片': 'Load image',
    '对应站点 Edit image online：加载图片 → 裁剪/翻转/旋转/画笔/形状/文字/滤镜 → 下载。全部在这些画布上完成，不上传。':
      'Like Edit image online: load → crop / flip / rotate / brush / shapes / text / filters → download. All on canvas, nothing uploaded.',
    '撤销': 'Undo', '重做': 'Redo', '重置': 'Reset',
    '撤销 Ctrl+Z': 'Undo Ctrl+Z', '重做 Ctrl+Y': 'Redo Ctrl+Y',
    '回到刚载入的样子': 'Back to as-loaded',
    '↺ 左转': '↺ Left', '↻ 右转': '↻ Right',
    '⇄ 水平翻': '⇄ Flip H', '⇅ 垂直翻': '⇅ Flip V',
    '逆时针 90°': '90° counter-clockwise', '顺时针 90°': '90° clockwise',
    '水平翻转': 'Flip horizontally', '垂直翻转': 'Flip vertically',
    '拖动/查看': 'Move / view', '裁剪（拖框）': 'Crop (drag box)', '画笔': 'Brush',
    '直线': 'Line', '矩形': 'Rectangle', '椭圆': 'Ellipse', '文字': 'Text',
    '色': 'Color', '粗': 'Width', '应用裁剪': 'Apply crop',
    '滤镜': 'Filter', '滤镜…': 'Filter…',
    '灰度': 'Grayscale', '反色': 'Invert', '复古': 'Sepia', '模糊': 'Blur',
    '锐化': 'Sharpen', '提亮': 'Brighten', '压暗': 'Darken',
    '像素化': 'Pixelate', '浮雕': 'Emboss',
    '还没有图片。点「加载图片」，或把图片拖进来。': 'No image yet. Click “Load image”, or drop one here.',
    '保存到磁盘': 'Save to disk',
    // 状态与结果
    '已保存': 'Saved', '已编码': 'Encoded', '已解码': 'Decoded', '已复制': 'Copied',
    '已存成': 'Saved as', '已加载': 'Loaded', '已撤销': 'Undone', '已重做': 'Redone',
    '已回到初始状态': 'Restored to initial state', '已应用滤镜': 'Filter applied',
    '已把结果移到源区': 'Result moved to source', '已写入文字': 'Text drawn',
    '要写入的文字：': 'Text to draw:', '载入中…': 'Loading…', '抓取中…': 'Fetching…',
    '保存失败：': 'Save failed: ', '加载失败：': 'Load failed: ',
    '载入失败：': 'Load failed: ', '上传失败': 'Upload failed',
    '本机没装 Tesseract，扫描件 PDF 抽不出文字。':
      'Tesseract is not installed, so text cannot be pulled from scanned PDFs.',
    '0 字': '0 chars',
    // 工具名
    '视频切割': 'Trim video', '音频切割': 'Trim audio',
    '视频合并': 'Merge video', '音频合并': 'Merge audio',
    '视频旋转/翻转': 'Rotate / flip video', '画面裁剪': 'Crop frame', '加边框': 'Add border',
    '图片缩放': 'Resize image', '图片旋转/翻转': 'Rotate / flip image',
    '图片压缩': 'Compress image', '图片裁剪': 'Crop image', '图片拼接': 'Stitch images',
    'PDF 合并': 'Merge PDF', 'PDF 拆分': 'Split PDF', 'PDF 旋转': 'Rotate PDF',
    'PDF 加密': 'Encrypt PDF', 'PDF 解密': 'Decrypt PDF', 'PDF 压缩': 'Compress PDF',
    'PDF 内容提取': 'Extract PDF content',
    '提取轨道': 'Extract track', '提取音频': 'Extract audio', '音频压缩': 'Compress audio',
    '视频压缩': 'Compress video',
  };

  const RULES = [
    [/^可用 (\d+) \/ (\d+) 种$/, m => `${m[1]} of ${m[2]} formats`],
    [/^\/ (\d+) 种$/, m => `/ ${m[1]} formats`],
    [/^共 (\d+) 种$/, m => `${m[1]} formats`],
    [/^九类转换，实测可用 (\d+) \/ (\d+) 种输出格式；另有 (\d+) 件工具（实测 (\d+) 件全通过）。文件不出本机，不限大小和次数。$/,
      m => `Nine categories, ${m[2]} output formats verified; plus ${m[3]} tools (all ${m[4]} tested). Files never leave this machine, no size or count limits.`],
    [/^九类转换 \+ (\d+) 件工具，文件不出本机，不限制大小和次数。$/,
      m => `Nine categories + ${m[1]} tools. Files never leave this machine, no size or count limits.`],
    [/^(.+?)转换$/, m => trWord(m[1]) + ' conversion'],
    [/^(.+?)｜不可用：(.+)$/, m => `${trWord(m[1])} · unavailable: ${m[2]}`],
    [/^已保存 (.*)（(.*)）$/, m => `Saved ${m[1]} (${m[2]})`],
    [/^已裁剪为 (\d+)×(\d+)$/, m => `Cropped to ${m[1]}×${m[2]}`],
    [/^已载入（(.*)）$/, m => `Loaded (${m[1]})`],
    [/^已应用：(.*)$/, m => `Applied: ${trWord(m[1])}`],
    [/^(\d+) 字$/, m => `${m[1]} chars`],
    [/^(\d+) 件$/, m => `${m[1]}`],
  ];

  function trWord(s) {
    const k = String(s).trim();
    return DICT[k] || k;
  }
  function translate(text) {
    if (!text) return text;
    const lead = text.match(/^\s*/)[0], tail = text.match(/\s*$/)[0];
    const core = text.slice(lead.length, text.length - tail.length);
    if (!core) return text;
    if (DICT[core]) return lead + DICT[core] + tail;
    for (const [re, fn] of RULES) {
      const m = core.match(re);
      if (m) return lead + fn(m) + tail;
    }
    return text;
  }

  const memo = new WeakMap();     // 节点 → 中文原文
  const busy = new WeakSet();     // 自己写入时先标记，避免 observer 递归
  const SKIP = 'script, style, #ed-surface, noscript';

  function skipNode(node) {
    const el = node.parentElement;
    if (!el) return true;
    if (el.closest(SKIP)) return true;
    return false;
  }

  function doText(node) {
    if (skipNode(node)) return;
    const cur = node.nodeValue;
    if (lang === 'en') {
      if (busy.has(node)) return;
      const zh = memo.has(node) ? memo.get(node) : cur;
      if (!memo.has(node)) memo.set(node, cur);
      else if (cur !== translate(zh)) memo.set(node, cur);   // 页面自己重写过，按新原文记
      const en = translate(memo.get(node));
      if (en !== cur) { busy.add(node); node.nodeValue = en; busy.delete(node); }
    } else if (memo.has(node)) {
      const zh = memo.get(node);
      if (cur !== zh && cur === translate(zh)) { busy.add(node); node.nodeValue = zh; busy.delete(node); }
    }
  }

  function doAttrs(el) {
    for (const attr of ['placeholder', 'title']) {
      const v = el.getAttribute && el.getAttribute(attr);
      if (!v) continue;
      const key = '__zh_' + attr;
      if (lang === 'en') {
        if (el.dataset[key] === undefined) el.dataset[key] = v;
        const zh = el.dataset[key] || v;
        const en = translate(zh);
        if (en !== v) el.setAttribute(attr, en);
      } else if (el.dataset[key] !== undefined) {
        el.setAttribute(attr, el.dataset[key]);
        delete el.dataset[key];
      }
    }
  }

  function walk(root) {
    if (!root) return;
    if (root.nodeType === 3) { doText(root); return; }
    if (root.nodeType !== 1) return;
    if (root.matches && root.matches(SKIP)) return;
    doAttrs(root);
    const tw = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT, {
      acceptNode(n) {
        if (n.nodeType === 1 && n.matches && n.matches(SKIP)) return NodeFilter.FILTER_REJECT;
        return NodeFilter.FILTER_ACCEPT;
      },
    });
    let n;
    while ((n = tw.nextNode())) {
      if (n.nodeType === 3) doText(n); else doAttrs(n);
    }
  }

  const mo = new MutationObserver(list => {
    for (const r of list) {
      if (r.type === 'characterData') { doText(r.target); continue; }
      if (r.type === 'attributes') { doAttrs(r.target); continue; }
      for (const n of r.addedNodes) walk(n);
    }
  });
  mo.observe(document.documentElement, {
    childList: true, subtree: true, characterData: true,
    attributes: true, attributeFilter: ['placeholder', 'title'],
  });

  function apply() {
    document.documentElement.lang = lang === 'en' ? 'en' : 'zh-CN';
    walk(document.body);
    const btn = document.getElementById('langBtn');
    if (btn) { btn.textContent = lang === 'en' ? '中文' : 'EN'; btn.title = lang === 'en' ? '切换到中文' : 'Switch to English'; }
  }

  function setLang(next) {
    lang = next === 'en' ? 'en' : 'zh';
    localStorage.setItem(KEY, lang);
    apply();
  }

  window.setWebLang = setLang;
  window.webLang = () => lang;

  document.addEventListener('DOMContentLoaded', () => {
    const bar = document.querySelector('.topbar');
    if (bar && !document.getElementById('langBtn')) {
      const b = document.createElement('button');
      b.id = 'langBtn';
      b.className = 'langbtn';
      b.addEventListener('click', () => setLang(lang === 'en' ? 'zh' : 'en'));
      bar.appendChild(b);
    }
    apply();
  });
})();
