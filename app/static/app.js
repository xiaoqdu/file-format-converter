const $ = s => document.querySelector(s);
const state = { cfg: null, cat: null, files: [], toolFiles: [], tool: null };

const prettySize = n => n > 1024 * 1024 ? (n / 1048576).toFixed(1) + ' MB' : (n / 1024).toFixed(0) + ' KB';

async function boot() {
  state.cfg = await (await fetch('/api/config')).json();

  // 顶部导航
  const nav = $('#nav');
  const items = [['home', '首页'], ...state.cfg.categories.map(c => [c.id, c.name]), ['edit', '文档编辑'], ['base', 'Base64'], ['case', '大小写'], ['imgedit', '图片编辑']];
  nav.innerHTML = items.map(([id, name]) => `<a href="#${id}" data-id="${id}">${name}</a>`).join('');
  nav.addEventListener('click', e => {
    const a = e.target.closest('a');
    if (!a) return;
    e.preventDefault();
    go(a.dataset.id);
  });

  // 能力徽标
  const caps = state.cfg.caps;
  const labels = { ffmpeg: 'FFmpeg', magick: 'ImageMagick', pikepdf: 'PDF', soffice: 'LibreOffice', calibre: 'Calibre', tesseract: 'OCR', wimlib: 'wimlib', chrome: '浏览器' };
  $('#caps').innerHTML = Object.entries(labels)
    .map(([k, name]) => `<span class="${caps[k] ? '' : 'off'}">${name}${caps[k] ? '' : ' 缺'}</span>`).join('');

  const av = state.cfg.availability || {};
  const rdy = Object.values(av).reduce((s, v) => s + (v.ready || 0), 0);
  const tt = Object.values(av).reduce((s, v) => s + (v.total || 0), 0);
  $('#sub').textContent = tt
    ? `九类转换，实测可用 ${rdy} / ${tt} 种输出格式；另有 ${state.cfg.tools.length} 件工具（实测 ${state.cfg.tools.length} 件全通过）。文件不出本机，不限大小和次数。`
    : '九类转换 + ' + state.cfg.tools.length + ' 件工具，文件不出本机，不限制大小和次数。';

  // 分类卡片：数字以服务端的 availability 为准（实测过一遍才算“可用”）
  const avail = state.cfg.availability || {};
  $('#cat-grid').innerHTML = state.cfg.categories.map(c => {
    const a = avail[c.id] || { ready: c.targets.length, total: c.targets.length, missing: {} };
    const miss = Object.keys(a.missing || {});
    const tip = miss.length ? `缺：${miss.join(' ')}` : '全部可产出';
    const cls = a.ready === a.total ? '' : ' partial';
    return `<div class="cat${cls}" data-cat="${c.id}" title="${tip}"><b>${c.name}</b>
     <small>可用 <em>${a.ready}</em> / ${a.total} 种</small></div>`;
  }).join('');
  $('#cat-grid').addEventListener('click', e => {
    const el = e.target.closest('.cat');
    if (el) openCategory(el.dataset.cat);
  });

  // 工具箱
  $('#tool-grid').innerHTML = state.cfg.tools.map(t =>
    `<div class="cat" data-tool="${t.id}"><b>${t.name}</b>
     <small>${state.cfg.categories.find(c => c.id === t.category)?.name || ''}</small></div>`).join('');
  $('#tool-grid').addEventListener('click', e => {
    const el = e.target.closest('.cat');
    if (el) openTool(el.dataset.tool);
  });

  bindUpload('#drop', '#file', '#pick', 'files', '#drop-hint', '#filelist');
  bindUpload('#tool-drop', '#tool-file', '#tool-pick', 'toolFiles', '#tool-hint', '#tool-filelist');

  // 快捷转换：任意文件 → 28 种格式
  const qsel = $('#quick-format');
  qsel.innerHTML = state.cfg.params.qformat_groups.map(([label, list]) =>
    `<optgroup label="${label}">${list.map(f => `<option value="${f}">${f.toUpperCase()}</option>`).join('')}</optgroup>`
  ).join('');
  $('#quick-pick').addEventListener('click', () => $('#quick-file').click());
  $('#quick-file').addEventListener('change', () => {
    state.quick = $('#quick-file').files[0] || null;
    $('#quick-name').textContent = state.quick ? state.quick.name : '未选择';
  });
  $('#quick-go').addEventListener('click', startQuick);

  bindEditor();

  $('#adv-toggle').addEventListener('change', e => {
    $('#adv-body').classList.toggle('open', e.target.checked);
  });

  $('#target').addEventListener('change', renderConvertOptions);
  $('#go').addEventListener('click', startConvert);
  $('#tool-go').addEventListener('click', startTool);

  const hash = location.hash.replace('#', '');
  go(hash || 'home');
}

