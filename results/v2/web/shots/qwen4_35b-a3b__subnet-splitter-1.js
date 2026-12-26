
"use strict";

/* ===== BigInt Helpers ===== */
function ipToBig(ip) {
  const parts = ip.split('.');
  if (parts.length !== 4) return null;
  let result = 0n;
  for (let i = 0; i < 4; i++) {
    const n = parseInt(parts[i], 10);
    if (isNaN(n) || n < 0 || n > 255 || parts[i] !== String(n)) return null;
    result = (result << 8n) | BigInt(n);
  }
  return result;
}

function bigToIP(n) {
  return [
    Number((n >> 24n) & 0xFFn),
    Number((n >> 16n) & 0xFFn),
    Number((n >> 8n) & 0xFFn),
    Number(n & 0xFFn)
  ].join('.');
}

function ipv6ToBig(ip) {
  let s = ip.toLowerCase().trim();
  if (s.includes('%')) s = s.split('%')[0];
  if (!/^([0-9a-f:]+)$/.test(s)) return null;

  let head, tail;
  const dc = s.split('::');
  if (dc.length > 2) return null;

  if (dc.length === 2) {
    head = dc[0] ? dc[0].split(':') : [];
    tail = dc[1] ? dc[1].split(':') : [];
    if (head.length + tail.length > 8) return null;
    const groups = [];
    for (const g of head) {
      if (!/^[0-9a-f]{1,4}$/.test(g)) return null;
      groups.push(parseInt(g, 16));
    }
    const pad = 8 - head.length - tail.length;
    for (let i = 0; i < pad; i++) groups.push(0);
    for (const g of tail) {
      if (!/^[0-9a-f]{1,4}$/.test(g)) return null;
      groups.push(parseInt(g, 16));
    }
    let result = 0n;
    for (const g of groups) result = (result << 16n) | BigInt(g);
    return result;
  } else {
    const groups = s.split(':');
    if (groups.length !== 8) return null;
    let result = 0n;
    for (const g of groups) {
      if (!/^[0-9a-f]{1,4}$/.test(g)) return null;
      result = (result << 16n) | BigInt(parseInt(g, 16));
    }
    return result;
  }
}

function bigToIPv6(n) {
  const groups = [];
  for (let i = 0; i < 8; i++) {
    groups.push(Number((n >> BigInt((7 - i) * 16)) & 0xFFFFn));
  }
  // RFC 5952: find longest run of 0+ groups (>=2), leftmost wins
  let bestStart = -1, bestLen = 0;
  let curStart = -1, curLen = 0;
  for (let i = 0; i < 8; i++) {
    if (groups[i] === 0) {
      if (curStart === -1) curStart = i;
      curLen++;
      if (curLen > bestLen) { bestStart = curStart; bestLen = curLen; }
    } else {
      curStart = -1; curLen = 0;
    }
  }
  if (curLen > bestLen) { bestStart = curStart; bestLen = curLen; }

  let result;
  if (bestLen >= 2) {
    const before = groups.slice(0, bestStart).map(g => g.toString(16));
    const after = groups.slice(bestStart + bestLen).map(g => g.toString(16));
    if (before.length === 0 && after.length === 0) result = '::';
    else if (before.length === 0) result = '::' + after.join(':');
    else if (after.length === 0) result = before.join(':') + '::';
    else result = before.join(':') + '::' + after.join(':');
  } else {
    result = groups.map(g => g.toString(16)).join(':');
  }
  return result;
}

/* ===== CIDR Parsing ===== */
function parseCIDR(cidr) {
  if (!cidr || typeof cidr !== 'string') return null;
  const s = cidr.trim();
  const slash = s.lastIndexOf('/');
  if (slash < 1) return null;
  const addr = s.substring(0, slash);
  const pfxStr = s.substring(slash + 1);
  if (!/^\d+$/.test(pfxStr)) return null;
  const prefix = parseInt(pfxStr, 10);

  if (addr.includes(':')) {
    if (prefix < 0 || prefix > 128) return null;
    const big = ipv6ToBig(addr);
    if (big === null) return null;
    return { version: 6, network: big & mask6(prefix), prefix, total: 128 - prefix };
  } else {
    if (prefix < 0 || prefix > 32) return null;
    const big = ipToBig(addr);
    if (big === null) return null;
    return { version: 4, network: big & mask4(prefix), prefix, total: 32 - prefix };
  }
}

