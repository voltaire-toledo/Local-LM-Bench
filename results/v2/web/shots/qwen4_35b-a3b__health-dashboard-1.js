
(function(){
"use strict";

/* ── Data ────────────────────────────────────────── */
var DATA = [
  {"name":"atlas-api","status":"passing","coverage":92,"openIssues":3,"daysSinceCommit":2},
  {"name":"billing-worker","status":"failing","coverage":41,"openIssues":17,"daysSinceCommit":45},
  {"name":"cidr-tools","status":"passing","coverage":88,"openIssues":0,"daysSinceCommit":6},
  {"name":"docs-site","status":"warning","coverage":67,"openIssues":5,"daysSinceCommit":12},
  {"name":"edge-proxy","status":"passing","coverage":95,"openIssues":1,"daysSinceCommit":1},
  {"name":"fleet-agent","status":"failing","coverage":35,"openIssues":22,"daysSinceCommit":90},
  {"name":"gateway-api","status":"warning","coverage":71,"openIssues":8,"daysSinceCommit":20},
  {"name":"icon-forge","status":"passing","coverage":83,"openIssues":2,"daysSinceCommit":33},
  {"name":"job-runner","status":"passing","coverage":79,"openIssues":4,"daysSinceCommit":4},
  {"name":"keymap-kit","status":"warning","coverage":64,"openIssues":6,"daysSinceCommit":75},
  {"name":"log-shipper","status":"failing","coverage":48,"openIssues":11,"daysSinceCommit":61},
  {"name":"mail-sweeper","status":"passing","coverage":90,"openIssues":0,"daysSinceCommit":8}
];

var COLUMNS = [
  {key:"name",            label:"Repository",       type:"string"},
  {key:"status",          label:"Status",           type:"status"},
  {key:"coverage",        label:"Coverage",         type:"number"},
  {key:"openIssues",      label:"Open Issues",      type:"number"},
  {key:"daysSinceCommit", label:"Days Since Commit",type:"number"}
];

var sortState = {key:"name", dir:1};

/* ── Helpers ─────────────────────────────────────── */
function el(tag, attrs, children){
  var e = document.createElement(tag);
  if(attrs) Object.keys(attrs).forEach(function(k){
    if(k === "textContent"){ e.textContent = attrs[k]; }
    else if(k === "className"){ e.className = attrs[k]; }
    else if(k.indexOf("data-") === 0 || k === "role" || k === "aria-sort" || k === "aria-label" || k === "aria-live" || k === "type" || k === "placeholder" || k === "id" || k === "value" || k === "href"){
      e.setAttribute(k, attrs[k]);
    }
  });
  if(children){
    if(typeof children === "string"){ e.textContent = children; }
    else if(Array.isArray(children)){
      children.forEach(function(c){ if(c) e.appendChild(c); });
    }
  }
  return e;
}

function coverageColor(pct){
  if(pct >= 80) return "var(--pass)";
  if(pct >= 60) return "var(--warn)";
  return "var(--fail)";
}

function statusClass(s){
  if(s === "passing") return "passing";
  if(s === "warning") return "warning";
  return "failing";
}

/* ── Summary Cards ───────────────────────────────── */
function buildSummary(){
  var container = document.getElementById("summary-cards");
  var total = DATA.length;
  var passing = DATA.filter(function(d){return d.status==="passing"}).length;
  var warning = DATA.filter(function(d){return d.status==="warning"}).length;
  var failing = DATA.filter(function(d){return d.status==="failing"}).length;
  var avgCov = Math.round(DATA.reduce(function(s,d){return s+d.coverage},0)/total);
  var totalIssues = DATA.reduce(function(s,d){return s+d.openIssues},0);

  var cards = [
    {label:"Total Repos", value:total, cls:""},
    {label:"Passing", value:passing, cls:"pass"},
    {label:"Warning", value:warning, cls:"warn"},
    {label:"Failing", value:failing, cls:"fail"},
    {label:"Avg Coverage", value:avgCov+"%", cls: avgCov>=80?"pass":avgCov>=60?"warn":"fail"},
    {label:"Open Issues", value:totalIssues, cls: totalIssues>30?"fail":totalIssues>15?"warn":"pass"}
  ];

  cards.forEach(function(c){
    var card = el("div",{className:"card"});
    card.appendChild(el("span",{className:"card-label", textContent:c.label}));
    card.appendChild(el("span",{className:"card-value"+(c.cls?" "+c.cls:""), textContent:String(c.value)}));
    container.appendChild(card);
  });

  document.getElementById("last-updated").textContent =
    "Last refreshed: " + new Date().toLocaleString();
}

/* ── Donut Chart (SVG) ──────────────────────────── */
function buildDonut(){
  var wrap = document.getElementById("donut-wrap");
  var passing = DATA.filter(function(d){return d.status==="passing"}).length;
  var warning = DATA.filter(function(d){return d.status==="warning"}).length;
  var failing = DATA.filter(function(d){return d.status==="failing"}).length;
  var total = DATA.length;

  var slices = [
    {value:passing, color:"var(--pass)", label:"Passing"},
    {value:warning, color:"var(--warn)", label:"Warning"},
    {value:failing, color:"var(--fail)", label:"Failing"}
  ];

  var size = 120, cx = 60, cy = 60, r = 46, sw = 18;
  var circumference = 2 * Math.PI * r;
  var offset = 0;

  var ns = "http://www.w3.org/2000/svg";
  var svg = document.createElementNS(ns, "svg");
  svg.setAttribute("width", size);
  svg.setAttribute("height", size);
  svg.setAttribute("viewBox", "0 0 "+size+" "+size);
  svg.setAttribute("role","img");
  svg.setAttribute("aria-label","Donut chart showing status distribution");

  slices.forEach(function(s){
    if(s.value === 0) return;
    var pct = s.value / total;
    var dash = pct * circumference;
    var gap = circumference - dash;
    var circle = document.createElementNS(ns, "circle");
    circle.setAttribute("cx", cx);
    circle.setAttribute("cy", cy);
    circle.setAttribute("r", r);
    circle.setAttribute("fill","none");
    circle.setAttribute("stroke", s.color);
    circle.setAttribute("stroke-width", sw);
    circle.setAttribute("stroke-dasharray", dash + " " + gap);
    circle.setAttribute("stroke-dashoffset", String(-offset));
    circle.setAttribute("transform","rotate(-90 "+cx+" "+cy+")");
    svg.appendChild(circle);
    offset += dash;
  });

  // Center text
  var text = document.createElementNS(ns, "text");
  text.setAttribute("x", cx);
  text.setAttribute("y", cy);
  text.setAttribute("text-anchor","middle");
  text.setAttribute("dominant-baseline","central");
  text.setAttribute("fill","var(--text)");
  text.setAttribute("font-size","22");
  text.setAttribute("font-weight","700");
  text.setAttribute("font-family","var(--font)");
  text.textContent = String(total);
  svg.appendChild(text);

  wrap.appendChild(svg);

  // Legend
  var legend = el("div",{className:"donut-legend"});
  slices.forEach(function(s){
    var item = el("div",{className:"legend-item"});
    var dot = el("span",{className:"legend-dot"});
    dot.style.background = s.color;
    item.appendChild(dot);
    item.appendChild(document.createTextNode(s.label + " (" + s.value + ")"));
    legend.appendChild(item);
  });
  wrap.appendChild(legend);
}

/* ── Coverage Bar Chart ──────────────────────────── */
function buildCoverageChart(){
  var container = document.getElementById("coverage-chart");
  var sorted = DATA.slice().sort(function(a,b){return b.coverage - a.coverage});

  sorted.forEach(function(d){
    var row = el("div",{className:"bar-row"});
    row.appendChild(el("span",{className:"bar-label", textContent:d.name, title:d.name}));
    var track = el("div",{className:"bar-track"});
    var fill = el("div",{className:"bar-fill"});
    fill.style.width = d.coverage + "%";
    fill.style.background = coverageColor(d.coverage);
    track.appendChild(fill);
    row.appendChild(track);
    row.appendChild(el("span",{className:"bar-val", textContent:d.coverage+"%"}));
    container.appendChild(row);
  });
}

/* ── Table ───────────────────────────────────────── */
function buildTableHead(){
  var tr = document.getElementById("table-head");
  COLUMNS.forEach(function(col){
    var th = el("th",{
      "aria-label":"Sort by "+col.label,
      "role":"columnheader",
      "tabindex":"0"
    });
    th.dataset.key = col.key;
    th.appendChild(document.createTextNode(col.label));
    var arrow = el("span",{className:"sort-arrow", textContent:"▲", "aria-hidden":"true"});
    th.appendChild(arrow);

    th.addEventListener("click", function(){ handleSort(col.key); });
    th.addEventListener("keydown", function(e){
      if(e.key === "Enter" || e.key === " "){ e.preventDefault(); handleSort(col.key); }
    });
    tr.appendChild(th);
  });
}

function handleSort(key){
  if(sortState.key === key){ sortState.dir *= -1; }
  else { sortState.key = key; sortState.dir = 1; }
  updateSortIndicators();
  applyFilters();
}

function updateSortIndicators(){
  var ths = document.querySelectorAll("#table-head th");
  ths.forEach(function(th){
    var arrow = th.querySelector(".sort-arrow");
    if(th.dataset.key === sortState.key){
      th.setAttribute("aria-sort", sortState.dir === 1 ? "ascending" : "descending");
      arrow.textContent = sortState.dir === 1 ? "▲" : "▼";
    } else {
      th.removeAttribute("aria-sort");
      arrow.textContent = "▲";
    }
  });
}

function buildTableBody(){
  var tbody = document.getElementById("table-body");
  var sorted = sortData(DATA.slice(), sortState.key, sortState.dir);

  sorted.forEach(function(d){
    var tr = el("tr",{"data-testid":"repo-row"});
    tr.dataset.status = d.status;
    tr.dataset.name = d.name.toLowerCase();

    // Name
    var tdName = el("td");
    tdName.appendChild(el("strong",{textContent:d.name}));
    tr.appendChild(tdName);

    // Status
    var tdStatus = el("td");
    var badge = el("span",{className:"badge "+statusClass(d.status), textContent:d.status});
    tdStatus.appendChild(badge);
    tr.appendChild(tdStatus);

    // Coverage
    var tdCov = el("td");
    var covWrap = el("div",{className:"cov-cell"});
    var barTrack = el("div",{className:"cov-bar"});
    var barFill = el("div",{className:"cov-fill"});
    barFill.style.width = d.coverage + "%";
    barFill.style.background = coverageColor(d.coverage);
    barTrack.appendChild(barFill);
    covWrap.appendChild(barTrack);
    covWrap.appendChild(document.createTextNode(d.coverage + "%"));
    tdCov.appendChild(covWrap);
    tr.appendChild(tdCov);

    // Open Issues
    var tdIssues = el("td",{textContent:String(d.openIssues)});
    tr.appendChild(tdIssues);

    // Days Since Commit
    var tdDays = el("td",{textContent:String(d.daysSinceCommit)});
    tr.appendChild(tdDays);

    tbody.appendChild(tr);
  });
}

function sortData(arr, key, dir){
  return arr.sort(function(a,b){
    var va = a[key], vb = b[key];
    if(typeof va === "string"){
      return dir * va.localeCompare(vb);
    }
    return dir * (va - vb);
  });
}

/* ── Filtering ───────────────────────────────────── */
function applyFilters(){
  var query = document.getElementById("search").value.toLowerCase().trim();
  var statusVal = document.getElementById("status-filter").value;
  var rows = document.querySelectorAll('tr[data-testid="repo-row"]');
  var visible = 0;

  rows.forEach(function(row){
    var matchSearch = !query || row.dataset.name.indexOf(query) !== -1;
    var matchStatus = statusVal === "all" || row.dataset.status === statusVal;
    if(matchSearch && matchStatus){
      row.classList.remove("hidden");
      visible++;
    } else {
      row.classList.add("hidden");
    }
  });

  document.getElementById("result-count").textContent =
    visible + " of " + rows.length + " repositories";
  document.getElementById("empty-state").classList.toggle("visible", visible === 0);
}

/* ── Init ────────────────────────────────────────── */
function init(){
  buildSummary();
  buildDonut();
  buildCoverageChart();
  buildTableHead();
  buildTableBody();
  updateSortIndicators();
  applyFilters();

  document.getElementById("search").addEventListener("input", applyFilters);
  document.getElementById("status-filter").addEventListener("change", applyFilters);
}

if(document.readyState === "loading"){
  document.addEventListener("DOMContentLoaded", init);
} else {
  init();
}

})();