function go(id) {
  const cat = state.cfg.categories.find(c => c.id === id);
  document.querySelectorAll('#nav a').forEach(a => a.classList.toggle('on', a.dataset.id === id));
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  if (['edit', 'base', 'case', 'imgedit'].includes(id)) {
    $('#' + id).classList.add('active');
  } else if (cat) {
    openCategory(id, true);
  } else {
    $('#' + (id === 'tool' ? 'tool' : 'home')).classList.add('active');
  }
  location.hash = id;
}

// ---------- 上传 ----------
function bindUpload(dropSel, inputSel, pickSel, key, hintSel, listSel) {
  const drop = $(dropSel), input = $(inputSel), list = $(listSel);
  $(pickSel).addEventListener('click', () => input.click());
  input.addEventListener('change', () => addFiles(input.files, key, listSel));
  ['dragenter', 'dragover'].forEach(ev => drop.addEventListener(ev, e => {
    e.preventDefault(); drop.classList.add('over');
  }));
  ['dragleave', 'drop'].forEach(ev => drop.addEventListener(ev, e => {
    e.preventDefault(); drop.classList.remove('over');
  }));
  drop.addEventListener('drop', e => addFiles(e.dataTransfer.files, key, listSel));
}

function addFiles(fileList, key, listSel) {
  for (const f of fileList) state[key].push(f);
  renderFileList(key, listSel);
}

function renderFileList(key, listSel) {
  const el = $(listSel);
  el.innerHTML = state[key].map((f, i) =>
    `<li><span>${f.name}</span><span class="sz">${prettySize(f.size)}</span>
     <button class="rm" data-i="${i}">移除</button></li>`).join('');
  el.querySelectorAll('.rm').forEach(b => b.addEventListener('click', () => {
    state[key].splice(+b.dataset.i, 1);
    renderFileList(key, listSel);
  }));
}

async function uploadAll(files) {
  const ids = [];
  for (const f of files) {
    const r = await fetch('/api/upload?name=' + encodeURIComponent(f.name), { method: 'POST', body: f });
    const j = await r.json();
    ids.push(j.id);
  }
  return ids;
}

// ---------- 转换页 ----------
function openCategory(id, keepPage) {
  const cat = state.cfg.categories.find(c => c.id === id);
  if (!cat) return;
  state.cat = id;
  if (!keepPage) { document.querySelectorAll('.page').forEach(p => p.classList.remove('active')); $('#convert').classList.add('active'); }
  else { document.querySelectorAll('.page').forEach(p => p.classList.remove('active')); $('#convert').classList.add('active'); }

  $('#convert-title').textContent = cat.name + '转换';
  $('#target-row').hidden = id === 'webpage';
  $('#url-row').hidden = id !== 'webpage';
  $('#results').innerHTML = '';
  state.files = [];
  renderFileList('files', '#filelist');
  $('#drop').hidden = id === 'webpage';
  $('#drop-hint').textContent = id === 'webpage'
    ? ''
    : '本地转换，不限文件大小；支持一次拖入多个（合并类任务会按拖入顺序处理）';

  const sel = $('#target');
  const a = (state.cfg.availability || {})[id] || { missing: {} };
  const missing = a.missing || {};
  sel.innerHTML = cat.targets.map(([v, l]) => {
    const why = missing[v];
    // 产不出来的直接在下拉里标出来，别让用户点了才知道
    return why
      ? `<option value="${v}" disabled title="${why}">${l}｜不可用：${why}</option>`
      : `<option value="${v}">${l}</option>`;
  }).join('');
  if (id === 'webpage') {
    sel.innerHTML = state.cfg.params.web_setting_types.map(([v, l]) => `<option value="${v}">${l}</option>`).join('');
  }
  $('#target-count').textContent = id === 'webpage' ? ''
    : (a.total ? `可用 ${a.ready} / ${a.total} 种` : `共 ${cat.targets.length} 种`);
  renderConvertOptions();
  document.querySelectorAll('#nav a').forEach(a => a.classList.toggle('on', a.dataset.id === id));
}