function mask4(prefix) {
  if (prefix === 0) return 0n;
  return ((1n << 32n) - 1n) ^ ((1n << BigInt(32 - prefix)) - 1n);
}

function mask6(prefix) {
  if (prefix === 0) return 0n;
  return ((1n << 128n) - 1n) ^ ((1n << BigInt(128 - prefix)) - 1n);
}

function maskForPrefix(version, prefix) {
  return version === 4 ? mask4(prefix) : mask6(prefix);
}

function totalBits(version) { return version === 4 ? 32 : 128; }

function addrCount(version, prefix) {
  return 1n << BigInt(totalBits(version) - prefix);
}

function addrStr(version, n) {
  return version === 4 ? bigToIP(n) : bigToIPv6(n);
}

/* ===== Azure Reserved ===== */
function azureReservedCount(version, prefix) {
  if (version !== 4) return 0;
  const total = 1 << (32 - prefix);
  if (total <= 5) return 0;
  return 5; // first 4 + last 1
}

/* ===== bench API ===== */
function benchInfo(cidr, azure) {
  const parsed = parseCIDR(cidr);
  if (!parsed) return null;
  const { version, network, prefix } = parsed;
  const bits = totalBits(version);
  const total = addrCount(version, prefix);
  const totalNum = Number(total);

  if (version === 4) {
    const netAddr = network;
    const bcastAddr = network | ((1n << BigInt(bits - prefix)) - 1n);
    let firstHost, lastHost, usable;

    if (azure) {
      const res = azureReservedCount(version, prefix);
      if (totalNum <= res) {
        usable = 0;
        firstHost = '';
        lastHost = '';
      } else {
        usable = totalNum - res;
        firstHost = bigToIP(netAddr + 4n);
        lastHost = bigToIP(bcastAddr - 1n);
      }
    } else {
      usable = totalNum;
      firstHost = bigToIP(netAddr);
      lastHost = bigToIP(bcastAddr);
    }

    return {
      network: bigToIP(netAddr),
      broadcast: bigToIP(bcastAddr),
      firstHost,
      lastHost,
      usable
    };
  } else {
    const lastAddr = network | ((1n << BigInt(bits - prefix)) - 1n);
    return {
      network: bigToIPv6(network),
      last: bigToIPv6(lastAddr),
      broadcast: bigToIPv6(lastAddr),
      firstHost: bigToIPv6(network),
      lastHost: bigToIPv6(lastAddr),
      usable: totalNum
    };
  }
}

function benchSplit(cidr, newPrefix) {
  const parsed = parseCIDR(cidr);
  if (!parsed) return null;
  const { version, network, prefix } = parsed;
  const bits = totalBits(version);
  const np = parseInt(newPrefix, 10);
  if (isNaN(np) || np < 0 || np > bits) return null;
  if (np < prefix) return null;

  const count = 1 << (np - prefix);
  const blockSize = addrCount(version, np);
  const result = [];
  for (let i = 0; i < count; i++) {
    const addr = network + BigInt(i) * blockSize;
    result.push(addrStr(version, addr) + '/' + np);
  }
  return result;
}

function benchInfo6(cidr) {
  const parsed = parseCIDR(cidr);
  if (!parsed || parsed.version !== 6) return null;
  const { network, prefix } = parsed;
  const lastAddr = network | ((1n << BigInt(128 - prefix)) - 1n);
  return {
    network: bigToIPv6(network),
    last: bigToIPv6(lastAddr)
  };
}

window.bench = { info: benchInfo, split: benchSplit, info6: benchInfo6 };

/* ===== App State ===== */
const state = {
  cidr: '',
  azure: false,
  parsed: null,
  splitBlocks: []
};

