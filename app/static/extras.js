// Base64 / 大小写 / 图片编辑器 —— 对应站点 /document/base/、/document/case/、/image/edit/
// app.js 负责首页与八类转换，这里只做这三个独立小页，互不干扰。

// ---------- 通用 ----------
const $x = s => document.querySelector(s);
const setStatus = (sel, text, kind = '') => {
  const el = $x(sel);
  el.textContent = text;
  el.className = 'status' + (kind ? ' ' + kind : '');
};

async function postJSON(url, body) {
  const r = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  const j = await r.json();
  if (!r.ok || j.error) throw new Error(j.error || ('HTTP ' + r.status));
  return j;
}

function resultRow(box, url, name, job) {
  box.innerHTML = `<div class="result"><a href="${url}">${name}</a>
    <a class="size" href="${url}">下载</a>
    <button class="reveal" data-job="${job}" data-name="${name}">打开文件夹</button></div>`;
  const btn = box.querySelector('.reveal');
  btn.addEventListener('click', () =>
    fetch(`/api/reveal?job=${btn.dataset.job}&name=${encodeURIComponent(btn.dataset.name)}`));
}

// ---------- Base64 ----------
function bindBase64() {
  const src = $x('#b64-src'), out = $x('#b64-out');
  const run = async mode => {
    try {
      setStatus('#b64-status', '处理中…');
      const j = await postJSON('/api/text/base64', { text: src.value, mode });
      out.value = j.text;
      $x('#b64-meta').textContent = `${mode === 'decode' ? '解码' : '编码'}后 ${j.chars} 字符，源 ${src.value.length} 字符`;
      setStatus('#b64-status', mode === 'decode' ? '已解码' : '已编码', 'ok');
    } catch (e) {
      setStatus('#b64-status', e.message, 'err');
    }
  };
  $x('#b64-encode').addEventListener('click', () => run('encode'));
  $x('#b64-decode').addEventListener('click', () => run('decode'));
  $x('#b64-swap').addEventListener('click', () => {
    if (!out.value) return;
    src.value = out.value;
    out.value = '';
    $x('#b64-meta').textContent = '—';
    setStatus('#b64-status', '已把结果移到源区');
  });
  $x('#b64-copy').addEventListener('click', async () => {
    if (!out.value) return;
    try {
      await navigator.clipboard.writeText(out.value);
      setStatus('#b64-status', '已复制', 'ok');
    } catch {
      out.select();
      document.execCommand('copy');
      setStatus('#b64-status', '已复制', 'ok');
    }
  });
  $x('#b64-clear').addEventListener('click', () => {
    src.value = ''; out.value = '';
    $x('#b64-meta').textContent = '—';
    setStatus('#b64-status', '');
  });
}

// ---------- 大小写 ----------
function bindCase() {
  const area = $x('#cs-area');
  const count = () => {
    const t = area.value;
    $x('#cs-count').textContent = `${t.replace(/\s/g, '').length} 字 / ${t.split('\n').filter(s => s.trim()).length} 行`;
  };
  area.addEventListener('input', count);

  $x('#cs-load').addEventListener('click', () => $x('#cs-file').click());
  $x('#cs-file').addEventListener('change', async () => {
    const f = $x('#cs-file').files[0];
    if (!f) return;
    try {
      setStatus('#cs-status', '载入中…');
      const id = await uploadOne(f);
      const j = await (await fetch('/api/doc/load?id=' + encodeURIComponent(id))).json();
      if (j.error) throw new Error(j.error);
      // 从 HTML 里取纯文本，保持换行
      const box = document.createElement('div');
      box.innerHTML = j.html;
      box.querySelectorAll('p,div,h1,h2,h3,h4,h5,h6,li,tr').forEach(el => el.append('\n'));
      area.value = (box.innerText || box.textContent || '').replace(/\n{3,}/g, '\n\n').trim();
      $x('#cs-name').textContent = f.name;
      count();
      setStatus('#cs-status', '已载入（' + j.kind + '）', 'ok');
    } catch (e) {
      setStatus('#cs-status', '载入失败：' + e.message, 'err');
    }
    $x('#cs-file').value = '';
  });

  document.querySelectorAll('#case [data-case]').forEach(btn => {
    btn.addEventListener('click', async () => {
      if (!area.value.trim()) { setStatus('#cs-status', '先粘点文本或用「载入文件」', 'err'); return; }
      try {
        const j = await postJSON('/api/text/case', { text: area.value, mode: btn.dataset.case });
        area.value = j.text;
        count();
        setStatus('#cs-status', '已应用：' + btn.textContent, 'ok');
      } catch (e) {
        setStatus('#cs-status', e.message, 'err');
      }
    });
  });

  $x('#cs-save').addEventListener('click', async () => {
    if (!area.value.trim()) { setStatus('#cs-status', '内容为空', 'err'); return; }
    try {
      setStatus('#cs-status', '保存中…');
      const esc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
      const html = area.value.split('\n').map(l => `<p>${esc(l) || '<br>'}</p>`).join('');
      const name = ($x('#cs-name').textContent || 'text').replace(/\.\w+$/, '');
      const j = await postJSON('/api/doc/save', { html, format: 'txt', name: name + '.txt' });
      resultRow($x('#cs-results'), `/api/download?job=${j.job}&name=${encodeURIComponent(j.name)}`, j.name, j.job);
      setStatus('#cs-status', '已存成 ' + j.name, 'ok');
    } catch (e) {
      setStatus('#cs-status', '保存失败：' + e.message, 'err');
    }
  });
}