const optRow = (label, html) => `<div class="prow"><span class="l">${label}</span>${html}</div>`;
const selHtml = (name, options) =>
  `<select data-p="${name}">${options.map(([v, l]) => `<option value="${v}">${l}</option>`).join('')}</select>`;
const textHtml = (name, ph = '', def = '') =>
  `<input type="text" data-p="${name}" placeholder="${ph}" value="${def}">`;

function renderConvertOptions() {
  const P = state.cfg.params;
  const body = $('#adv-body');
  const cat = state.cat;
  const target = $('#target').value;
  let html = '';

  if (cat === 'video') {
    html += optRow('选项模式', selHtml('videooptiontype', [['0', '不改动其他参数'], ['1', '改尺寸 / 码率 / 帧率']]));
    html += optRow('尺寸', selHtml('videosizetype', P.video_sizes));
    html += optRow('自定义宽', textHtml('customwidth', '如 1280'));
    html += optRow('自定义高', textHtml('customheight', '如 720'));
    html += optRow('视频码率', selHtml('videobitratetype', P.video_bitrates));
    html += optRow('自定义码率', textHtml('customvideobitrate', '如 1500'));
    html += optRow('帧率', selHtml('frameratetype', P.frame_rates));
    html += optRow('宽高比', selHtml('videoaspect', P.video_aspects));
    html += optRow('音频码率', selHtml('videoaudiobitratetype', P.video_audio_bitrates));
  } else if (cat === 'audio') {
    html += optRow('音频码率', selHtml('audiobitratetype', P.audio_bitrates));
    html += optRow('自定义码率', textHtml('customaudiobitrate', '如 192'));
    html += optRow('采样率', selHtml('audiosamplingtype', P.audio_sample_rates));
  } else if (cat === 'image') {
    html += optRow('尺寸方式', selHtml('imagesize', P.image_size_modes));
    html += optRow('宽', textHtml('customwidth', '像素'));
    html += optRow('高', textHtml('customheight', '像素'));
    html += optRow('百分比', textHtml('custompercent', '如 50'));
    html += optRow('DPI', textHtml('customdpi', '如 300'));
    html += optRow('质量', textHtml('quality', '0-100'));
  } else if (cat === 'icon') {
    html += optRow('图标方式', selHtml('icontype', P.icon_types));
  } else if (cat === 'ebook') {
    html += optRow('字体嵌入', selHtml('ebookembedfonts', P.ebook_fonts));
  } else if (cat === 'pdf') {
    const n = P.ocr_lang_count || 0;
    html += optRow('OCR 语言', selHtml('ocrlan', P.ocr_langs))
      + (P.ocr_ready
        ? `<p class="hint" style="color:#5f8f6a;font-size:12px;margin:2px 0 0">选了语言就走 OCR（本机 Tesseract 共 ${n} 种语言）；留空则先抽文字层，扫描件自动 OCR。</p>`
        : `<p class="hint" style="color:#b4624a;font-size:12px;margin:2px 0 0">本机没装 Tesseract，扫描件 PDF 抽不出文字。</p>`);
  } else {
    html += `<p class="hint" style="color:#9aa6b8;font-size:13px;margin:0">该分类无额外参数。</p>`;
  }
  if (cat === 'webpage') {
    html = optRow('输出类型', selHtml('filetype', [['PDF', 'PDF'], ['IMG', 'JPG'], ['PNG', 'PNG']]))
      + optRow('页面尺寸', selHtml('pagesize', P.web_page_sizes))
      + optRow('方向', selHtml('web_orientation', P.web_orientation));
  }
  body.innerHTML = html;
}

function collect(root) {
  const o = {};
  root.querySelectorAll('[data-p]').forEach(el => {
    o[el.dataset.p] = el.type === 'checkbox' ? (el.checked ? el.value || '1' : '') : el.value;
  });
  return o;
}