/* ===== DOM refs ===== */
const $ = id => document.getElementById(id);
const cidrInput = $('cidr-input');
const cidrError = $('cidr-error');
const infoCard = $('info-card');
const infoGrid = $('info-grid');
const visualMap = $('visual-map');
const splitCard = $('split-card');
const splitPrefix = $('split-prefix');
const splitError = $('split-error');
const splitGrid = $('split-grid');
const splitVisual = $('split-visual');
const shareCard = $('share-card');
const shareUrl = $('share-url');
const toast = $('toast');
const azureToggle = $('azure-toggle');

/* ===== Toast ===== */
let toastTimer = 0;
function showToast(msg) {
  toast.textContent = msg;
  toast.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove('show'), 2000);
}

/* ===== URL Hash ===== */
function encodeState() {
  if (!state.cidr) return;
  const params = new URLSearchParams();
  params.set('cidr', state.cidr);
  if (state.azure) params.set('az', '1');
  if (state.splitBlocks.length > 0) params.set('sp', state.splitBlocks.join(','));
  const hash = params.toString();
  history.replaceState(null, '', '#' + hash);
  shareUrl.value = location.href;
  shareCard.hidden = false;
}

function decodeState() {
  const hash = location.hash.slice(1);
  if (!hash) return;
  const params = new URLSearchParams(hash);
  const cidr = params.get('cidr');
  if (cidr) {
    cidrInput.value = cidr;
    state.azure = params.get('az') === '1';
    azureToggle.checked = state.azure;
    const sp = params.get('sp');
    state.splitBlocks = sp ? sp.split(',').filter(Boolean) : [];
    calculate();
  }
}

/* ===== Create info item element ===== */
function createInfoItem(label, value, cls) {
  const div = document.createElement('div');
  div.className = 'info-item' + (cls ? ' ' + cls : '');
  div.setAttribute('role', 'listitem');
  const lbl = document.createElement('div');
  lbl.className = 'label';
  lbl.textContent = label;
  const val = document.createElement('div');
  val.className = 'value';
  val.textContent = value;
  div.appendChild(lbl);
  div.appendChild(val);
  return div;
}

/* ===== Render Info ===== */
function renderInfo() {
  const p = state.parsed;
  if (!p) { infoCard.hidden = true; return; }
  infoCard.hidden = false;

  while (infoGrid.firstChild) infoGrid.removeChild(infoGrid.firstChild);

  const { version, network, prefix } = p;
  const bits = totalBits(version);
  const total = addrCount(version, prefix);
  const totalNum = Number(total);
  const netAddr = network;
  const lastAddr = network | ((1n << BigInt(bits - prefix)) - 1n);

  infoGrid.appendChild(createInfoItem('CIDR', addrStr(version, netAddr) + '/' + prefix, 'highlight'));
  infoGrid.appendChild(createInfoItem('Version', 'IPv' + version));
  infoGrid.appendChild(createInfoItem('Prefix Length', '/'+prefix));
  infoGrid.appendChild(createInfoItem('Network Address', addrStr(version, netAddr), 'good'));

  if (version === 4) {
    infoGrid.appendChild(createInfoItem('Broadcast Address', addrStr(version, lastAddr), 'bad'));
  } else {
    infoGrid.appendChild(createInfoItem('Last Address', addrStr(version, lastAddr), 'bad'));
  }

  infoGrid.appendChild(createInfoItem('Total Addresses', totalNum.toLocaleString()));
  infoGrid.appendChild(createInfoItem('Host Bits', String(bits - prefix)));

  if (version === 4) {
    const res = azureReservedCount(version, prefix);
    const usable = totalNum - res;
    infoGrid.appendChild(createInfoItem('Usable Hosts', usable.toLocaleString(), 'good'));
    if (state.azure && res > 0) {
      infoGrid.appendChild(createInfoItem('Azure Reserved', res.toLocaleString(), 'warn'));
      infoGrid.appendChild(createInfoItem('First Usable', addrStr(version, netAddr + 4n), 'good'));
      infoGrid.appendChild(createInfoItem('Last Usable', addrStr(version, lastAddr - 1n), 'good'));
    }
    // Wildcard
    const wildcard = ((1n << BigInt(bits - prefix)) - 1n);
    infoGrid.appendChild(createInfoItem('Wildcard Mask', bigToIP(wildcard)));
    // Subnet mask
    const sm = mask4(prefix);
    infoGrid.appendChild(createInfoItem('Subnet Mask', bigToIP(sm)));
  } else {
    infoGrid.appendChild(createInfoItem('Usable Addresses', totalNum.toLocaleString(), 'good'));
  }

  renderVisualMap();
}

