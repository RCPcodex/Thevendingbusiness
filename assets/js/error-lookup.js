/* Vending error and status code lookup. Runs fully in the browser on the inline JSON in #ec-data. */
(function () {
  var dataEl = document.getElementById("ec-data");
  if (!dataEl) return;
  var D = JSON.parse(dataEl.textContent);
  var brandSel = document.getElementById("ec-brand");
  var famSel = document.getElementById("ec-family");
  var input = document.getElementById("ec-code");
  var list = document.getElementById("ec-list");
  var form = document.getElementById("ec-form");
  var results = document.getElementById("ec-results");
  var chips = document.getElementById("ec-chips");
  var libHref = (document.querySelector('a[href$="guides/manufacturer-manual-library/"]') || {}).href || "../../guides/manufacturer-manual-library/";

  var brandById = {}, famById = {}, famBrand = {};
  D.brands.forEach(function (b) {
    brandById[b.id] = b;
    b.families.forEach(function (f) { famById[f.id] = f; famBrand[f.id] = b; });
  });

  function norm(s) { return String(s).toLowerCase().replace(/[\s\-_.]+/g, ""); }
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]; }); }
  function rxEsc(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }

  // Codes containing XX / # / [Number] / "n" placeholders match any number typed there.
  D.codes.forEach(function (c) {
    var rx = null;
    if (c.match) { rx = new RegExp(c.match, "i"); }
    else if (/XX|xx|XY|#|\[Number\]/.test(c.code)) {
      var src = rxEsc(c.code)
        .replace(/\\\[Number\\\]|#/g, "\\d+")
        .replace(/XX|xx/g, "\\d{1,2}")
        .replace(/XY/g, "[0-9a-z]{1,3}")
        .replace(/[ \-]/g, "[ \\-]?");
      rx = new RegExp("^" + src + "$", "i");
    }
    c._rx = rx;
    c._n = norm(c.code);
  });

  D.brands.forEach(function (b) {
    var o = document.createElement("option"); o.value = b.id; o.textContent = b.name; brandSel.appendChild(o);
  });

  function scope() {
    var b = brandSel.value, f = famSel.value;
    return D.codes.filter(function (c) { return (!b || c.brand === b) && (!f || c.family === f); });
  }
  function scopeLabel() {
    if (famSel.value) return brandById[brandSel.value].name + ", " + famById[famSel.value].name;
    if (brandSel.value) return brandById[brandSel.value].name;
    return "all brands";
  }
  function typeLabel(t) { return t === "mode" ? "Menu / mode" : t === "status" ? "Status or message" : "Error code"; }

  function setFamilies() {
    famSel.innerHTML = "";
    var b = brandById[brandSel.value];
    if (!b) {
      famSel.disabled = true;
      famSel.innerHTML = '<option value="">Pick a brand first</option>';
    } else {
      famSel.disabled = false;
      var all = document.createElement("option"); all.value = ""; all.textContent = "All " + b.name + " families"; famSel.appendChild(all);
      b.families.forEach(function (f) { var o = document.createElement("option"); o.value = f.id; o.textContent = f.name; famSel.appendChild(o); });
    }
    renderChips(); closeList(); results.innerHTML = "";
  }

  function renderChips() {
    chips.innerHTML = "";
    if (!brandSel.value) return;
    var seen = {}, items = scope().filter(function (c) {
      if (seen[c.code]) return false; seen[c.code] = 1; return c.type !== "mode" || true;
    });
    var h = document.createElement("span"); h.className = "ec-chips-h";
    h.textContent = "Or tap one of the " + items.length + " codes listed for " + scopeLabel() + ":";
    chips.appendChild(h);
    items.slice(0, 80).forEach(function (c) {
      var b = document.createElement("button"); b.type = "button"; b.textContent = c.code;
      b.addEventListener("click", function () { input.value = c.code; run(); });
      chips.appendChild(b);
    });
    if (items.length > 80) { var m = document.createElement("span"); m.className = "ec-chips-h"; m.textContent = "…and more. Type to search them all, or open the full list below."; chips.appendChild(m); }
  }

  // ---- search
  function search(q) {
    var n = norm(q), pool = scope(), exact = [], starts = [], contains = [], words = [];
    if (!n) return { exact: [], similar: [] };
    pool.forEach(function (c) {
      if (c._n === n || (c._rx && c._rx.test(q.trim()))) { exact.push(c); return; }
      if (c._n.indexOf(n) === 0) starts.push(c);
      else if (n.length >= 2 && c._n.indexOf(n) > -1) contains.push(c);
      else if (q.trim().length >= 3 && (c.meaning + " " + (c.group || "")).toLowerCase().indexOf(q.trim().toLowerCase()) > -1) words.push(c);
    });
    return { exact: exact, similar: starts.concat(contains, words) };
  }

  function card(c) {
    var s = D.sources[c.source], fam = famById[c.family], b = brandById[c.brand];
    var h = '<article class="ec-result"><header><span class="ec-codebig">' + esc(c.code) + '</span>' +
      '<span class="ec-badge ' + esc(c.type) + '">' + typeLabel(c.type) + '</span>' +
      '<span class="ec-where">' + esc(b.name) + ' · ' + esc(fam.name) + (c.group ? ' · ' + esc(c.group) : '') + '</span></header>';
    h += '<h3>What it means</h3><p>' + esc(c.meaning) + '</p>';
    if (c.cause) h += '<h3>Likely cause</h3><p>' + esc(c.cause) + '</p>';
    if (c.fix && c.fix.length) {
      h += '<h3>' + (c.type === "mode" ? 'How to use it' : 'What to do') + '</h3><ol>' + c.fix.map(function (x) { return '<li>' + esc(x) + '</li>'; }).join("") + '</ol>';
    } else if (c.type === "error") {
      h += '<h3>What to do</h3><p>The source does not give repair steps for this code. Open the manual below, and check what the connected device (changer, validator, card reader, motor) says on its own.</p>';
    }
    if (c.clears) h += '<h3>How it clears</h3><p>' + esc(c.clears) + '</p>';
    if (c.safety) h += '<p class="ec-warn"><strong>Safety:</strong> ' + esc(c.safety) + '</p>';
    if (c.note) h += '<p>' + esc(c.note) + '</p>';
    var kind = s.type === "manufacturer" ? "maker's own document" : s.type === "archive" ? "Internet Archive copy" : s.type === "third-party" ? "third-party copy" : "distributor-hosted copy of the maker's manual";
    h += '<p class="ec-cite">Source: <a href="' + esc(s.url) + '" rel="noopener">' + esc(s.title) + '</a>, ' + esc(s.publisher) + ' (' + kind + '), ' + esc(c.ref) + '. Checked ' + esc(s.accessed) + '.</p></article>';
    return h;
  }

  function brandNames(arr) {
    var seen = {}, out = [];
    arr.forEach(function (c) { var n = brandById[c.brand].name; if (!seen[n]) { seen[n] = 1; out.push(n); } });
    return out;
  }

  function run() {
    var q = input.value.trim();
    closeList();
    if (!q) { results.innerHTML = '<p class="ec-none">Type a code first, such as IC or OPT, or tap one of the codes above.</p>'; return; }
    var r = search(q), h = "";
    if (r.exact.length) {
      var bn = brandNames(r.exact);
      h += '<p><strong>' + r.exact.length + ' match' + (r.exact.length > 1 ? 'es' : '') + '</strong> for “' + esc(q) + '” in ' + esc(scopeLabel()) +
        (r.exact.length > 1 ? '. The same letters can mean different things on different boards, so use the one for your machine: ' + esc(bn.join(", ")) + '.' : '.') + '</p>';
      h += r.exact.map(card).join("");
    } else {
      h += '<div class="ec-none"><h3>No exact match for “' + esc(q) + '” in ' + esc(scopeLabel()) + '</h3>' +
        '<p>That does not mean the code is wrong. This lookup only lists codes we could read in a published manual or help page, and it is not complete. Next steps:</p><ol>' +
        '<li>Write down the exact model, serial number and controller or software version from the label inside the door.</li>' +
        '<li>Find that model’s service manual in the <a href="' + esc(libHref) + '">manufacturer manual library</a> and search the PDF for the code.</li>' +
        '<li>Try “All brands” above. A coin changer, bill validator or card reader code can be shown by the machine’s own board.</li>' +
        '<li>Still stuck? Contact the maker’s support line with the model, serial and code.</li></ol></div>';
    }
    if (r.similar.length) {
      h += '<div class="ec-more"><h3>' + (r.exact.length ? 'Other entries that look related' : 'Closest entries') + '</h3>' + r.similar.slice(0, 6).map(card).join("") + '</div>';
    }
    results.innerHTML = h;
    results.scrollIntoView && results.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  // ---- typeahead
  var active = -1, shown = [];
  function closeList() { list.hidden = true; list.innerHTML = ""; input.setAttribute("aria-expanded", "false"); input.removeAttribute("aria-activedescendant"); active = -1; shown = []; }
  function openList() {
    var q = input.value.trim(), n = norm(q);
    if (!n) { closeList(); return; }
    var seen = {}, starts = [], contains = [];
    scope().forEach(function (c) {
      if (seen[c.brand + c.code]) return;
      if (c._n.indexOf(n) === 0) { seen[c.brand + c.code] = 1; starts.push(c); }
      else if (n.length >= 2 && c._n.indexOf(n) > -1) { seen[c.brand + c.code] = 1; contains.push(c); }
    });
    // collapse identical codes across families of one brand to a single suggestion
    var uniq = {}, items = [];
    starts.concat(contains).forEach(function (c) { var k = norm(c.code); if (!uniq[k]) { uniq[k] = { c: c, brands: [] }; items.push(uniq[k]); } var bn = brandById[c.brand].name; if (uniq[k].brands.indexOf(bn) < 0) uniq[k].brands.push(bn); });
    shown = items.slice(0, 8);
    if (!shown.length) { closeList(); return; }
    list.innerHTML = shown.map(function (it, i) {
      return '<li role="option" id="ec-opt-' + i + '" data-i="' + i + '"><b>' + esc(it.c.code) + '</b><span>' + esc(it.brands.join(", ")) + ': ' + esc(it.c.meaning.length > 70 ? it.c.meaning.slice(0, 68) + "…" : it.c.meaning) + '</span></li>';
    }).join("");
    list.hidden = false; input.setAttribute("aria-expanded", "true"); active = -1;
  }
  function pick(i) { if (shown[i]) { input.value = shown[i].c.code; closeList(); run(); } }
  function highlight(i) {
    var lis = list.querySelectorAll("li");
    lis.forEach(function (li, k) { li.setAttribute("aria-selected", k === i ? "true" : "false"); });
    if (i >= 0) input.setAttribute("aria-activedescendant", "ec-opt-" + i); else input.removeAttribute("aria-activedescendant");
    active = i;
  }
  input.addEventListener("input", openList);
  input.addEventListener("keydown", function (e) {
    if (e.key === "ArrowDown" && shown.length) { e.preventDefault(); highlight((active + 1) % shown.length); }
    else if (e.key === "ArrowUp" && shown.length) { e.preventDefault(); highlight((active - 1 + shown.length) % shown.length); }
    else if (e.key === "Enter" && active >= 0) { e.preventDefault(); pick(active); }
    else if (e.key === "Escape") { closeList(); }
  });
  list.addEventListener("mousedown", function (e) { var li = e.target.closest("li"); if (li) { e.preventDefault(); pick(parseInt(li.getAttribute("data-i"), 10)); } });
  document.addEventListener("click", function (e) { if (!e.target.closest(".ec-combo")) closeList(); });
  brandSel.addEventListener("change", setFamilies);
  famSel.addEventListener("change", function () { renderChips(); closeList(); if (input.value.trim()) run(); });
  form.addEventListener("submit", function (e) { e.preventDefault(); run(); });

  // Deep link: ?code=IC&brand=royal
  try {
    var qs = new URLSearchParams(location.search);
    if (qs.get("brand") && brandById[qs.get("brand")]) { brandSel.value = qs.get("brand"); setFamilies(); }
    if (qs.get("code")) { input.value = qs.get("code"); run(); }
  } catch (err) {}
})();
