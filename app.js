/* SpecterTrace web app — by Analoggeek */
(() => {
  const $ = (id) => document.getElementById(id);
  const kindEl = $("kind"), targetEl = $("target"), scanBtn = $("scan");
  const resultsEl = $("results"), resultTitle = $("resultTitle"), resultMeta = $("resultMeta");
  const resultGrid = $("resultGrid"), resultTable = $("resultTable"), resultLinks = $("resultLinks");
  const toastEl = $("toast"), historyBox = $("historyBox"), historyRows = $("historyRows");
  const pdfBtn = $("pdfBtn");

  let last = null; // { kind, target, data }

  const SKIP = new Set(["results", "osint_links"]);

  function toast(message, ok = false) {
    toastEl.hidden = false;
    toastEl.textContent = message;
    toastEl.classList.toggle("ok", ok);
    clearTimeout(toastEl._t);
    toastEl._t = setTimeout(() => { toastEl.hidden = true; }, 5200);
  }

  function esc(value) {
    return String(value).replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[c]));
  }

  function flatten(obj, prefix = "") {
    const out = {};
    for (const [key, value] of Object.entries(obj)) {
      const name = prefix ? `${prefix} › ${key}` : key;
      if (value && typeof value === "object" && !Array.isArray(value)) {
        Object.assign(out, flatten(value, name));
      } else if (Array.isArray(value)) {
        if (value.every((v) => typeof v !== "object")) out[name] = value.join(", ");
      } else {
        out[name] = value;
      }
    }
    return out;
  }

  function render(kind, target, data) {
    last = { kind, target, data };
    resultsEl.hidden = false;
    historyBox.hidden = true;
    resultTitle.textContent = `${kind.toUpperCase()} LOOKUP — ${target}`;

    resultMeta.innerHTML = "";
    const metaBits = [kind, target, data.source, data.e164, data.domain].filter(Boolean);
    metaBits.forEach((bit) => {
      const chip = document.createElement("span");
      chip.textContent = bit;
      resultMeta.appendChild(chip);
    });

    // key/value grid
    resultGrid.innerHTML = "";
    const flat = flatten(data);
    for (const [key, value] of Object.entries(flat)) {
      if (SKIP.has(key)) continue;
      if (value === "" || value === null || value === undefined || value === "N/A") continue;
      const cell = document.createElement("div");
      cell.className = "kv";
      const isUrl = /^https?:\/\//.test(String(value));
      cell.innerHTML = `<div class="k">${esc(key)}</div>` +
        `<div class="v">${isUrl ? `<a href="${esc(value)}" target="_blank" rel="noopener">${esc(value)}</a>` : esc(value)}</div>`;
      resultGrid.appendChild(cell);
    }

    // platform table (username)
    const rows = Array.isArray(data.results) ? data.results : null;
    if (rows) {
      const found = rows.filter((r) => r.status === "found").length;
      resultTable.hidden = false;
      resultTable.innerHTML = `<h4 style="color:var(--violet);font-size:14px;margin-bottom:10px;">Platform scan — ${found}/${rows.length} found</h4>`;
      rows.forEach((row) => {
        const div = document.createElement("div");
        div.className = "site-row";
        const status = row.status || "error";
        div.innerHTML =
          `<span class="pillst ${esc(status)}">${esc(status)}</span>` +
          `<span class="site-name">${esc(row.site)}</span>` +
          `<a href="${esc(row.url)}" target="_blank" rel="noopener">${esc(row.url)}</a>`;
        resultTable.appendChild(div);
      });
    } else {
      resultTable.hidden = true;
      resultTable.innerHTML = "";
    }

    // OSINT links
    const links = Array.isArray(data.osint_links) ? data.osint_links : [];
    if (links.length) {
      resultLinks.hidden = false;
      resultLinks.innerHTML = "<h4>🔗 OSINT search links — pivot further</h4><div class='links-grid'></div>";
      const grid = resultLinks.querySelector(".links-grid");
      links.forEach((link) => {
        const a = document.createElement("a");
        a.href = link.url; a.textContent = link.label;
        a.target = "_blank"; a.rel = "noopener";
        grid.appendChild(a);
      });
    } else {
      resultLinks.hidden = true;
      resultLinks.innerHTML = "";
    }
  }

  async function scan() {
    if (location.protocol === "file:") {
      toast("Website chalane ke liye server zaroori hai: python3 SpecterTrace.py --serve");
      return;
    }
    const target = targetEl.value.trim();
    if (!target) { toast("Enter a target to search"); targetEl.focus(); return; }
    scanBtn.disabled = true;
    scanBtn.textContent = "Scanning…";
    try {
      const res = await fetch("/api/lookup", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ kind: kindEl.value, target }),
      });
      const body = await res.json();
      if (!body.ok) { toast(body.error || "Lookup failed"); return; }
      render(body.kind, target, body.data);
      toast(`Found: ${target}`, true);
    } catch (err) {
      toast(`Network error: ${err.message || err}`);
    } finally {
      scanBtn.disabled = false;
      scanBtn.textContent = "Deep scan";
    }
  }

  async function loadHistory() {
    try {
      const res = await fetch("/api/history?limit=20");
      const body = await res.json();
      historyBox.hidden = false;
      resultsEl.hidden = true;
      if (!body.rows || !body.rows.length) {
        historyRows.innerHTML = "<div class='history-row'><span class='sm'>No history yet — run some scans.</span></div>";
        return;
      }
      historyRows.innerHTML = body.rows.map((row) =>
        `<div class="history-row">` +
        `<span class="ts">${esc(row.ts)}</span>` +
        `<span class="kind">${esc(row.kind)}</span>` +
        `<span class="st ${esc(row.status)}">${esc(row.status)}</span>` +
        `<span class="tg">${esc(row.target)}</span>` +
        `<span class="sm">${esc(row.summary || "")}</span>` +
        `</div>`
      ).join("");
    } catch (err) {
      toast(`History failed: ${err.message || err}`);
    }
  }

  async function exportPdf() {
    if (!last) { toast("Run a scan first"); return; }
    pdfBtn.disabled = true;
    try {
      const res = await fetch("/api/pdf", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(last),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        toast(err.error || "PDF export failed");
        return;
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `spectertrace_${last.kind}_${last.target}.pdf`.replace(/[^\w.\-]+/g, "_");
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      toast("PDF downloaded", true);
    } catch (err) {
      toast(`PDF failed: ${err.message || err}`);
    } finally {
      pdfBtn.disabled = false;
    }
  }

  scanBtn.addEventListener("click", scan);
  targetEl.addEventListener("keydown", (e) => { if (e.key === "Enter") scan(); });
  $("historyBtn").addEventListener("click", loadHistory);
  $("historyClose").addEventListener("click", () => {
    historyBox.hidden = true;
    if (last) resultsEl.hidden = false;
  });
  pdfBtn.addEventListener("click", exportPdf);
})();