/* ===== Visual Map ===== */
function renderVisualMap() {
  while (visualMap.firstChild) visualMap.removeChild(visualMap.firstChild);
  const p = state.parsed;
  if (!p) return;

  const { version, network, prefix } = p;
  const bits = totalBits(version);
  const total = Number(addrCount(version, prefix));

  const bar = document.createElement('div');
  bar.className = 'visual-bar';
  bar.setAttribute('role', 'img');
  bar.setAttribute('aria-label', 'Address space visualization');

  if (version === 4 && state.azure) {
    const res = azureReservedCount(version, prefix);
    if (total > res) {
      const usable = total - res;
      // Show first 4 reserved
      if (total >= 4) {
        const seg1 = document.createElement('div');
        seg1.className = 'seg seg-reserved';
        seg1.style.flex = '4';
        seg1.textContent = total >= 20 ? 'Reserved (4)' : '';
        seg1.title = 'Azure reserved: first 4 addresses';
        bar.appendChild(seg1);
      }
      const seg2 = document.createElement('div');
      seg2.className = 'seg seg-usable';
      seg2.style.flex = String(usable);
      seg2.textContent = total >= 20 ? 'Usable (' + usable.toLocaleString() + ')' : '';
      seg2.title = 'Usable addresses: ' + usable.toLocaleString();
      bar.appendChild(seg2);
      // Last 1 reserved
      const seg3 = document.createElement('div');
      seg3.className = 'seg seg-reserved';
      seg3.style.flex = '1';
      seg3.textContent = total >= 20 ? 'R' : '';
      seg3.title = 'Azure reserved: last address (broadcast)';
      bar.appendChild(seg3);
    } else {
      const seg = document.createElement('div');
      seg.className = 'seg seg-reserved';
      seg.style.flex = '1';
      seg.textContent = 'All reserved';
      bar.appendChild(seg);
    }
  } else {
    const seg = document.createElement('div');
    seg.className = 'seg seg-usable';
    seg.style.flex = '1';
    seg.textContent = total <= 256 ? total.toLocaleString() + ' addresses' : '';
    bar.appendChild(seg);
  }

  visualMap.appendChild(bar);

  // Legend
  const legend = document.createElement('div');
  legend.className = 'visual-legend';
  if (version === 4 && state.azure) {
    legend.appendChild(createLegendItem('Reserved', 'seg-reserved'));
    legend.appendChild(createLegendItem('Usable', 'seg-usable'));
  } else {
    legend.appendChild(createLegendItem('Available', 'seg-usable'));
  }
  visualMap.appendChild(legend);
}

function createLegendItem(text, cls) {
  const item = document.createElement('span');
  item.className = 'legend-item';
  const swatch = document.createElement('span');
  swatch.className = 'legend-swatch ' + cls;
  item.appendChild(swatch);
  item.appendChild(document.createTextNode(text));
  return item;
}

/* ===== Split ===== */
function doSplit() {
  const p = state.parsed;
  if (!p) return;
  const bits = totalBits(p.version);
  const np = parseInt(splitPrefix.value, 10);
  if (isNaN(np) || np < 0 || np > bits) {
    splitError.textContent = 'Enter a valid prefix length (0-' + bits + ')';
    return;
  }
  if (np < p.prefix) {
    splitError.textContent = 'New prefix must be >= current prefix (/' + p.prefix + ')';
    return;
  }
  splitError.textContent = '';

  const count = 1 << (np - p.prefix);
  if (count > 4096) {
    splitError.textContent = 'Too many blocks (' + count.toLocaleString() + '). Max 4096.';
    return;
  }

  const blockSize = addrCount(p.version, np);
  state.splitBlocks = [];
  for (let i = 0; i < count; i++) {
    const addr = p.network + BigInt(i) * blockSize;
    state.splitBlocks.push(addrStr(p.version, addr) + '/' + np);
  }

  renderSplitBlocks();
  encodeState();
}

