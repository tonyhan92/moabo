// Visitor's own watchlist, kept only in this browser (localStorage). No prices are fetched:
// each ticker links out to 네이버 증권, Yahoo Finance and TradingView.
(() => {
  // TradingView ticker tape, themed to match the page (its embed reads config from the script body).
  const tv = document.querySelector(".tv-tape");
  if (tv) {
    const cfg = JSON.parse(tv.dataset.config);
    cfg.colorTheme = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
    const s = Object.assign(document.createElement("script"), { src: "https://s3.tradingview.com/external-embedding/embed-widget-ticker-tape.js", async: true });
    s.textContent = JSON.stringify(cfg);
    tv.append(s);
  }
  const KEY = "moabo.watch.v1";  // shared by the Korean and English pages
  const tbody = document.getElementById("watch-list");
  const form = document.getElementById("watch-add");
  const reset = document.getElementById("watch-reset");
  if (!tbody || !form || !reset) return;
  const [L1, L2, L3] = JSON.parse(document.getElementById("watch").dataset.links);
  const en = document.documentElement.lang === "en";
  const valid = s => s && /^\d{6}$/.test(s.code) && (s.mkt === "KS" || s.mkt === "KQ") && typeof s.name === "string";
  const defaults = [...tbody.rows].map(r => ({ code: r.querySelector("small").textContent, name: r.cells[0].firstChild.textContent, mkt: "KS" }));
  const load = () => {
    try { const v = JSON.parse(localStorage.getItem(KEY)); return Array.isArray(v) ? v.filter(valid) : null; } catch { return null; }
  };
  const save = list => { try { localStorage.setItem(KEY, JSON.stringify(list)); } catch { /* private mode: list lasts this visit */ } };
  const link = (href, text) => Object.assign(document.createElement("a"), { href, textContent: text, rel: "noopener nofollow", target: "_blank" });

  let list = load() || defaults.slice();
  function render() {
    tbody.replaceChildren(...list.map((s, i) => {
      const tr = document.createElement("tr"), name = document.createElement("td"), links = document.createElement("td");
      name.textContent = s.name || s.code;
      name.append(Object.assign(document.createElement("small"), { textContent: s.code }));
      links.className = "links";
      const del = Object.assign(document.createElement("button"), { type: "button", className: "del", textContent: en ? "Remove" : "빼기" });
      del.setAttribute("aria-label", en ? "Remove " + (s.name || s.code) : (s.name || s.code) + " 목록에서 빼기");
      del.onclick = () => { list.splice(i, 1); save(list); render(); };
      links.append(link("https://finance.naver.com/item/main.naver?code=" + s.code, L1),
        link("https://finance.yahoo.com/quote/" + s.code + "." + s.mkt, L2),
        link((document.documentElement.lang === "en" ? "https://www.tradingview.com" : "https://kr.tradingview.com") + "/symbols/KRX-" + s.code + "/", L3), del);
      tr.append(name, links);
      return tr;
    }));
  }
  form.addEventListener("submit", ev => {
    ev.preventDefault();
    const f = new FormData(form);
    const s = { code: String(f.get("code")).trim(), name: String(f.get("name")).trim().slice(0, 20), mkt: String(f.get("mkt")) };
    if (!valid(s) || list.some(x => x.code === s.code)) return;
    list.push(s); save(list); render(); form.reset();
  });
  reset.onclick = () => { list = defaults.slice(); try { localStorage.removeItem(KEY); } catch { /* ignore */ } render(); };
  form.hidden = reset.hidden = false;
  render();
})();
