/*
 * GoldCandle background runner (Capacitor Background Runner): checks price and deal alerts while the app is closed.
 * Android runs "checkAlerts" about every 30 minutes (the OS decides the exact time). Plain JS, no imports:
 * only fetch, CapacitorKV and CapacitorNotifications exist here. The app sends its alerts with "syncAlerts"
 * and collects the ones that fired with "popFired". Reads only public price files; sends nothing anywhere.
 * The deal rules repeat src/lib/dealAlerts.ts.
 */
// Cloudflare R2 first (docs/R2_DATA.md), then the GitHub copy.
var BASES = ["https://data.kcaron.top/", "https://raw.githubusercontent.com/kevincaron28/Trading-Wow/data/"];
var STALE_AFTER_SECONDS = 3 * 3600;

// Houses outside the US are their ID plus the region's base (EU 113 is 1113, src/data/live.ts REGION_BASE); their
// files are on R2 only, under the region's folder.
var REGION_DIRS = { 1: "eu/", 2: "kr/", 3: "tw/" };
function latestPath(house) {
  var dir = REGION_DIRS[Math.floor(house / 1000)];
  return dir ? dir + "latest/" + (house % 1000) + ".json" : "latest/" + house + ".json";
}

async function latestItems(house) {
  var bases = house >= 1000 ? BASES.slice(0, 1) : BASES;
  for (var b = 0; b < bases.length; b++) {
    try {
      var res = await fetch(bases[b] + latestPath(house) + "?t=" + Math.floor(Date.now() / 600000));
      if (!res.ok) continue;
      var file = await res.json();
      // A stalled R2 copy (snapshot over 3 hours old) must not hide newer prices on GitHub; and prices that are still
      // over 3 hours old on the last source fire nothing: an old lowest buyout is usually gone (src/lib/live.ts,
      // STALE_AFTER_SECONDS).
      var stale = (file.t || 0) < Date.now() / 1000 - STALE_AFTER_SECONDS;
      if (stale && b < bases.length - 1) continue;
      if (stale) return null;
      return file.items || {};
    } catch (e) {
      // Next source.
    }
  }
  return null;
}

function readJson(key, fallback) {
  try {
    var v = CapacitorKV.get(key);
    return v && v.value ? JSON.parse(v.value) : fallback;
  } catch (e) {
    return fallback;
  }
}

function money(copper, lang) {
  var g = Math.floor(copper / 10000);
  var s = Math.floor((copper % 10000) / 100);
  var c = copper % 100;
  var u = ["g", "s", "c"];
  if (g > 0) return g + u[0] + (s > 0 ? " " + s + u[1] : "");
  if (s > 0) return s + u[1] + (c > 0 ? " " + c + u[2] : "");
  return c + u[2];
}

// New moves of one watch and its record. A deal: a lowest buyout at least pct percent under the 7-day average; a jump
// (dir "above", Dec 2026): that far over it; dir "both": either. Items must sell daily. The app sends a jump watch's
// percent as movePct (pct is then over 100, so a runner from before jumps reports nothing for it).
function checkDeals(watch, items, now) {
  var reported = {};
  var hits = [];
  var old = watch.reported || {};
  var dir = watch.dir || "below";
  var pct = watch.movePct != null ? watch.movePct : watch.pct;
  Object.keys(old).forEach(function (id) {
    var row = items[id];
    var recovered = false;
    if (row && row[5] > 0) {
      var under = (1 - row[0] / row[5]) * 100;
      var away = dir === "below" ? under : dir === "above" ? -under : Math.abs(under);
      recovered = away < pct - 5;
    }
    if (watch.items.indexOf(Number(id)) >= 0 && !(recovered && now - old[id] >= 12 * 3600)) reported[id] = old[id];
  });
  watch.items.forEach(function (id) {
    var row = items[id];
    if (!row || reported[id] !== undefined) return;
    var min = row[0];
    var market = row[1];
    var avg = row[5];
    var sold = row[8] >= 0 ? row[8] : row[6] >= 0 ? row[6] : 0;
    // row[2] 0: sold out, the prices are the last ones seen.
    if (!(row[2] > 0 && min > 0 && avg > 0 && market > 0) || sold < 1) return;
    var hit = null;
    if (dir !== "above" && avg <= 3 * market) {
      var discount = (1 - min / avg) * 100;
      if (discount >= pct && avg - min >= 1000) hit = { id: id, price: min, discount: discount };
    }
    if (!hit && dir !== "below") {
      var rise = (min / avg - 1) * 100;
      if (rise >= pct && min - avg >= 1000) hit = { id: id, price: min, discount: rise, up: true };
    }
    if (!hit) return;
    reported[id] = now;
    hits.push(hit);
  });
  hits.sort(function (a, b) {
    return b.discount - a.discount;
  });
  watch.reported = reported;
  return hits;
}