function renderSplitBlocks() {
  while (splitGrid.firstChild) splitGrid.removeChild(splitGrid.firstChild);
  while (splitVisual.firstChild) splitVisual.removeChild(splitVisual.firstChild);

  const blocks = state.splitBlocks;
  if (blocks.length === 0) {
    splitCard.hidden = true;
    return;
  }
  splitCard.hidden = false;

  // Visual bar
  const maxVisual = Math.min(blocks.length, 64);
  for (let i = 0; i < maxVisual; i++) {
    const d = document.createElement('div');
    d.className = 'sv-block';
    d.setAttribute('role', 'button');
    d.setAttribute('tabindex', '0');
    d.setAttribute('aria-label', 'Block ' + (i + 1) + ': ' + blocks[i]);
    d.title = blocks[i];
    d.addEventListener('click', () => mergeBlock(i));
    d.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); mergeBlock(i); } });
    splitVisual.appendChild(d);
  }

  // Grid
  const showMax = Math.min(blocks.length, 256);
  for (let i = 0; i < showMax; i++) {
    const d = document.createElement('div');
    d.className = 'split-block';
    d.setAttribute('role', 'listitem');
    d.setAttribute('tabindex', '0');
    d.setAttribute('aria-label', 'Subnet ' + blocks[i] + '. Click to merge with sibling.');

    const addrDiv = document.createElement('div');
    addrDiv.className = 'block-addr';
    addrDiv.textContent = blocks[i];
    d.appendChild(addrDiv);

    const p = state.parsed;
    if (p) {
      const parsed = parseCIDR(blocks[i]);
      if (parsed) {
        const total = Number(addrCount(parsed.version, parsed.prefix));
        const lbl = document.createElement('div');
        lbl.className = 'block-label';
        lbl.textContent = total.toLocaleString() + ' addresses';
        d.appendChild(lbl);
      }
    }

    const mergeSpan = document.createElement('span');
    mergeSpan.className = 'block-merge';
    mergeSpan.textContent = '↩ merge';
    d.appendChild(mergeSpan);

    d.addEventListener('click', () => mergeBlock(i));
    d.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); mergeBlock(i); } });
    splitGrid.appendChild(d);
  }

  if (blocks.length > 256) {
    const more = document.createElement('div');
    more.className = 'split-block';
    more.style.borderStyle = 'dashed';
    more.textContent = '+ ' + (blocks.length - 256).toLocaleString() + ' more…';
    splitGrid.appendChild(more);
  }
}

function mergeBlock(index) {
  const blocks = state.splitBlocks;
  if (blocks.length < 2) {
    // Can't merge, go back to parent
    const p = state.parsed;
    if (p) {
      const parsed = parseCIDR(blocks[0]);
      if (parsed && parsed.prefix > p.prefix) {
        state.splitBlocks = [];
        splitPrefix.value = '';
        renderSplitBlocks();
        encodeState();
        return;
      }
    }
    return;
  }

  // Find pair: merge blocks[index] with its sibling
  let pairIndex;
  if (index % 2 === 0) pairIndex = index + 1;
  else pairIndex = index - 1;

  if (pairIndex >= blocks.length) pairIndex = index - 1;
  if (pairIndex < 0) pairIndex = index + 1;
  if (pairIndex >= blocks.length) return;

  const a = parseCIDR(blocks[index]);
  const b = parseCIDR(blocks[blocks.length - 1 - index]);
  if (!a || !b) return;

  // Merge: replace the pair with the parent block
  const parentPrefix = a.prefix - 1;
  if (parentPrefix < 0) return;

  const newBlocks = [];
  for (let i = 0; i < blocks.length; i++) {
    if (i === index || i === pairIndex) {
      if (i === Math.min(index, pairIndex)) {
        const parentParsed = parseCIDR(blocks[Math.min(index, pairIndex)]);
        if (parentParsed) {
          const parentAddr = parentParsed.network & maskForPrefix(parentParsed.version, parentPrefix);
          newBlocks.push(addrStr(parentParsed.version, parentAddr) + '/' + parentPrefix);
        }
      }
      continue;
    }
    newBlocks.push(blocks[i]);
  }

  state.splitBlocks = newBlocks;
  renderSplitBlocks();
  encodeState();
}