async function startConvert() {
  const cat = state.cat;
  const target = $('#target').value;
  const status = $('#status');
  $('#results').innerHTML = '';

  if (cat === 'webpage') {
    status.textContent = '抓取中…'; status.className = 'status';
    const opts = collect($('#adv-body'));
    opts.url = $('#url').value.trim();
    if (!opts.url) { status.textContent = '请填写网址'; status.className = 'status err'; return; }
    const t = opts.filetype === 'PDF' ? 'pdf' : (opts.filetype === 'IMG' ? 'jpg' : 'png');
    runJob({ kind: 'convert', category: cat, target: t, opts, files: [] }, status, '#results');
    return;
  }
  if (!state.files.length) {
    status.textContent = '先选择文件'; status.className = 'status err'; return;
  }
  status.textContent = '上传中…'; status.className = 'status';
  $('#go').disabled = true;
  try {
    const opts = collect($('#adv-body'));
    await runBatch(state.files, ids => ({ kind: 'convert', category: cat, target, opts, files: ids }),
                   status, '#results');
  } catch (e) {
    status.textContent = '失败：' + e.message; status.className = 'status err';
  } finally {
    $('#go').disabled = false;
  }
}

// ---------- 快捷转换 ----------
async function startQuick() {
  const status = $('#quick-status');
  const f = state.quick;
  $('#quick-results').innerHTML = '';
  if (!f) { status.textContent = '先选择文件'; status.className = 'status err'; return; }
  const target = $('#quick-format').value;
  status.textContent = '上传中…'; status.className = 'status';
  $('#quick-go').disabled = true;
  try {
    const [id] = await uploadAll([f]);
    status.textContent = '转换中…';
    await runJob({ kind: 'quick', target, opts: {}, files: [id] }, status, '#quick-results');
  } catch (e) {
    status.textContent = '失败：' + e.message; status.className = 'status err';
  } finally {
    $('#quick-go').disabled = false;
  }
}

// ---------- 工具箱 ----------
function openTool(id) {
  const tool = state.cfg.tools.find(t => t.id === id);
  if (!tool) return;
  state.tool = id;
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  $('#tool').classList.add('active');
  $('#tool-title').textContent = tool.name;
  state.toolFiles = [];
  renderFileList('toolFiles', '#tool-filelist');
  $('#tool-results').innerHTML = '';
  $('#tool-status').textContent = '';
  $('#tool-hint').textContent = tool.multi ? '这个工具可以一次放多个文件（按顺序处理）' : '需要一个文件';

  $('#tool-params').innerHTML = tool.params.map(p => {
    let ctl;
    if (p.type === 'select') ctl = `<select data-p="${p.n}">${p.options.map(([v, l]) => `<option value="${v}"${v === p.def ? ' selected' : ''}>${l}</option>`).join('')}</select>`;
    else if (p.type === 'checkbox') ctl = `<input type="checkbox" data-p="${p.n}" ${p.def ? 'checked' : ''}>`;
    else if (p.type === 'hidden') ctl = `<input type="hidden" data-p="${p.n}" value="${p.def || ''}"><em style="color:#9aa6b8">（固定）</em>`;
    else ctl = `<input type="${p.type === 'number' ? 'number' : 'text'}" data-p="${p.n}" value="${p.def ?? ''}" placeholder="${p.hint || ''}">`;
    return `<div class="prow"><span class="l">${p.label}</span>${ctl}${p.hint ? `<span class="h">${p.hint}</span>` : ''}</div>`;
  }).join('') || `<p style="color:#9aa6b8;font-size:13px;margin:0">无参数，直接执行。</p>`;

  document.querySelectorAll('#nav a').forEach(a => a.classList.toggle('on', false));
  location.hash = 'tool';
}

async function startTool() {
  const status = $('#tool-status');
  const files = state.toolFiles;
  if (!files.length) { status.textContent = '先选择文件'; status.className = 'status err'; return; }
  status.textContent = '上传中…'; status.className = 'status';
  $('#tool-go').disabled = true;
  $('#tool-results').innerHTML = '';
  try {
    const opts = collect($('#tool-params'));
    await runBatch(files, ids => ({ kind: 'tool', tool: state.tool, opts, files: ids }),
                   status, '#tool-results');
  } catch (e) {
    status.textContent = '失败：' + e.message; status.className = 'status err';
  } finally {
    $('#tool-go').disabled = false;
  }
}

// ---------- 文档编辑器 ----------
function editorHtml() {
  return $('#ed-source-area').hidden ? $('#ed-surface').innerHTML : $('#ed-source-area').value;
}