// The price a percent alert fires at (src/lib/alerts.ts pctTarget), or null.
function pctTarget(op, pct, avg, market) {
  if (!(avg > 0) || !(pct > 0)) return null;
  if (op === "below" && market > 0 && avg > 3 * market) return null;
  return Math.round(op === "above" ? avg * (1 + pct / 100) : avg * (1 - pct / 100));
}

function dealText(watch, hits, names, lang) {
  var one = function (h) {
    return (names[h.id] || "#" + h.id) + " " + money(h.price, lang) + " (" + (h.up ? "+" : "-") + Math.floor(h.discount) + (lang === "fr" ? "\u00a0%)" : "%)");
  };
  var shown = hits.slice(0, 3).map(one).join(", ");
  var rest = hits.length - 3;
  if (rest > 0) shown += lang === "fr" ? " et " + rest + " autres" : " and " + rest + " more";
  return watch.listName + (lang === "fr" ? " : " : ": ") + shown;
}

addEventListener("syncAlerts", function (resolve, reject, args) {
  try {
    CapacitorKV.set("alerts", JSON.stringify((args && args.alerts) || []));
    // Deals reported here that the app has not collected yet stay reported.
    var pending = readJson("dealFired", {});
    var deals = (args && args.deals) || [];
    deals.forEach(function (w) {
      w.reported = Object.assign({}, w.reported, pending[w.id]);
    });
    CapacitorKV.set("deals", JSON.stringify(deals));
    CapacitorKV.set("lang", (args && args.lang) || "en");
    CapacitorKV.set("names", JSON.stringify((args && args.names) || {}));
    resolve();
  } catch (e) {
    reject(e);
  }
});

// Home-screen widget (android/.../GoldCandleWidget.java): the app sends the watchlist's first items and their house;
// each check below rewrites "widgetRows" (the widget reads this runner's preferences). Rows repeat src/lib/widget.ts.
addEventListener("syncWidget", function (resolve, reject, args) {
  try {
    CapacitorKV.set("widgetConfig", JSON.stringify(args || {}));
    resolve();
  } catch (e) {
    reject(e);
  }
});

function changeText(pct, lang) {
  if (pct == null || !isFinite(pct)) return "–";
  var text = (pct > 0 ? "+" : "") + pct.toFixed(1);
  return lang === "fr" ? text.replace(".", ",") + "\u00a0%" : text + "%";
}

function fullMoney(copper, lang) {
  var g = Math.floor(copper / 10000);
  var s = Math.floor((copper % 10000) / 100);
  var c = copper % 100;
  var parts = [];
  if (g > 0) parts.push(g.toLocaleString(lang === "fr" ? "fr-CA" : "en-US").replace(/ | /g, " ") + "g");
  if (s > 0) parts.push(s + "s");
  if (c > 0 || parts.length === 0) parts.push(c + "c");
  return parts.join(" ");
}

