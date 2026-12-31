// The Data page's catalogue search.
//
// Asks /data/search.json (sitegen/app.py) for each page of results, with the same
// words the page's own address uses. Counts for any combination of filters come
// from the build (`facets`), so the filters show exact counts without asking.
// The filters and sort buttons are in the results table's header and belong
// to the search form through their `form` attribute.
// Without JavaScript the page shows the first 25 analyses by sample size.
(() => {
  const root = document.getElementById("search");
  const cfgEl = document.getElementById("search-config");
  if (!root || !cfgEl) return;
  const C = JSON.parse(cfgEl.textContent);
  const form = root.querySelector("[data-form]");
  const status = root.querySelector("[data-status]");
  const rowsEl = root.querySelector("[data-rows]");
  const pager = root.querySelector("[data-pager]");
  const clearBtn = root.querySelector("[data-clear]");
  const relevanceBtn = root.querySelector("[data-relevance]");
  const sortBtns = root.querySelectorAll("[data-sort]");
  const PAGE = C.perPage;
  const SORT_TEXT = { relevance: "best match first", size: "largest sample size first", name: "by name" };
  const SORT_ARIA = { name: "ascending", size: "descending" };
  // The table's filter columns, left to right, as templates/data.html writes them.
  const FILTER_COLS = ["store", "ancestry", "trait", "outcome", "tissue"];
  const nf = n => Number(n).toLocaleString("en-GB");
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const plural = (n, one, many) => `${nf(n)} ${n === 1 ? one : many}`;

  // ---- what the visitor asked for, kept in the address so it can be shared
  function readState() {
    const p = new URLSearchParams(location.search);
    const s = { q: (p.get("q") || "").trim(), f: {}, sort: p.get("sort") || "", page: Math.max(1, parseInt(p.get("page"), 10) || 1) };
    for (const d of C.dims) {
      const v = p.get(d.key);
      if (v !== null && d.values.some(x => x.v === v)) s.f[d.key] = v;
    }
    if (!(s.sort in SORT_TEXT) || (s.sort === "relevance" && !s.q)) s.sort = s.q ? "relevance" : "size";
    return s;
  }
  function toQuery(s) {
    const p = new URLSearchParams();
    if (s.q) p.set("q", s.q);
    for (const d of C.dims) if (s.f[d.key] !== undefined) p.set(d.key, s.f[d.key]);
    if (s.sort !== (s.q ? "relevance" : "size")) p.set("sort", s.sort);
    if (s.page > 1) p.set("page", s.page);
    const qs = p.toString();
    return qs ? "?" + qs : "";
  }
  const toUrl = s => location.pathname + toQuery(s);
  const isDefault = s => !s.q && !Object.keys(s.f).length && s.sort === "size" && s.page === 1;

  // ---- counts from the build, for any combination of filters
  function count(f, except) {
    let n = 0;
    for (const row of C.facets) {
      if (C.dims.every((d, i) => d.key === except || f[d.key] === undefined || row[i] === f[d.key])) n += row[row.length - 1];
    }
    return n;
  }
  function optionCounts(f, key) {
    const i = C.dims.findIndex(d => d.key === key), out = {};
    for (const row of C.facets) {
      if (C.dims.every((d, j) => d.key === key || f[d.key] === undefined || row[j] === f[d.key])) out[row[i]] = (out[row[i]] || 0) + row[row.length - 1];
    }
    return out;
  }

  // ---- asking the server
  let asking = null;
  async function ask(s) {
    asking?.abort();  // only the latest request matters
    asking = new AbortController();
    const r = await fetch("/data/search.json" + toQuery(s), { signal: asking.signal });
    if (r.ok) return r.json();
    const { error } = await r.json().catch(() => ({}));
    throw new Error(error || "The search isn't available right now");
  }

  // ---- showing the results
  // A coded value's label, as sitegen/fmt.py's label() writes it.
  const label = (kind, code) => {
    if (!code) return "";
    const s = String(code).replace(/_/g, " ");
    return C.labels[kind][code] || s.charAt(0).toUpperCase() + s.slice(1).toLowerCase();
  };
  const CELLS = {
    store: r => {
      const st = C.stores[r.store_id] || { short: r.store_id, colour: "sand" };
      return `<td class="st"><span class="bean" style="background:var(--${esc(st.colour)})" aria-hidden="true"></span>${esc(st.short)}</td>`;
    },
    ancestry: r => `<td class="anc-c">${esc(C.ancestry[r.ancestry_category ?? "unassigned"] || r.ancestry_category)}</td>`,
    trait: r => `<td class="tr">${esc(label("trait_class", r.trait_class))}</td>`,
    outcome: r => `<td class="out">${esc(label("outcome_type", r.outcome_type))}</td>`,
    tissue: r => `<td class="ti">${esc(label("tissue", r.tissue))}</td>`,
  };
  function rowHtml(r) {
    const aid = r.analysis_id;
    return `<tr><td class="an"><a href="/data/analyses/${esc(r.store_id)}/${esc(aid)}/">${esc(r.analysis_label || aid)}</a> <code>${esc(aid)}</code></td>`
      + FILTER_COLS.map(k => CELLS[k](r)).join("")
      + `<td class="num">${r.sample_size ? nf(r.sample_size) : ""}</td></tr>`;
  }
  function describe(s, total, shown) {
    const from = (s.page - 1) * PAGE + 1, to = from + shown - 1;
    const what = s.q ? ` matching “${esc(s.q)}”` : "";
    if (total === 0 || (shown === 0 && s.page === 1)) return `No analyses${what || " match these filters"}.`;
    if (shown === 0) return `No more analyses${what}.`;
    const range = total <= PAGE && s.page === 1 ? "" : `${nf(from)}–${nf(to)} of `;
    const cut = s.q && total > C.maxDepth ? ` You can page through the first ${nf(C.maxDepth)}; add a word or filter to narrow it.` : "";
    return `${range}${nf(total)} ${total === 1 ? "analysis" : "analyses"}${what}, ${SORT_TEXT[s.sort]}.${cut}`;
  }

  // ---- keeping the form in step with the request
  function syncForm(s) {
    if (document.activeElement !== form.elements.q) form.elements.q.value = s.q;  // never rewrite what's being typed
    for (const d of C.dims) {
      const sel = form.elements[d.key], counts = optionCounts(s.f, d.key);
      sel.value = s.f[d.key] ?? "";
      sel.classList.toggle("on", sel.value !== "");
      for (const opt of sel.options) {
        if (!opt.value) continue;
        const v = d.values.find(x => x.v === opt.value), n = counts[opt.value] || 0;
        opt.textContent = `${v.label} (${nf(n)})`;
        opt.disabled = n === 0 && sel.value !== opt.value;
      }
    }
    for (const b of sortBtns) {
      const th = b.closest("th");
      if (b.dataset.sort === s.sort) th.setAttribute("aria-sort", SORT_ARIA[s.sort]);
      else th.removeAttribute("aria-sort");
    }
    relevanceBtn.hidden = !s.q || s.sort === "relevance";
    clearBtn.hidden = !s.q && !Object.keys(s.f).length;
  }

  // ---- running a request; only the latest one is shown
  let seq = 0, state = readState();
  async function run(s, { push = false, replace = false } = {}) {
    if (s.q && !/[\p{L}\p{N}]/u.test(s.q)) s = { ...s, q: "", sort: s.sort === "relevance" ? "size" : s.sort };  // nothing searchable typed
    state = s;
    const mine = ++seq;
    if (push) history.pushState(null, "", toUrl(s));
    else if (replace) history.replaceState(null, "", toUrl(s));
    syncForm(s);
    root.setAttribute("aria-busy", "true");
    status.textContent = "Searching…";
    try {
      const { rows, total } = await ask(s);
      if (mine === seq) show(s, rows, total);
    } catch (e) {
      if (mine !== seq) return;
      root.removeAttribute("aria-busy");
      status.textContent = `${e instanceof TypeError ? "The search couldn't be reached" : e.message}. You can also download the catalogue below.`;
    }
  }
  function show(s, rows, total) {
    root.removeAttribute("aria-busy");
    rowsEl.innerHTML = rows.map(rowHtml).join("");
    status.innerHTML = describe(s, total, rows.length);
    const pages = Math.max(1, Math.ceil((s.q ? Math.min(total, C.maxDepth) : total) / PAGE));
    pager.hidden = s.page === 1 && pages === 1;
    pager.querySelector("[data-prev]").disabled = s.page === 1;
    pager.querySelector("[data-next]").disabled = s.page >= pages;
    pager.querySelector("[data-page]").textContent = `Page ${nf(s.page)} of ${nf(pages)}`;
  }

  // ---- wiring up the controls
  // `sort` is the order the visitor just chose; without one, the order stays, except
  // that starting a search orders by best match.
  const fromForm = sort => {
    const s = { q: form.elements.q.value.trim(), f: {}, sort: sort ?? state.sort, page: 1 };
    for (const d of C.dims) if (form.elements[d.key].value) s.f[d.key] = form.elements[d.key].value;
    if (!sort && s.q && !state.q) s.sort = "relevance";
    if (!s.q && s.sort === "relevance") s.sort = "size";
    return s;
  };
  let typing = null;
  form.elements.q.addEventListener("input", () => {
    clearTimeout(typing);
    typing = setTimeout(() => run(fromForm(), { replace: true }), 350);
  });
  form.addEventListener("submit", e => { e.preventDefault(); clearTimeout(typing); run(fromForm(), { push: true }); });
  for (const d of C.dims) {
    form.elements[d.key].addEventListener("change", () => run(fromForm(), { push: true }));
  }
  for (const b of sortBtns) {
    b.addEventListener("click", () => { clearTimeout(typing); run(fromForm(b.dataset.sort), { push: true }); });
  }
  relevanceBtn.addEventListener("click", () => { clearTimeout(typing); run(fromForm("relevance"), { push: true }); });
  clearBtn.addEventListener("click", () => run({ q: "", f: {}, sort: "size", page: 1 }, { push: true }));
  const turn = step => {
    run({ ...state, page: state.page + step }, { push: true });
    root.scrollIntoView({ block: "start" });
  };
  pager.querySelector("[data-prev]").addEventListener("click", () => turn(-1));
  pager.querySelector("[data-next]").addEventListener("click", () => turn(1));
  // Switching the page's tabs changes only the #fragment, which fires popstate too; that needs no search.
  addEventListener("popstate", () => { const s = readState(); if (toUrl(s) !== toUrl(state)) run(s); });

  for (const el of form.elements) el.disabled = false;
  syncForm(state);
  if (isDefault(state)) {
    const total = count({});
    pager.hidden = total <= PAGE;
    pager.querySelector("[data-prev]").disabled = true;
    pager.querySelector("[data-page]").textContent = `Page 1 of ${nf(Math.ceil(total / PAGE))}`;
  } else {
    run(state);
  }
})();