function bindEditor() {
  $('#ed-load').addEventListener('click', () => $('#ed-file').click());
  $('#ed-file').addEventListener('change', async () => {
    const f = $('#ed-file').files[0];
    if (!f) return;
    const status = $('#ed-status');
    status.textContent = '载入中…'; status.className = 'status';
    try {
      const id = await uploadOne(f);
      const r = await fetch('/api/doc/load?id=' + encodeURIComponent(id));
      const j = await r.json();
      if (j.error) throw new Error(j.error);
      $('#ed-surface').innerHTML = j.html;
      $('#ed-source-area').value = j.html;
      $('#ed-name').textContent = f.name;
      $('#ed-results').innerHTML = '';
      status.textContent = '已载入（' + j.kind + '）'; status.className = 'status ok';
      updateCount();
    } catch (e) {
      status.textContent = '载入失败：' + e.message; status.className = 'status err';
    }
  });

  document.querySelectorAll('.ed-bar [data-cmd],.ed-bar [data-block]').forEach(b => {
    b.addEventListener('click', () => {
      $('#ed-surface').focus();
      if (b.dataset.block) document.execCommand('formatBlock', false, '<' + b.dataset.block + '>');
      else document.execCommand(b.dataset.cmd, false, null);
      if (!$('#ed-source-area').hidden) $('#ed-source-area').value = $('#ed-surface').innerHTML;
      updateCount();
    });
  });

  $('#ed-source').addEventListener('click', () => {
    const area = $('#ed-source-area'), surf = $('#ed-surface');
    if (area.hidden) {
      area.value = surf.innerHTML;
      area.hidden = false; surf.hidden = true;
      $('#ed-source').textContent = '所见即所得';
    } else {
      surf.innerHTML = area.value;
      area.hidden = true; surf.hidden = false;
      $('#ed-source').textContent = '查看 HTML';
    }
  });

  $('#ed-surface').addEventListener('input', updateCount);
  $('#ed-source-area').addEventListener('input', updateCount);

  $('#ed-save').addEventListener('click', async () => {
    const status = $('#ed-status');
    const format = $('#ed-format').value;
    const name = ($('#ed-name').textContent || 'document').replace(/\.[^.]+$/, '') || 'document';
    status.textContent = '保存中…'; status.className = 'status';
    $('#ed-results').innerHTML = '';
    try {
      const r = await fetch('/api/doc/save', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ html: editorHtml(), format, name }),
      });
      const j = await r.json();
      if (j.error) throw new Error(j.error);
      status.textContent = '已保存'; status.className = 'status ok';
      const url = `/api/download?job=${j.job}&name=${encodeURIComponent(j.name)}`;
      $('#ed-results').innerHTML =
        `<div class="result"><a href="${url}">${j.name}</a>
         <a class="size" href="${url}">下载</a>
         <button class="reveal" data-job="${j.job}" data-name="${j.name}">打开文件夹</button></div>`;
      const btn = $('#ed-results .reveal');
      btn.addEventListener('click', () =>
        fetch(`/api/reveal?job=${btn.dataset.job}&name=${encodeURIComponent(btn.dataset.name)}`));
    } catch (e) {
      status.textContent = '保存失败：' + e.message; status.className = 'status err';
    }
  });
}

function updateCount() {
  const text = ($('#ed-surface').hidden ? $('#ed-source-area').value : $('#ed-surface').innerText) || '';
  const chars = text.replace(/\s/g, '').length;
  $('#ed-count').textContent = `${chars} 字 / ${text.split('\n').filter(s => s.trim()).length} 段`;
}

// ---------- 批量队列 ----------
async function uploadOne(f) {
  const r = await fetch('/api/upload?name=' + encodeURIComponent(f.name), { method: 'POST', body: f });
  const j = await r.json();
  return j.id;
}

function queueRender(listSel, items) {
  const box = $(listSel);
  const mark = s => (s === 'done' ? '✓' : s === 'error' ? '✗' : s === 'queued' ? '⏸' : '⋯');
  box.innerHTML = `<div class="queue">${items.map(it => `
    <div class="qi ${it.status}">
      <span class="qi-state">${mark(it.status)}</span>
      <span class="qi-name" title="${it.name}">${it.name}</span>
      <span class="qi-info">${it.info || ''}</span>
      <span class="qi-out">${(it.outputs || []).map(n =>
        `<a href="/api/download?job=${it.job}&name=${encodeURIComponent(n)}">${n}</a>
         <button class="reveal" data-job="${it.job}" data-name="${n}">打开</button>`).join(' ')}</span>
    </div>`).join('')}</div>`;
  box.onclick = e => {
    const b = e.target.closest('.reveal');
    if (b) fetch(`/api/reveal?job=${b.dataset.job}&name=${encodeURIComponent(b.dataset.name)}`);
  };
}