function doMerge() {
  const blocks = state.splitBlocks;
  if (blocks.length < 2) {
    splitError.textContent = 'Need at least 2 blocks to merge.';
    return;
  }
  splitError.textContent = '';

  // Merge all pairs
  const newBlocks = [];
  for (let i = 0; i < blocks.length; i += 2) {
    if (i + 1 < blocks.length) {
      const a = parseCIDR(blocks[i]);
      const b = parseCIDR(blocks[i + 1]);
      if (a && b && a.version === b.version && a.prefix === b.prefix) {
        const parentPrefix = a.prefix - 1;
        if (parentPrefix >= 0) {
          const parentAddr = a.network & maskForPrefix(a.version, parentPrefix);
          newBlocks.push(addrStr(a.version, parentAddr) + '/' + parentPrefix);
          continue;
        }
      }
      newBlocks.push(blocks[i]);
      newBlocks.push(blocks[i + 1]);
    } else {
      newBlocks.push(blocks[i]);
    }
  }

  state.splitBlocks = newBlocks;
  renderSplitBlocks();
  encodeState();
}

/* ===== Calculate ===== */
function calculate() {
  const raw = cidrInput.value.trim();
  state.cidr = raw;
  state.azure = azureToggle.checked;

  const parsed = parseCIDR(raw);
  if (!parsed) {
    state.parsed = null;
    state.splitBlocks = [];
    cidrInput.classList.toggle('invalid', raw.length > 0);
    cidrError.textContent = raw.length > 0 ? 'Invalid CIDR notation.' : '';
    infoCard.hidden = true;
    splitCard.hidden = true;
    shareCard.hidden = true;
    if (raw.length > 0) {
      history.replaceState(null, '', location.pathname + location.search);
    }
    return;
  }

  cidrInput.classList.remove('invalid');
  cidrError.textContent = '';
  state.parsed = parsed;
  state.splitBlocks = [];
  splitPrefix.value = '';
  splitError.textContent = '';

  renderInfo();
  splitCard.hidden = false;
  renderSplitBlocks();
  encodeState();
}

/* ===== Event Listeners ===== */
$('btn-calculate').addEventListener('click', calculate);
cidrInput.addEventListener('keydown', e => { if (e.key === 'Enter') calculate(); });
cidrInput.addEventListener('input', () => { cidrInput.classList.remove('invalid'); cidrError.textContent = ''; });

azureToggle.addEventListener('change', () => {
  state.azure = azureToggle.checked;
  if (state.parsed) { renderInfo(); encodeState(); }
});

$('btn-split').addEventListener('click', doSplit);
splitPrefix.addEventListener('keydown', e => { if (e.key === 'Enter') doSplit(); });
$('btn-merge').addEventListener('click', doMerge);

$('btn-copy').addEventListener('click', () => {
  const url = shareUrl.value;
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(url).then(() => showToast('Copied!')).catch(() => fallbackCopy());
  } else {
    fallbackCopy();
  }
});

function fallbackCopy() {
  shareUrl.select();
  try {
    document.execCommand('copy');
    showToast('Copied!');
  } catch {
    showToast('Press Ctrl+C to copy');
  }
}

// Presets
document.querySelectorAll('[data-cidr]').forEach(btn => {
  btn.addEventListener('click', () => {
    cidrInput.value = btn.getAttribute('data-cidr');
    calculate();
  });
});

// Hash change
window.addEventListener('hashchange', decodeState);

// Init
decodeState();