function widgetRows(config, items, now) {
  var lang = config.lang || "en";
  var rows = (config.items || []).slice(0, 4).map(function (id) {
    var row = items[id];
    var market = row ? row[1] : 0;
    var prev = row ? row[4] : 0;
    var pct = market > 0 && prev > 0 ? ((market - prev) / prev) * 100 : null;
    return {
      name: (config.names || {})[id] || "#" + id,
      price: market > 0 ? fullMoney(market, lang) : "–",
      change: changeText(pct, lang),
      dir: pct == null || Math.abs(pct) < 0.05 ? 0 : pct > 0 ? 1 : -1,
    };
  });
  return { title: config.title || "GoldCandle", house: config.houseLabel || "", updated: now, rows: rows };
}

// Second widget, "Market movers" (GoldCandleMoversWidget.java): the app sends the house and the names of the items that
// may qualify (src/lib/widget.ts moverCandidates); each check rewrites "widgetMovers". The rule repeats
// src/lib/overview.ts movers for the 24-hour window; the class rules are already applied to the candidates.
addEventListener("syncMovers", function (resolve, reject, args) {
  try {
    CapacitorKV.set("moversConfig", JSON.stringify(args || {}));
    resolve();
  } catch (e) {
    reject(e);
  }
});

function moverList(items, names, direction) {
  var rows = [];
  Object.keys(names).forEach(function (id) {
    var row = items[id];
    if (!row) return;
    var market = row[1];
    var sold = row[6] != null && row[6] >= 0 ? row[6] : 0;
    var before = row[4] > 0 ? row[4] : 0;
    if (row[2] < 20 || sold < 5 || sold * market < 200000 || row[3] < 3 || market < 100 || !before) return;
    var ratio = market / before;
    if (ratio > 3 || ratio < 1 / 3) return;
    var change = (ratio - 1) * 100;
    if (direction === "up" ? change > 0 : change < 0) rows.push({ id: id, change: change });
  });
  rows.sort(function (a, b) {
    return direction === "up" ? b.change - a.change : a.change - b.change;
  });
  return rows.slice(0, 3);
}

function widgetMovers(config, items, now) {
  var lang = config.lang || "en";
  var names = config.names || {};
  var toRow = function (m) {
    return { name: names[m.id] || "#" + m.id, change: changeText(m.change, lang), dir: m.change > 0 ? 1 : -1 };
  };
  return {
    title: config.title || "GoldCandle",
    house: config.houseLabel || "",
    updated: now,
    up: moverList(items, names, "up").map(toRow),
    down: moverList(items, names, "down").map(toRow),
  };
}

async function refreshMovers(now, quotes) {
  var config = readJson("moversConfig", null);
  if (!config || !config.house || !config.names) return;
  var items = quotes[config.house] || (await latestItems(config.house));
  if (!items) return;
  quotes[config.house] = items;
  CapacitorKV.set("widgetMovers", JSON.stringify(widgetMovers(config, items, now)));
}

async function refreshWidget(now, quotes) {
  var config = readJson("widgetConfig", null);
  if (!config || !config.items || config.items.length === 0) return;
  var items = quotes[config.house] || (await latestItems(config.house));
  if (!items) return;
  // The movers widget usually shows the same house: fetched once per check.
  quotes[config.house] = items;
  CapacitorKV.set("widgetRows", JSON.stringify(widgetRows(config, items, now)));
}

addEventListener("popFired", function (resolve, reject) {
  try {
    var fired = readJson("fired", []);
    var deals = readJson("dealFired", {});
    CapacitorKV.set("fired", "[]");
    CapacitorKV.set("dealFired", "{}");
    resolve({ fired: fired, deals: deals });
  } catch (e) {
    reject(e);
  }
});