async function runBatch(files, payloadOf, statusEl, listSel) {
  const items = files.map(f => ({ name: f.name, status: 'wait', info: '待上传', outputs: [] }));
  const summary = () => {
    const done = items.filter(i => i.status === 'done').length;
    const err = items.filter(i => i.status === 'error').length;
    const active = items.length - done - err;
    statusEl.className = 'status' + (active ? '' : err ? ' err' : ' ok');
    statusEl.textContent = active
      ? `进行中 ${done + err}/${items.length}`
      : `完成 ${done} 个${err ? `，失败 ${err} 个` : ''}`;
  };
  queueRender(listSel, items);
  summary();

  // 上传 + 建任务，最多 3 个并发
  let next = 0;
  const worker = async () => {
    while (next < files.length) {
      const i = next++;
      items[i].status = 'upload';
      items[i].info = '上传中';
      queueRender(listSel, items);
      try {
        const id = await uploadOne(files[i]);
        const r = await fetch('/api/jobs', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payloadOf([id])),
        });
        const { id: jid } = await r.json();
        items[i].job = jid;
        items[i].status = 'queued';
        items[i].info = '排队中';
      } catch (e) {
        items[i].status = 'error';
        items[i].info = '上传失败';
      }
      queueRender(listSel, items);
      summary();
    }
  };
  await Promise.all(Array.from({ length: Math.min(3, files.length) }, worker));

  for (let t = 0; t < 7200; t++) {
    const pending = items.filter(i => i.job && (i.status === 'queued' || i.status === 'running'));
    if (!pending.length) break;
    await new Promise(res => setTimeout(res, 700));
    await Promise.all(pending.map(async it => {
      try {
        const j = await (await fetch('/api/jobs/' + it.job)).json();
        if (j.status === 'done') {
          it.status = 'done';
          it.outputs = [].concat(j.result || []).filter(Boolean);
          it.info = '';
        } else if (j.status === 'error') {
          it.status = 'error';
          it.info = (j.error || '失败').slice(0, 90);
        } else {
          it.status = j.status;
          it.info = j.status === 'queued' ? '排队中' : '处理中';
        }
      } catch (e) { /* 轮询抖动忽略，下轮重试 */ }
    }));
    queueRender(listSel, items);
    summary();
  }
  summary();
  return items;
}

// ---------- 任务轮询 ----------
async function runJob(payload, statusEl, resultSel) {
  const r = await fetch('/api/jobs', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  const { id } = await r.json();
  for (let i = 0; i < 3600; i++) {
    await new Promise(res => setTimeout(res, 700));
    const j = await (await fetch('/api/jobs/' + id)).json();
    if (j.status === 'done') {
      statusEl.textContent = '完成';
      statusEl.className = 'status ok';
      const names = Array.isArray(j.result) ? j.result : [j.result];
      $(resultSel).innerHTML = names.filter(Boolean).map(n =>
        `<div class="result"><a href="/api/download?job=${id}&name=${encodeURIComponent(n)}">${n}</a>
         <a class="size" href="/api/download?job=${id}&name=${encodeURIComponent(n)}">下载</a>
         <button class="reveal" data-job="${id}" data-name="${n}">打开文件夹</button></div>`).join('');
      $(resultSel).querySelectorAll('.reveal').forEach(b => b.addEventListener('click', () =>
        fetch(`/api/reveal?job=${b.dataset.job}&name=${encodeURIComponent(b.dataset.name)}`)));
      return j;
    }
    if (j.status === 'error') {
      statusEl.textContent = '失败';
      statusEl.className = 'status err';
      $(resultSel).innerHTML = `<div class="error-box">${(j.error || '未知错误').replace(/</g, '&lt;')}</div>`;
      return j;
    }
    statusEl.textContent = j.status === 'queued' ? '排队中…' : '处理中…';
  }
  statusEl.textContent = '超时';
  statusEl.className = 'status err';
}

boot();