// ---------- 图片编辑器 ----------
function bindImageEditor() {
  const cv = $x('#ie-canvas'), stage = $x('#ie-stage'), empty = $x('#ie-empty');
  const ctx = cv.getContext('2d');
  const st = {
    img: null, name: 'image.png', zoom: 1,
    mode: 'move', color: '#ff3b30', width: 4,
    history: [], hpos: -1, crop: null, drag: null,
  };

  const snap = () => {
    st.history = st.history.slice(0, st.hpos + 1);
    st.history.push(cv.toDataURL('image/png'));
    if (st.history.length > 24) st.history.shift();
    st.hpos = st.history.length - 1;
  };

  const loadDataURL = url => new Promise((res, rej) => {
    const im = new Image();
    im.onload = () => res(im);
    im.onerror = () => rej(new Error('图片读不出来'));
    im.src = url;
  });

  const fit = () => {
    const pad = 24;
    const availW = Math.max(320, stage.clientWidth - pad);
    const availH = Math.max(320, Math.min(620, window.innerHeight - 380));
    const k = Math.min(availW / cv.width, availH / cv.height, 1);
    st.zoom = k;
    cv.style.width = Math.round(cv.width * k) + 'px';
    cv.style.height = Math.round(cv.height * k) + 'px';
    $x('#ie-size').textContent = `${cv.width} × ${cv.height} px · 显示 ${Math.round(k * 100)}%`;
  };

  const setCanvas = async (url, keepZoom) => {
    const im = await loadDataURL(url);
    cv.width = im.width; cv.height = im.height;
    ctx.clearRect(0, 0, cv.width, cv.height);
    ctx.drawImage(im, 0, 0);
    empty.hidden = true;
    if (!keepZoom) fit();
  };

  // 历史操作
  const apply = async (fn) => {
    const before = cv.toDataURL('image/png');
    const im = await loadDataURL(before);
    cv.width = cv.width; // 保持
    const w = im.width, h = im.height;
    fn(im, w, h);
    snap();
  };

  const rotate = dir => apply((im, w, h) => {
    cv.width = h; cv.height = w;
    ctx.clearRect(0, 0, h, w);
    ctx.save();
    if (dir > 0) { ctx.translate(h, 0); ctx.rotate(Math.PI / 2); }
    else { ctx.translate(0, w); ctx.rotate(-Math.PI / 2); }
    ctx.drawImage(im, 0, 0);
    ctx.restore();
    fit();
  });

  const flip = axis => apply((im, w, h) => {
    cv.width = w; cv.height = h;
    ctx.clearRect(0, 0, w, h);
    ctx.save();
    ctx.translate(axis === 'h' ? w : 0, axis === 'v' ? h : 0);
    ctx.scale(axis === 'h' ? -1 : 1, axis === 'v' ? -1 : 1);
    ctx.drawImage(im, 0, 0);
    ctx.restore();
  });

  const filters = {
    gray: (c, w, h) => { const d = c.getImageData(0, 0, w, h); for (let i = 0; i < d.data.length; i += 4) { const g = 0.299 * d.data[i] + 0.587 * d.data[i + 1] + 0.114 * d.data[i + 2]; d.data[i] = d.data[i + 1] = d.data[i + 2] = g; } c.putImageData(d, 0, 0); },
    invert: (c, w, h) => { const d = c.getImageData(0, 0, w, h); for (let i = 0; i < d.data.length; i += 4) { d.data[i] = 255 - d.data[i]; d.data[i + 1] = 255 - d.data[i + 1]; d.data[i + 2] = 255 - d.data[i + 2]; } c.putImageData(d, 0, 0); },
    sepia: (c, w, h) => { const d = c.getImageData(0, 0, w, h); for (let i = 0; i < d.data.length; i += 4) { const r = d.data[i], g = d.data[i + 1], b = d.data[i + 2]; d.data[i] = Math.min(255, 0.393 * r + 0.769 * g + 0.189 * b); d.data[i + 1] = Math.min(255, 0.349 * r + 0.686 * g + 0.168 * b); d.data[i + 2] = Math.min(255, 0.272 * r + 0.534 * g + 0.131 * b); } c.putImageData(d, 0, 0); },
    blur: c => { c.filter = 'blur(3px)'; c.drawImage(cv, 0, 0); c.filter = 'none'; },
    sharpen: (c, w, h) => {
      const src = c.getImageData(0, 0, w, h), out = c.createImageData(w, h);
      const k = [0, -1, 0, -1, 5, -1, 0, -1, 0];
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
        const o = (y * w + x) * 4;
        for (let ch = 0; ch < 3; ch++) {
          let v = 0;
          for (let ky = -1; ky <= 1; ky++) for (let kx = -1; kx <= 1; kx++) {
            const px = Math.min(w - 1, Math.max(0, x + kx)), py = Math.min(h - 1, Math.max(0, y + ky));
            v += src.data[(py * w + px) * 4 + ch] * k[(ky + 1) * 3 + (kx + 1)];
          }
          out.data[o + ch] = Math.max(0, Math.min(255, v));
        }
        out.data[o + 3] = src.data[o + 3];
      }
      c.putImageData(out, 0, 0);
    },
    bright: (c, w, h) => { const d = c.getImageData(0, 0, w, h); for (let i = 0; i < d.data.length; i += 4) { d.data[i] = Math.min(255, d.data[i] + 28); d.data[i + 1] = Math.min(255, d.data[i + 1] + 28); d.data[i + 2] = Math.min(255, d.data[i + 2] + 28); } c.putImageData(d, 0, 0); },
    dark: (c, w, h) => { const d = c.getImageData(0, 0, w, h); for (let i = 0; i < d.data.length; i += 4) { d.data[i] = Math.max(0, d.data[i] - 28); d.data[i + 1] = Math.max(0, d.data[i + 1] - 28); d.data[i + 2] = Math.max(0, d.data[i + 2] - 28); } c.putImageData(d, 0, 0); },
    pixelate: (c, w, h) => {
      const s = 12;
      const small = document.createElement('canvas');
      small.width = Math.max(1, Math.round(w / s));
      small.height = Math.max(1, Math.round(h / s));
      const sc = small.getContext('2d');
      sc.drawImage(cv, 0, 0, small.width, small.height);
      c.imageSmoothingEnabled = false;
      c.clearRect(0, 0, w, h);
      c.drawImage(small, 0, 0, w, h);
      c.imageSmoothingEnabled = true;
    },
    emboss: (c, w, h) => {
      const src = c.getImageData(0, 0, w, h), out = c.createImageData(w, h);
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
        const o = (y * w + x) * 4;
        for (let ch = 0; ch < 3; ch++) {
          const a = src.data[(Math.max(0, y - 1) * w + Math.max(0, x - 1)) * 4 + ch];
          const b = src.data[(Math.min(h - 1, y + 1) * w + Math.min(w - 1, x + 1)) * 4 + ch];
          out.data[o + ch] = Math.max(0, Math.min(255, 128 + (a - b)));
        }
        out.data[o + 3] = src.data[o + 3];
      }
      c.putImageData(out, 0, 0);
    },
  };

  const pos = e => {
    const r = cv.getBoundingClientRect();
    return { x: (e.clientX - r.left) / (r.width / cv.width), y: (e.clientY - r.top) / (r.height / cv.height) };
  };

  // 裁剪框等临时图形：每次动作结束重绘
  const repaint = async () => {
    if (st.history[st.hpos]) await setCanvas(st.history[st.hpos], true);
    if (st.crop) drawCropBox();
  };

  const drawCropBox = () => {
    const c = st.crop;
    ctx.save();
    ctx.strokeStyle = '#ff3b30';
    ctx.lineWidth = Math.max(2, cv.width / 400);
    ctx.setLineDash([8, 5]);
    ctx.strokeRect(c.x, c.y, c.w, c.h);
    ctx.fillStyle = 'rgba(255,59,48,.12)';
    ctx.fillRect(c.x, c.y, c.w, c.h);
    ctx.restore();
  };

  let sketch = null;
  cv.addEventListener('pointerdown', e => {
    if (!st.history.length) return;
    const p = pos(e);
    cv.setPointerCapture(e.pointerId);
    if (st.mode === 'crop') {
      st.drag = { start: p, base: st.history[st.hpos] };
      st.crop = { x: p.x, y: p.y, w: 0, h: 0 };
      return;
    }
    if (st.mode === 'text') {
      const t = prompt('要写入的文字：');
      if (t) {
        ctx.save();
        const size = Math.max(14, st.width * 5);
        ctx.font = `600 ${size}px "Microsoft YaHei", system-ui, sans-serif`;
        ctx.fillStyle = st.color;
        ctx.textBaseline = 'top';
        ctx.fillText(t, p.x, p.y);
        ctx.restore();
        snap();
        setStatus('#ie-status', '已写入文字', 'ok');
      }
      return;
    }
    if (st.mode === 'move') return;
    st.drag = { start: p, base: st.history[st.hpos] };
    sketch = { x0: p.x, y0: p.y, x1: p.x, y1: p.y };
  });

  cv.addEventListener('pointermove', async e => {
    if (!st.drag) return;
    const p = pos(e);
    if (st.mode === 'crop') {
      const s = st.drag.start;
      st.crop = { x: Math.min(s.x, p.x), y: Math.min(s.y, p.y), w: Math.abs(p.x - s.x), h: Math.abs(p.y - s.y) };
      await repaint();
      $x('#ie-crop-apply').hidden = st.crop.w < 4 || st.crop.h < 4;
      $x('#ie-crop-cancel').hidden = false;
      return;
    }
    sketch.x1 = p.x; sketch.y1 = p.y;
    await setCanvas(st.drag.base, true);
    ctx.save();
    ctx.strokeStyle = st.color;
    ctx.fillStyle = 'rgba(255,59,48,.12)';
    ctx.lineWidth = st.width;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    const { x0, y0, x1, y1 } = sketch;
    if (st.mode === 'draw') {
      // 画笔：直接画这段（起点用上一次位置）
      ctx.beginPath();
      const last = st.lastP || { x: x0, y: y0 };
      ctx.moveTo(last.x, last.y);
      ctx.lineTo(x1, y1);
      ctx.stroke();
      st.lastP = { x: x1, y: y1 };
      // 把描线固化，下一段接着画
      st.drag.base = cv.toDataURL('image/png');
    } else if (st.mode === 'line') {
      ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
    } else if (st.mode === 'rect') {
      ctx.beginPath(); ctx.rect(Math.min(x0, x1), Math.min(y0, y1), Math.abs(x1 - x0), Math.abs(y1 - y0));
      ctx.fill(); ctx.stroke();
    } else if (st.mode === 'ellipse') {
      ctx.beginPath();
      ctx.ellipse((x0 + x1) / 2, (y0 + y1) / 2, Math.abs(x1 - x0) / 2, Math.abs(y1 - y0) / 2, 0, 0, Math.PI * 2);
      ctx.fill(); ctx.stroke();
    }
    ctx.restore();
  });

  cv.addEventListener('pointerup', () => {
    if (!st.drag) return;
    st.drag = null;
    st.lastP = null;
    if (st.mode !== 'crop') snap();
    if (sketch) { sketch = null; }
  });

  // 工具条
  $x('#ie-load').addEventListener('click', () => $x('#ie-file').click());
  $x('#ie-file').addEventListener('change', () => openFile($x('#ie-file').files[0]));
  stage.addEventListener('dragover', e => { e.preventDefault(); stage.classList.add('over'); });
  stage.addEventListener('dragleave', () => stage.classList.remove('over'));
  stage.addEventListener('drop', e => {
    e.preventDefault(); stage.classList.remove('over');
    openFile(e.dataTransfer.files[0]);
  });

  async function openFile(f) {
    if (!f) return;
    if (!f.type.startsWith('image/')) { setStatus('#ie-status', '这不是图片文件', 'err'); return; }
    try {
      const url = URL.createObjectURL(f);
      await setCanvas(url);
      snap();
      st.name = f.name;
      setStatus('#ie-status', '已加载 ' + f.name, 'ok');
    } catch (e) {
      setStatus('#ie-status', '加载失败：' + e.message, 'err');
    }
    $x('#ie-file').value = '';
  }

  // 给无头浏览器自测用：没有真实文件选择框时也能把图塞进来
  window.__ieOpen = openFile;

  $x('#ie-undo').addEventListener('click', () => {
    if (st.hpos <= 0) return;
    st.hpos--;
    setCanvas(st.history[st.hpos], true).then(fit);
    setStatus('#ie-status', '已撤销', 'ok');
  });
  $x('#ie-redo').addEventListener('click', () => {
    if (st.hpos >= st.history.length - 1) return;
    st.hpos++;
    setCanvas(st.history[st.hpos], true).then(fit);
    setStatus('#ie-status', '已重做', 'ok');
  });
  $x('#ie-reset').addEventListener('click', () => {
    if (!st.history.length) return;
    st.hpos = 0;
    setCanvas(st.history[0], true).then(fit);
    setStatus('#ie-status', '已回到初始状态', 'ok');
  });
  $x('#ie-rotl').addEventListener('click', () => rotate(-1));
  $x('#ie-rotr').addEventListener('click', () => rotate(1));
  $x('#ie-fliph').addEventListener('click', () => flip('h'));
  $x('#ie-flipv').addEventListener('click', () => flip('v'));

  $x('#ie-mode').addEventListener('change', e => {
    st.mode = e.target.value;
    st.crop = null;
    $x('#ie-crop-apply').hidden = true;
    $x('#ie-crop-cancel').hidden = true;
    repaint();
  });
  $x('#ie-color').addEventListener('input', e => { st.color = e.target.value; });
  $x('#ie-width').addEventListener('input', e => { st.width = Math.max(1, +e.target.value || 1); });

  $x('#ie-crop-apply').addEventListener('click', () => {
    const c = st.crop;
    if (!c || c.w < 4 || c.h < 4) return;
    const src = st.history[st.hpos];
    loadDataURL(src).then(im => {
      const w = Math.round(c.w), h = Math.round(c.h);
      const old = document.createElement('canvas');
      old.width = cv.width; old.height = cv.height;
      old.getContext('2d').drawImage(im, 0, 0);
      cv.width = w; cv.height = h;
      ctx.clearRect(0, 0, w, h);
      ctx.drawImage(old, Math.round(c.x), Math.round(c.y), w, h, 0, 0, w, h);
      st.crop = null;
      $x('#ie-crop-apply').hidden = true;
      $x('#ie-crop-cancel').hidden = true;
      snap(); fit();
      setStatus('#ie-status', `已裁剪为 ${w}×${h}`, 'ok');
    });
  });
  $x('#ie-crop-cancel').addEventListener('click', () => {
    st.crop = null;
    $x('#ie-crop-apply').hidden = true;
    $x('#ie-crop-cancel').hidden = true;
    repaint();
  });

  $x('#ie-filter').addEventListener('change', e => {
    const name = e.target.value;
    e.target.value = '';
    if (!name || !st.history.length) return;
    const fn = filters[name];
    if (!fn) return;
    fn(ctx, cv.width, cv.height);
    snap();
    setStatus('#ie-status', '已应用滤镜', 'ok');
  });

  $x('#ie-format').addEventListener('change', () => {});
  $x('#ie-save').addEventListener('click', async () => {
    if (!st.history.length) { setStatus('#ie-status', '先加载图片', 'err'); return; }
    const fmt = $x('#ie-format').value;
    const mime = fmt === 'jpg' ? 'image/jpeg' : fmt === 'webp' ? 'image/webp' : 'image/png';
    try {
      setStatus('#ie-status', '保存中…');
      // JPEG 没有透明通道，先铺白底再导出，避免黑块
      let data;
      if (fmt === 'jpg') {
        const t = document.createElement('canvas');
        t.width = cv.width; t.height = cv.height;
        const tc = t.getContext('2d');
        tc.fillStyle = '#fff';
        tc.fillRect(0, 0, t.width, t.height);
        tc.drawImage(cv, 0, 0);
        data = t.toDataURL(mime, 0.92);
      } else {
        data = cv.toDataURL(mime, 0.95);
      }
      const j = await postJSON('/api/img/save', { data, format: fmt, name: st.name });
      resultRow($x('#ie-results'), `/api/download?job=${j.job}&name=${encodeURIComponent(j.name)}`, j.name, j.job);
      setStatus('#ie-status', `已保存 ${j.name}（${(j.bytes / 1024).toFixed(0)} KB）`, 'ok');
    } catch (e) {
      setStatus('#ie-status', '保存失败：' + e.message, 'err');
    }
  });

  window.addEventListener('resize', () => { if (st.history.length) fit(); });
}

function bindExtras() {
  if (!$x('#b64-src')) return; // 页面结构不在时静默跳过
  bindBase64();
  bindCase();
  bindImageEditor();
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', () => setTimeout(bindExtras, 0));
} else {
  setTimeout(bindExtras, 0);
}