addEventListener("checkAlerts", async function (resolve, reject) {
  try {
    var alerts = readJson("alerts", []);
    var active = alerts.filter(function (a) {
      return a.active;
    });
    var watches = readJson("deals", []);
    if (active.length === 0 && watches.length === 0) {
      var idle = {};
      await refreshWidget(Math.floor(Date.now() / 1000), idle);
      await refreshMovers(Math.floor(Date.now() / 1000), idle);
      return resolve();
    }
    var lang = (CapacitorKV.get("lang") || {}).value || "en";
    var names = readJson("names", {});
    var houses = [];
    active.concat(watches).forEach(function (a) {
      if (houses.indexOf(a.house) < 0) houses.push(a.house);
    });
    var quotes = {};
    for (var i = 0; i < houses.length; i++) {
      var items = await latestItems(houses[i]);
      if (items) quotes[houses[i]] = items;
    }
    var now = Math.floor(Date.now() / 1000);
    var fired = readJson("fired", []);
    var notes = [];
    alerts.forEach(function (a) {
      if (!a.active || !quotes[a.house]) return;
      var row = quotes[a.house][a.itemId];
      if (!row || !(row[2] > 0)) return;
      var value = a.field === "min" ? row[0] : row[1];
      // Percent alert (Dec 2026, src/lib/alerts.ts pctTarget): a percent above or below the 7-day average.
      var target = a.pct > 0 ? pctTarget(a.op, a.pct, row[5], row[1]) : a.price;
      if (target == null || (a.pct > 0 && !(value > 0))) return;
      var met = a.op === "above" ? value >= target : value <= target;
      if (!met) return;
      a.active = false;
      a.triggeredAt = now;
      fired.push(a.id);
      var name = names[a.itemId] || "#" + a.itemId;
      var verb = lang === "fr" ? (a.op === "above" ? "dépasse" : "descend sous") : a.op === "above" ? "rose above" : "fell below";
      var body = name + " " + verb + " " + money(a.price, lang) + " (" + money(value, lang) + ")";
      if (a.pct > 0) {
        var pctText = a.pct + (lang === "fr" ? "\u00a0%" : "%");
        body =
          lang === "fr"
            ? name + " est à " + pctText + (a.op === "above" ? " au-dessus de sa" : " sous sa") + " moyenne sur 7 jours (" + money(value, lang) + ")"
            : name + " is " + pctText + (a.op === "above" ? " above" : " under") + " its 7-day average (" + money(value, lang) + ")";
      }
      notes.push({
        id: (now % 1000000) + notes.length,
        title: lang === "fr" ? "Alerte de prix GoldCandle" : "GoldCandle price alert",
        body: body,
        autoCancel: true,
      });
    });
    if (fired.length > 0) {
      CapacitorKV.set("alerts", JSON.stringify(alerts));
      CapacitorKV.set("fired", JSON.stringify(fired));
    }
    var dealFired = readJson("dealFired", {});
    watches.forEach(function (w) {
      if (!quotes[w.house]) return;
      var hits = checkDeals(w, quotes[w.house], now);
      if (hits.length === 0) return;
      dealFired[w.id] = dealFired[w.id] || {};
      hits.forEach(function (h) {
        dealFired[w.id][h.id] = now;
      });
      var jumps = (w.dir || "below") !== "below";
      notes.push({
        id: (now % 1000000) + notes.length,
        title: jumps ? (lang === "fr" ? "Variations de prix GoldCandle" : "GoldCandle price moves") : lang === "fr" ? "Aubaines GoldCandle" : "GoldCandle deals",
        body: dealText(w, hits, names, lang),
        autoCancel: true,
      });
    });
    if (watches.length > 0) {
      CapacitorKV.set("deals", JSON.stringify(watches));
      CapacitorKV.set("dealFired", JSON.stringify(dealFired));
    }
    if (notes.length > 0) CapacitorNotifications.schedule(notes);
    await refreshWidget(now, quotes);
    await refreshMovers(now, quotes);
    resolve();
  } catch (e) {
    reject(e);
  }
});
