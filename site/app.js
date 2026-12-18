(() => {
  const $ = (s, el = document) => el.querySelector(s);
  const STAT = { pts: ["Points", "pts"], reb: ["Rebounds", "reb"], ast: ["Assists", "ast"], threes: ["3-pointers", "3PM"], stl: ["Steals", "stl"], blk: ["Blocks", "blk"] };
  const state = { stat: "all", view: "bets", game: "all", minEdge: 0.05, verdict: "all", sample: true, thin: false, agree: false };
  const THIN = 250, MIN_GAMES = 10;
  const VERDICT = { favorable: "Good matchup", neutral: "Average", tough: "Tough matchup" };
  const POS = { G: "Guard", F: "Forward", C: "Center" };
  let data = null;

  const pct = (x) => (x == null ? "–" : `${Math.round(x * 100)}%`);
  const american = (q) => {
    if (!q || q <= 0 || q >= 1) return "–";
    const o = q >= 0.5 ? -100 * q / (1 - q) : 100 * (1 - q) / q;
    const r = Math.round(o);
    return r === 100 || r === -100 ? "+100" : `${o > 0 ? "+" : "−"}${Math.abs(r)}`;
  };
  // Price in cents plus the sportsbook-style (American) odds it equals, e.g. "52¢ (−110)".
  const cents = (x) => (x == null ? "–" : `${Math.round(x * 100)}¢ (${american(x)})`);
  const withOdds = (txt) => (txt || "").replace(/(\d+(?:\.\d+)?)¢/g, (m, c) => `${m} (${american(+c / 100)})`);
  const signed = (x) => `${x >= 0 ? "+" : "−"}${Math.abs(Math.round(x * 100))}%`;
  const timeFmt = new Intl.DateTimeFormat(undefined, { hour: "numeric", minute: "2-digit" });
  const dayFmt = new Intl.DateTimeFormat(undefined, { weekday: "short", month: "short", day: "numeric" });
  const parseTs = (s) => (s ? new Date(s.replace(" ", "T").replace(/\+00$/, "Z")) : null);
  const gameKey = (p) => [p.team, p.opp].sort().join("-");

  const warnIcon = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 2.5 14 13H2L8 2.5Z"/><path d="M8 6.5v3"/><path d="M8 11.4v.1"/></svg>';

  function lineOk(l) {
    if (state.sample && l.n < MIN_GAMES) return false;
    if (state.thin && l.liquidity < THIN) return false;
    if (state.agree && !(l.n_books >= 2 && l.pm_value > 0)) return false;
    return true;
  }

  function visiblePlayers() {
    const stat = state.view === "all" && state.stat === "all" ? "pts" : state.stat;
    const pool = stat === "all" ? Object.values(data.props || { pts: data.players }).flat() : (data.props || { pts: data.players })[stat] || [];
    let ps = pool.filter((p) => state.game === "all" || gameKey(p) === state.game);
    if (state.view === "bets") {
      ps = ps
        .filter((p) => p.verdict === "favorable")
        .map((p) => ({ ...p, shown: p.lines.filter((l) => l.edge != null && l.edge >= state.minEdge && lineOk(l)) }))
        .filter((p) => p.shown.length)
        .sort((a, b) => Math.max(...b.shown.map((l) => l.edge)) - Math.max(...a.shown.map((l) => l.edge)));
    } else {
      if (state.verdict !== "all") ps = ps.filter((p) => p.verdict === state.verdict);
      ps = ps
        .map((p) => ({ ...p, shown: p.lines.filter((l) => !state.thin || l.liquidity >= THIN) }))
        .sort((a, b) => (a.game_start || "").localeCompare(b.game_start || "") || gameKey(a).localeCompare(gameKey(b)) || a.opp_rank - b.opp_rank);
    }
    return ps;
  }

  function renderLine(l, p, chips) {
    const li = $("#tpl-line").content.firstElementChild.cloneNode(true);
    const btn = $(".line", li);
    $(".l-num", li).textContent = l.line;
    const fill = $(".fill", li), tick = $(".tick", li);
    fill.style.width = `${(l.p ?? l.hit ?? 0) * 100}%`;
    const price = l.best_ask ?? l.ask;
    if (price != null) tick.style.left = `${price * 100}%`; else tick.remove();
    const stats = $(".l-stats", li);
    const venue = l.best_venue === "Kalshi" ? " Kalshi" : "";
    stats.innerHTML = price != null
      ? `Model <b>${pct(l.p)}</b> · price <b>${cents(price)}</b>${venue}`
      : `Hit <b>${pct(l.hit)}</b> · <span class="l-price-na">no offer</span>`;
    const edge = $(".l-edge", li);
    if (l.edge != null) { edge.textContent = signed(l.edge); if (l.edge < 0.05) edge.classList.add("neg"); }
    else { edge.textContent = "–"; edge.classList.add("neg"); }
    btn.setAttribute("aria-label", `Over ${l.line} ${STAT[p.stat || "pts"][0].toLowerCase()}: hit ${pct(l.hit)} in ${l.n} games, price ${cents(l.ask)}, edge ${l.edge != null ? signed(l.edge) : "unavailable"}`);

    const foot = $(".l-foot", li);
    const tierWord = { favorable: "bottom-10", neutral: "middle-10", tough: "top-10" }[p.verdict];
    const bits = [`based on ${l.n} games`, `vs ${tierWord} D: ${pct(l.hit_tier)} (${l.n_tier}g)`];
    if (l.adjusted) bits.push(`before injury adj ${pct(l.hit_raw)}`);
    foot.innerHTML = bits.map((b) => `<span>${b}</span>`).join("");
    if (l.adjusted) foot.insertAdjacentHTML("beforeend", `<span class="tag adj">Adjusted ${p.adj > 0 ? "+" : "−"}${Math.abs(p.adj)} pts (teammate out)</span>`);
    if (l.n < MIN_GAMES) foot.insertAdjacentHTML("beforeend", `<span class="tag">${warnIcon}Small sample</span>`);
    if (l.liquidity < THIN) foot.insertAdjacentHTML("beforeend", `<span class="tag">${warnIcon}Thin market ($${l.liquidity})</span>`);
    if (l.books) {
      const short = { fanduel: "FD", draftkings: "DK", betmgm: "MGM", williamhill_us: "CZR", betrivers: "BR", fanatics: "FAN", espnbet: "ESPN", bovada: "BOV", betonlineag: "BOL" };
      const top = Object.entries(l.books).sort((a, b) => (a[0] === "fanduel" ? -1 : b[0] === "fanduel" ? 1 : 0)).slice(0, 4);
      const fmtO = (o) => `${o > 0 ? "+" : "−"}${Math.abs(o)}`;
      foot.insertAdjacentHTML("beforeend", `<span class="books">${top.map(([k, o]) => `${short[k] || k} ${fmtO(o)}`).join(" · ")} · books say ${pct(l.fair)}</span>`);
      if (l.n_books >= 2 && l.pm_value >= 0.03) foot.insertAdjacentHTML("beforeend", `<span class="tag good">Books agree: Polymarket ${signed(l.pm_value)} cheap</span>`);
      if (l.n_books >= 2 && l.best_book && l.best_book.value >= 0.02) foot.insertAdjacentHTML("beforeend", `<span class="tag good">Value at ${l.best_book.book} ${fmtO(l.best_book.odds)}</span>`);
    }
    if (l.best_venue) {
      const href = l.best_venue === "Kalshi" ? l.kalshi_url : l.url;
      const otherHref = l.best_venue === "Kalshi" ? l.url : l.kalshi_url;
      const otherName = l.best_venue === "Kalshi" ? "Polymarket" : "Kalshi";
      const big = (l.venue_gap || 0) >= 0.02;
      const v = document.createElement("div");
      v.className = `venue${big ? " big" : ""}`;
      v.innerHTML = `<a class="buy" href="${href || "#"}" target="_blank" rel="noopener">Buy on ${l.best_venue} · ${(l.best_ask * 100).toFixed(1)}¢ <span class="odds">${american(l.best_ask)}</span></a>
        <span class="v-note">${withOdds(l.venue_note)}${l.market_p != null ? ` Markets say ${pct(l.market_p)}.` : ""}</span>
        ${otherHref ? `<a class="v-other" href="${otherHref}" target="_blank" rel="noopener">${otherName}</a>` : ""}`;
      li.appendChild(v);
    }
    if (l.ask != null && l.p != null) {
      foot.insertAdjacentHTML("beforeend", `<button type="button" class="add-leg" data-leg="${legKey(p.player_id, p.stat, l.line)}" aria-pressed="false">Add to parlay</button>`);
      $(".add-leg", foot).addEventListener("click", (e) => toggleLeg(e.currentTarget.dataset.leg));
    }

    btn.addEventListener("click", () => select(btn, l.line, chips));
    return li;
  }

  function select(btn, line, chips) {
    btn.closest(".lines").querySelectorAll(".line").forEach((b) => b.setAttribute("aria-pressed", String(b === btn)));
    chips.querySelectorAll("li").forEach((c) => c.classList.toggle("hit", Number(c.dataset.pts) > line));
    chips.previousElementSibling.dataset.line = line;
    updateEvLabel(chips);
  }

  function updateEvLabel(chips) {
    const lab = chips.previousElementSibling;
    lab.textContent = `${lab.dataset.base}${lab.dataset.line ? ` · green = over ${lab.dataset.line}` : ""}`;
  }

  function renderPlayer(p) {
    const li = $("#tpl-player").content.firstElementChild.cloneNode(true);
    $(".p-name", li).textContent = p.player;
    const start = parseTs(p.game_start);
    $(".p-sub", li).textContent = `${STAT[p.stat || "pts"][0]} · ${POS[p.pos]} · ${p.team} vs ${p.opp}${start ? ` · ${timeFmt.format(start)}` : ""}`;
    const badge = $(".badge", li);
    badge.textContent = VERDICT[p.verdict];
    badge.classList.add(p.verdict);
    const why = $(".p-why", li);
    why.textContent = withOdds(p.summary);
    if (p.injury) why.insertAdjacentHTML("afterbegin", `<span class="inj">${p.injury.status}. </span>`);

    const chips = $(".chips", li);
    const label = $(".ev-label", li);
    const tierWord = { favorable: "bottom-10", neutral: "middle-10", tough: "top-10" }[p.verdict];
    label.dataset.base = `${STAT[p.stat || "pts"][0]} in his games vs ${tierWord} defenses`;
    for (const g of p.games_same_tier) {
      const c = document.createElement("li");
      const v = g.v ?? g.pts;
      c.dataset.pts = v;
      c.innerHTML = `${v}<small>${g.opp}</small>`;
      c.title = `${g.date} vs ${g.opp}: ${v} ${STAT[p.stat || "pts"][1]}`;
      chips.appendChild(c);
    }
    if (!p.games_same_tier.length) $(".evidence", li).remove();

    const ul = $(".lines", li);
    if (!p.shown.length) ul.remove();
    p.shown.forEach((l) => ul.appendChild(renderLine(l, p, chips)));
    const best = p.shown.filter((l) => l.edge != null).sort((a, b) => b.edge - a.edge)[0] || p.shown[0];
    if (best && chips.isConnected !== undefined) {
      const idx = p.shown.indexOf(best);
      const btn = ul.querySelectorAll(".line")[idx];
      if (btn && chips.parentElement) select(btn, best.line, chips);
    } else if (chips.parentElement) updateEvLabel(chips);
    return li;
  }

  function renderValue() {
    const board = $("#board");
    board.setAttribute("aria-busy", "false");
    board.replaceChildren();
    const vs = (data.value || []).filter((v) => (state.stat === "all" || v.stat === state.stat)
      && (state.game === "all" || [v.team, v.opp].sort().join("-") === state.game));
    $("#count").textContent = `${vs.length} value ${vs.length === 1 ? "bet" : "bets"}: a venue paying more than the fair price, after fees`;
    if (!vs.length) {
      const li = document.createElement("li");
      li.className = "empty";
      li.innerHTML = `<h2>No value right now</h2><p>Every price we can see is at or above fair after fees, so there's nothing worth buying. That's normal: gaps are rare and close fast. The board refreshes every hour from 2 PM to 6 PM Pacific.</p>`;
      board.appendChild(li);
      return;
    }
    for (const v of vs) {
      const li = document.createElement("li");
      li.className = "player value-card";
      const start = parseTs(v.game_start);
      const odds = american(v.cost);
      li.innerHTML = `
        <div class="p-head"><div><h2 class="p-name"></h2><p class="p-sub"></p></div>
          <span class="v-ev">+${(v.ev * 100).toFixed(1)}%<small>value</small></span></div>
        <div class="v-grid">
          <div><span>Bet</span><b class="v-bet"></b></div>
          <div><span>Price</span><b>${odds} <small>${(v.cost * 100).toFixed(1)}¢</small></b></div>
          <div><span>Fair</span><b>${american(v.fair)} <small>${(v.fair * 100).toFixed(1)}%</small></b></div>
        </div>
        <p class="v-why"></p>
        ${v.url ? `<a class="buy v-buy" target="_blank" rel="noopener">Buy on ${v.venue} · ${odds}</a>` : `<p class="v-how"></p>`}`;
      $(".p-name", li).textContent = v.player;
      $(".p-sub", li).textContent = `${STAT[v.stat][0]} · ${v.team} vs ${v.opp}${start ? ` · ${timeFmt.format(start)}` : ""}`;
      $(".v-bet", li).textContent = `${v.side} ${v.line} at ${v.venue}`;
      const fairFrom = v.fair_src === "Kalshi" ? "Kalshi's market" : "The sportsbook consensus";
      let why = `${fairFrom} puts this at ${(v.fair * 100).toFixed(1)}%. ${v.venue} charges ${(v.cost * 100).toFixed(1)}¢ after fees, so each $1 bet is worth about $${(1 + v.ev).toFixed(2)}.`;
      if (v.depth != null) why += ` About $${v.depth} is available near this price.`;
      if (v.proj != null) why += ` We project ${v.proj} ${STAT[v.stat][1]}.`;
      if (v.check) why += " This gap is unusually big: check the price is still there and nothing changed (injury news) before you buy.";
      $(".v-why", li).textContent = why;
      const how = $(".v-how", li);
      if (how) how.textContent = `Open ${v.venue} and find ${v.player} ${v.side.toLowerCase()} ${v.line} ${STAT[v.stat][1]}. Take it only at ${odds} or better.`;
      const a = $(".v-buy", li);
      if (a) a.href = v.url;
      board.appendChild(li);
    }
  }

  function render() {
    if (state.view === "parlay") { renderBuilder(); return; }
    if (state.view === "bets") { renderValue(); return; }
    const board = $("#board");
    board.setAttribute("aria-busy", "false");
    board.replaceChildren();
    const ps = visiblePlayers();
    const nLines = ps.reduce((s, p) => s + p.shown.length, 0);
    $("#count").textContent = state.view === "bets"
      ? `${nLines} ${nLines === 1 ? "line" : "lines"} from ${ps.length} ${ps.length === 1 ? "card" : "cards"} in good matchups, sorted by edge`
      : `${ps.length} rotation players, grouped by game · ${STAT[state.stat === "all" ? "pts" : state.stat][0].toLowerCase()}`;

    if (!ps.length) {
      const li = document.createElement("li");
      li.className = "empty";
      li.innerHTML = state.view === "bets"
        ? `<h2>Nothing clears your filters</h2><p>No good-matchup line has an edge of ${Math.round(state.minEdge * 100)}% or more with these settings. Lower the minimum edge, or look through All matchups.</p><button class="chip" type="button">Show any edge</button>`
        : `<h2>No players match</h2><p>Try another game or matchup filter.</p>`;
      const b = $("button", li);
      if (b) b.addEventListener("click", () => { state.minEdge = 0; syncSeg("#minEdge", "0"); render(); });
      board.appendChild(li);
      return;
    }
    let lastGame = null;
    for (const p of ps) {
      if (state.view === "all" && gameKey(p) !== lastGame) {
        lastGame = gameKey(p);
        const g = data.games.find((g) => [g.home, g.away].sort().join("-") === lastGame);
        const h = document.createElement("li");
        h.className = "game-head";
        h.textContent = g ? `${g.away} at ${g.home} · ${timeFmt.format(new Date(g.start))}` : lastGame;
        board.appendChild(h);
      }
      const el = renderPlayer(p);
      setTimeout(syncLegButtons, 0);
      board.appendChild(el);
      // selection needs the node in the DOM for chips label sibling lookups
      const chips = $(".chips", el), first = $('.line[aria-pressed="true"]', el) || null;
      if (chips && !first) updateEvLabel(chips);
    }
  }

  function syncSeg(sel, v) {
    document.querySelectorAll(`${sel} button`).forEach((b) => b.setAttribute("aria-checked", String(b.dataset.v === v)));
  }

  function setupFilters() {
    const games = $("#games");
    const mk = (key, label) => {
      const b = document.createElement("button");
      b.className = "chip"; b.type = "button"; b.dataset.key = key; b.textContent = label;
      b.setAttribute("aria-pressed", String(state.game === key));
      b.addEventListener("click", () => {
        state.game = key;
        games.querySelectorAll(".chip").forEach((c) => c.setAttribute("aria-pressed", String(c.dataset.key === key)));
        render();
      });
      games.appendChild(b);
    };
    mk("all", "All games");
    data.games.forEach((g) => mk([g.home, g.away].sort().join("-"), `${g.away} @ ${g.home}`));

    const seg = (sel, key, parse) => document.querySelectorAll(`${sel} button`).forEach((b) =>
      b.addEventListener("click", () => { state[key] = parse(b.dataset.v); syncSeg(sel, b.dataset.v); render(); }));
    seg("#minEdge", "minEdge", Number);
    seg("#verdict", "verdict", String);
    seg("#statSeg", "stat", String);

    $("#sample").addEventListener("change", (e) => { state.sample = e.target.checked; render(); });
    $("#thin").addEventListener("change", (e) => { state.thin = e.target.checked; render(); });
    $("#agree").addEventListener("change", (e) => { state.agree = e.target.checked; render(); });
    $("#agree").closest(".toggle").hidden = !data.players.some((p) => p.lines.some((l) => l.books));

    const tabs = { bets: $("#tab-bets"), all: $("#tab-all"), parlay: $("#tab-parlay") };
    Object.entries(tabs).forEach(([view, btn]) => btn.addEventListener("click", () => {
      state.view = view;
      Object.entries(tabs).forEach(([v, b]) => b.setAttribute("aria-selected", String(v === view)));
      $("#minEdge").hidden = view !== "all";
      $("#sample").closest(".toggle").hidden = view !== "all";
      $("#thin").closest(".toggle").hidden = view !== "all";
      $("#agree").closest(".toggle").hidden = true;
      $("#verdict").hidden = view !== "all";
      $('#statSeg button[data-v="all"]').hidden = view === "all";
      if (view === "all" && state.stat === "all") { state.stat = "pts"; syncSeg("#statSeg", "pts"); }
      const builder = view === "parlay";
      $("#builder").hidden = !builder;
      $("#board").hidden = builder;
      $("#count").hidden = builder;
      document.querySelector(".legend").hidden = view !== "all";
      render();
    }));
  }

  // ---------- Parlay builder ----------
  const MAX_LEGS = 5;
  let legIndex = new Map();
  let slip = [];
  const legKey = (pid, stat, line) => `${pid}|${stat || "pts"}|${line}`;
  const xIcon = '<svg viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M2 2l8 8M10 2l-8 8"/></svg>';

  function indexLegs() {
    for (const p of Object.values(data.props || { pts: data.players }).flat()) for (const l of p.lines) {
      if (l.ask == null || l.p == null) continue;
      const k = legKey(p.player_id, p.stat, l.line);
      legIndex.set(k, { key: k, stat: p.stat || "pts", player: p.player, team: p.team, opp: p.opp,
        game: [p.team, p.opp].sort().join("-"), verdict: p.verdict, line: l.line, ask: l.ask, p: l.p, n: l.n, liquidity: l.liquidity, url: l.url });
    }
    try { slip = JSON.parse(localStorage.getItem(`slip-${data.date}`) || "[]").filter((k) => legIndex.has(k)); } catch { slip = []; }
  }

  function toggleLeg(key) {
    const i = slip.indexOf(key);
    if (i >= 0) slip.splice(i, 1);
    else {
      if (slip.length >= MAX_LEGS) { flashSlip(`Up to ${MAX_LEGS} legs. Remove one to add another.`); return; }
      const leg = legIndex.get(key);
      const samePlayer = slip.findIndex((k) => legIndex.get(k).player === leg.player && legIndex.get(k).stat === leg.stat);
      if (samePlayer >= 0) slip.splice(samePlayer, 1); // one line per player
      slip.push(key);
    }
    localStorage.setItem(`slip-${data.date}`, JSON.stringify(slip));
    renderSlip();
    syncLegButtons();
  }

  let flashMsg = "";
  function flashSlip(msg) { flashMsg = msg; renderSlip(); setTimeout(() => { flashMsg = ""; renderSlip(); }, 2500); }

  function renderSlip() {
    const el = $("#slip");
    const count = $("#slipCount");
    count.hidden = !slip.length;
    count.textContent = slip.length;
    if (!slip.length) {
      el.className = "slip empty-slip";
      el.innerHTML = "Your parlay is empty. Add legs below, or tap a suggested 2-legger.";
      return;
    }
    el.className = "slip";
    const legs = slip.map((k) => legIndex.get(k));
    const q = legs.reduce((a, l) => a * l.ask, 1);
    const pr = legs.reduce((a, l) => a * l.p, 1);
    const ev = pr / q - 1;
    const games = new Set(legs.map((l) => l.game));
    el.innerHTML = `<h2>${legs.length}-leg parlay <button type="button" id="clearSlip">Clear</button></h2>
      <ul class="slip-legs">${legs.map((l) => `<li><span>${l.player} over ${l.line} ${STAT[l.stat][1]} <small>${cents(l.ask)} · ${pct(l.p)}</small></span>
        <button class="x" type="button" data-key="${l.key}" aria-label="Remove ${l.player} over ${l.line} ${STAT[l.stat][0]}">${xIcon}</button></li>`).join("")}</ul>
      <div class="slip-stats">
        <div><span>Projected odds</span><b>${american(q)}</b></div>
        <div><span>Model chance</span><b>${pct(pr)}</b></div>
        <div><span>Fair odds</span><b class="${ev >= 0 ? "pos" : "neg"}">${american(pr)}</b></div>
      </div>
      <p class="slip-note">${ev >= 0
        ? `Model says this is worth ${signed(ev)} per $1 at these prices. Take it at your book only if it pays ${american(pr)} or better.`
        : `At these prices the model expects ${signed(ev)} per $1. It's only worth it if your book pays better than ${american(pr)}.`}</p>
      ${games.size < legs.length ? `<p class="slip-note warn">Some legs share a game, so they aren't independent; the model chance may be off.</p>` : ""}
      ${flashMsg ? `<p class="slip-note warn">${flashMsg}</p>` : ""}`;
    $("#clearSlip").addEventListener("click", () => { slip = []; localStorage.removeItem(`slip-${data.date}`); renderSlip(); syncLegButtons(); });
    el.querySelectorAll(".x").forEach((b) => b.addEventListener("click", () => toggleLeg(b.dataset.key)));
  }

  function syncLegButtons() {
    document.querySelectorAll("[data-leg]").forEach((b) => {
      const on = slip.includes(b.dataset.leg);
      b.setAttribute("aria-pressed", String(on));
      if (b.classList.contains("add-leg")) b.textContent = on ? "In parlay" : "Add to parlay";
    });
  }

  function renderBuilder() {
    const sugg = $("#sugg");
    sugg.replaceChildren();
    const ps = (data.parlays || []).filter((x) => state.game === "all" || x.legs.some((l) => l.game === state.game)).slice(0, 8);
    if (!ps.length) sugg.innerHTML = `<li class="empty"><p>No 2-leggers land between -110 and -200 tonight.</p></li>`;
    for (const x of ps) {
      const li = document.createElement("li");
      li.innerHTML = `<button type="button"><span class="legs">${x.legs.map((l) => `<span>${l.player} over ${l.line} ${STAT[l.stat || "pts"][1]} <small>${l.team} vs ${l.opp}</small></span>`).join("")}</span>
        <span class="nums"><b>${american(x.price)}</b>${pct(x.prob)} to hit · fair ${american(x.prob)}</span></button>`;
      $("button", li).addEventListener("click", () => {
        slip = x.legs.map((l) => legKey(l.player_id, l.stat, l.line)).filter((k) => legIndex.has(k));
        localStorage.setItem(`slip-${data.date}`, JSON.stringify(slip));
        renderSlip(); syncLegButtons();
        $("#slip").scrollIntoView({ behavior: "smooth", block: "nearest" });
      });
      sugg.appendChild(li);
    }
    renderPicker();
    renderSlip();
  }

  function renderPicker() {
    const q = $("#legSearch").value.trim().toLowerCase();
    const ul = $("#picker");
    ul.replaceChildren();
    const legs = [...legIndex.values()]
      .filter((l) => state.game === "all" || l.game === state.game)
      .filter((l) => state.stat === "all" || l.stat === state.stat)
      .filter((l) => !q || `${l.player} ${l.team} ${l.opp}`.toLowerCase().includes(q))
      .filter((l) => !state.thin || l.liquidity >= THIN)
      .sort((a, b) => b.p - a.p);
    if (!legs.length) { ul.innerHTML = `<li class="empty"><p>No lines match. Clear the search or pick another game.</p></li>`; return; }
    for (const l of legs.slice(0, 40)) {
      const li = document.createElement("li");
      li.innerHTML = `<button type="button" data-leg="${l.key}" aria-pressed="false"><span class="who">${l.player} over ${l.line} ${STAT[l.stat][1]}
        <small>${l.team} vs ${l.opp} · ${VERDICT[l.verdict]}</small></span>
        <span class="nums"><b>${pct(l.p)}</b>${Math.round(l.ask * 100)}¢ · ${american(l.ask)}</span></button>`;
      $("button", li).addEventListener("click", () => toggleLeg(l.key));
      ul.appendChild(li);
    }
    syncLegButtons();
  }

  async function load() {
    try {
      const res = await fetch(`data/board.json?ts=${Date.now()}`, { cache: "no-store" });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      data = await res.json();
    } catch (e) {
      $("#meta").textContent = "Couldn’t load tonight’s board. Refresh in a minute; if it keeps failing, the nightly update may not have run yet.";
      $("#board").replaceChildren();
      $("#board").setAttribute("aria-busy", "false");
      return;
    }
    const day = new Date(`${data.date}T12:00:00`);
    const gen = new Date(data.generated_at);
    $("#meta").textContent = `${dayFmt.format(day)} · ${data.games.length} ${data.games.length === 1 ? "game" : "games"} · updated ${timeFmt.format(gen)}`;
    const r = data.value_record;
    const rec = $("#record");
    if (r && r.bets) {
      const sinceD = new Date(`${r.since}T12:00:00`);
      rec.innerHTML = `Value bets since ${dayFmt.format(sinceD)}: <b>${r.wins}-${r.bets - r.wins}</b> · ${r.profit >= 0 ? "+" : "−"}$${Math.abs(r.profit).toFixed(2)} on $1 bets (${signed(r.roi)} per bet, expected ${signed(r.expected_roi)})`;
    } else {
      rec.textContent = "Value record starts tonight: every value bet is saved before tip and graded the next morning.";
    }
    indexLegs();
    setupFilters();
    $("#legSearch").addEventListener("input", renderPicker);
    const v = new URLSearchParams(location.search).get("view");
    if (v === "all") $("#tab-all").click(); else if (v === "parlay") $("#tab-parlay").click(); else $("#tab-bets").click();
    renderSlip();
  }

  load();
})();
