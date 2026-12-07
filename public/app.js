const $ = id => document.getElementById(id);
const codaInputs = [...document.querySelectorAll('#codas input')];
const defaults = new Set(['L', 'n', 'm', 'ng']);
let cached = null;
let fileRead = 0;
let imported = null;
let displayed = null;

function showResult(text, exportable = false) {
  $('result').textContent = text;
  displayed = exportable ? text : null;
  $('copy').disabled = $('download').disabled = !exportable;
  $('export-status').textContent = '';
}


function currentInput() {
  return {text: $('source').value, mode: $('mode').value};
}

function matchesInput(entry) {
  const {text, mode} = currentInput();
  return entry && entry.text === text && entry.mode === mode;
}

function selectedCodas() {
  return codaInputs.filter(input => input.checked).map(input => input.value);
}

function renderCached() {
  if (!matchesInput(cached)) return false;
  const visible = new Set(selectedCodas());
  const pieces = cached.display[$('format').value];
  const output = pieces.map(piece => {
    if (typeof piece === 'string') return piece;
    const [base, marker] = piece;
    return base + (visible.has(marker) ? marker : '');
  }).join('');
  showResult(formatOutput(cached.text, output), true);
  return true;
}

function formatOutput(source, output) {
  if ($('layout').value !== 'paired') return output;
  const converted = output.split('\n');
  return source.split('\n').map((line, index) =>
    line.trim() ? line + '\n' + (converted[index] ?? '') : line
  ).join('\n');
}

function applyCodas(enabled) {
  for (const input of codaInputs) input.checked = enabled(input.value);
  renderCached();
}

$('layout').addEventListener('change', renderCached);
$('format').addEventListener('change', renderCached);
$('codas').addEventListener('change', renderCached);
$('all-codas').addEventListener('click', () => applyCodas(() => true));
$('no-codas').addEventListener('click', () => applyCodas(() => false));
$('default-codas').addEventListener('click', () => applyCodas(value => defaults.has(value)));

function updateCount() {
  const source = $('source');
  $('source-count').textContent = '已輸入 ' + source.value.length.toLocaleString('zh-TW') +
    ' / ' + source.maxLength.toLocaleString('zh-TW') + ' 字元';
}

function inputLimitMessage(limit, length) {
  const max = limit.toLocaleString('zh-TW');
  return length === undefined
    ? '檔案超過 ' + max + ' 字元上限，請分段後再載入。'
    : '內容有 ' + length.toLocaleString('zh-TW') + ' 字元，超過 ' + max + ' 字元上限，請先分段。';
}

updateCount();

function onInputChange() {
  updateCount();
  if (!renderCached()) {
    showResult('請按「轉換」更新結果。');
  }
}

$('source').addEventListener('paste', event => {
  const source = $('source');
  const pasted = event.clipboardData?.getData('text/plain');
  if (pasted === undefined) return;
  const length = source.value.length - (source.selectionEnd - source.selectionStart) +
    pasted.replace(/\r\n?/g, '\n').length;
  if (length > source.maxLength) {
    event.preventDefault();
    $('file-status').textContent = inputLimitMessage(source.maxLength, length);
  }
});

$('source').addEventListener('input', () => {
  fileRead++;
  $('file-status').textContent = '';
  onInputChange();
});

$('source-file').addEventListener('change', async event => {
  const picker = event.currentTarget;
  const file = picker.files[0];
  picker.value = '';
  if (!file) return;
  const request = ++fileRead;
  try {
    if (!/\.txt$/i.test(file.name)) throw Error('請選擇 .txt 檔。');
    const source = $('source');
    const limit = source.maxLength;
    if (file.size > limit * 4 + 3) throw Error(inputLimitMessage(limit));
    const bytes = await file.arrayBuffer();
    if (request !== fileRead) return;
    let text;
    try {
      text = new TextDecoder('utf-8', {fatal: true}).decode(bytes).replace(/\r\n?/g, '\n');
    } catch {
      throw Error('無法讀取，請使用 UTF-8 編碼的 .txt。');
    }
    if (text.length > limit) throw Error(inputLimitMessage(limit, text.length));
    if (!text.trim()) throw Error('檔案沒有文字。');
    source.value = text;
    imported = {text, name: file.name.replace(/\.txt$/i, '')};
    $('file-status').textContent = '已載入 ' + file.name;
    onInputChange();
  } catch (error) {
    if (request === fileRead) {
      $('file-status').textContent = error.message;
    }
  }
});

$('copy').addEventListener('click', async () => {
  const text = displayed;
  if (text === null) return;
  try {
    await navigator.clipboard.writeText(text);
    if (displayed === text) $('export-status').textContent = '已複製';
  } catch {
    if (displayed === text) $('export-status').textContent = '無法複製，請手動選取結果或下載 .txt。';
  }
});

function downloadTimestamp(now = new Date()) {
  const pad = value => String(value).padStart(2, '0');
  const date = String(now.getFullYear()) + pad(now.getMonth() + 1) + pad(now.getDate());
  const time = pad(now.getHours()) + pad(now.getMinutes()) + pad(now.getSeconds());
  return date + '-' + time;
}

$('download').addEventListener('click', () => {
  if (displayed === null) return;
  const url = URL.createObjectURL(new Blob([displayed], {type: 'text/plain;charset=utf-8'}));
  const link = document.createElement('a');
  link.href = url;
  const base = imported?.text === $('source').value && imported.name
    ? imported.name
    : 'kor2bopo-' + downloadTimestamp();
  const suffix = $('layout').value === 'paired' ? 'phonetic-paired' : 'phonetic';
  link.download = base + '-' + suffix + '.txt';
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

$('mode').addEventListener('change', onInputChange);
$('convert').addEventListener('click', async () => {
  if (renderCached()) return;
  const button = $('convert');
  const input = currentInput();
  button.disabled = true;
  showResult('轉換中…');
  try {
    const response = await fetch('/api/convert', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({...input, format: $('format').value, codas: selectedCodas(),
        include_display: true}),
    });
    const result = await response.json();
    if (!response.ok) throw Error(result.error || response.status);
    if (!matchesInput(input)) return;
    if (result.display) {
      cached = {...input, display: result.display};
      renderCached();
    } else {
      showResult(formatOutput(input.text, result.output), true);
    }
  } catch (error) {
    if (matchesInput(input)) showResult('轉換失敗：' + error.message);
  } finally {
    button.disabled = false;
  }
});
