// Recipe pages: tick-off ingredients and steps, highlight where an ingredient is
// used, the serving scaler, the phone Ingredients/Method switch, "Add to shopping
// list", and the full-screen step-by-step cooking view with timers and voice.
(function () {
  var page = document.querySelector(".recipe-page");
  if (!page) return;
  var url = page.getAttribute("data-url");
  var entry = (window.FIELD_KITCHEN_INDEX || []).filter(function (r) { return r.url === url; })[0];
  var ingredientsPanel = page.querySelector(".ingredients-panel");
  var methodPanel = page.querySelector(".method-panel");
  var title = page.querySelector(".recipe-hero h1").textContent;

  function stored(key, fallback, area) {
    try { var v = (area || localStorage).getItem(key); return v ? JSON.parse(v) : fallback; } catch (e) { return fallback; }
  }
  function store(key, value, area) {
    try { (area || localStorage).setItem(key, JSON.stringify(value)); } catch (e) { /* storage blocked: works for this visit */ }
  }

  // Remember recently opened recipes for the command palette.
  var recent = stored("fk-recent", []).filter(function (u) { return u !== url; });
  recent.unshift(url);
  store("fk-recent", recent.slice(0, 6));

  // ---- Ingredients: tick box + name ----
  var ingredients = [].slice.call(ingredientsPanel.querySelectorAll("ul > li"));
  var parsed = entry && entry.ingredients.length === ingredients.length ? entry.ingredients : [];
  ingredients.forEach(function (li, i) {
    var text = document.createElement("span");
    text.className = "ing-text";
    while (li.firstChild) text.appendChild(li.firstChild);
    var tick = document.createElement("button");
    tick.type = "button";
    tick.className = "tick";
    tick.setAttribute("aria-label", "Got it: " + text.textContent);
    tick.setAttribute("aria-pressed", "false");
    li.appendChild(tick);
    li.appendChild(text);
    li.setAttribute("data-original", text.textContent);
    if (parsed[i] && parsed[i].p) li.setAttribute("data-pattern", parsed[i].p);
    if (parsed[i] && parsed[i].n) li.setAttribute("data-name", parsed[i].n);
  });

  // ---- Method: numbered steps grouped by stage ----
  var steps = [];
  var stage = "";
  [].forEach.call(methodPanel.children, function (el) {
    if (el.tagName === "H5") stage = el.textContent;
    if (el.tagName === "OL") {
      [].forEach.call(el.children, function (li, n) {
        var num = document.createElement("button");
        num.type = "button";
        num.className = "step-num";
        num.textContent = n + 1;
        num.setAttribute("aria-label", "Mark step " + (n + 1) + " done");
        num.setAttribute("aria-pressed", "false");
        var text = document.createElement("div");
        text.className = "step-text";
        while (li.firstChild) text.appendChild(li.firstChild);
        li.appendChild(num);
        li.appendChild(text);
        steps.push({ li: li, stage: stage, n: n + 1, text: text });
      });
    }
    if (el.tagName === "SECTION") stage = "";  // topping options: not part of the main run-through
  });

  // ---- Topping options: the same tick-offs, but outside the main run-through ----
  var optionIngredients = [].slice.call(page.querySelectorAll(".option ul > li"));
  optionIngredients.forEach(function (li) {
    var text = document.createElement("span");
    text.className = "ing-text";
    while (li.firstChild) text.appendChild(li.firstChild);
    var tick = document.createElement("button");
    tick.type = "button";
    tick.className = "tick";
    tick.setAttribute("aria-label", "Got it: " + text.textContent);
    tick.setAttribute("aria-pressed", "false");
    li.appendChild(tick);
    li.appendChild(text);
    li.setAttribute("data-original", text.textContent);
  });
  var optionSteps = [].slice.call(page.querySelectorAll(".option ol > li"));
  optionSteps.forEach(function (li) {
    var n = [].indexOf.call(li.parentNode.children, li) + 1;
    var num = document.createElement("button");
    num.type = "button";
    num.className = "step-num";
    num.textContent = n;
    num.setAttribute("aria-label", "Mark step " + n + " done");
    num.setAttribute("aria-pressed", "false");
    var text = document.createElement("div");
    text.className = "step-text";
    while (li.firstChild) text.appendChild(li.firstChild);
    li.appendChild(num);
    li.appendChild(text);
  });

  // ---- Ticks, kept for this visit ----
  var doneKey = "fk-done:" + url;
  var tickables = ingredients.concat(steps.map(function (s) { return s.li; }), optionIngredients, optionSteps);
  function saveTicks() {
    store(doneKey, tickables.map(function (li, i) { return li.classList.contains("done") ? i : -1; })
      .filter(function (i) { return i >= 0; }), sessionStorage);
  }
  function setDone(li, on) {
    li.classList.toggle("done", on);
    var b = li.querySelector(".tick, .step-num");
    if (b) b.setAttribute("aria-pressed", String(on));
  }
  stored(doneKey, [], sessionStorage).forEach(function (i) { if (tickables[i]) setDone(tickables[i], true); });
  tickables.forEach(function (li) {
    li.querySelector(".tick, .step-num").addEventListener("click", function (e) {
      e.stopPropagation();
      setDone(li, !li.classList.contains("done"));
      saveTicks();
    });
  });

  // ---- Where is it used? ----
  function patternOf(li) {
    var p = li.getAttribute("data-pattern");
    return p ? new RegExp(p, "i") : null;
  }
  function stepsUsing(li) {
    var rx = patternOf(li);
    return rx ? steps.filter(function (s) { return rx.test(s.text.textContent); }) : [];
  }
  function ingredientsIn(text) {
    return ingredients.filter(function (li) { var rx = patternOf(li); return rx && rx.test(text); });
  }
  function clearFocus() {
    page.classList.remove("focusing");
    [].forEach.call(page.querySelectorAll(".focus, .uses"), function (el) { el.classList.remove("focus", "uses"); });
    [].forEach.call(page.querySelectorAll(".used-in"), function (el) { el.remove(); });
  }
  // "Curry paste (the day before...)" -> "Curry paste 3"; no stages -> "step 3".
  function stepLabel(s) { return (s.stage ? s.stage.split("(")[0].trim() + " " : "step ") + s.n; }
  ingredients.forEach(function (li) {
    li.querySelector(".ing-text").addEventListener("click", function () {
      var was = li.classList.contains("focus");
      clearFocus();
      if (was) return;
      var used = stepsUsing(li);
      page.classList.add("focusing");
      li.classList.add("focus");
      used.forEach(function (s) { s.li.classList.add("uses"); });
      var note = document.createElement("small");
      note.className = "used-in";
      note.textContent = used.length ? "Used in " + used.map(stepLabel).join(", ") : "Not named in the method";
      li.appendChild(note);
    });
  });
  steps.forEach(function (s) {
    s.text.addEventListener("click", function () {
      var was = s.li.classList.contains("focus");
      clearFocus();
      if (was) return;
      page.classList.add("focusing");
      s.li.classList.add("focus");
      ingredientsIn(s.text.textContent).forEach(function (li) { li.classList.add("uses"); });
    });
  });

  // ---- Phones: the story after the lead folds away behind "Read the story" ----
  var storyToggle = page.querySelector(".story-toggle");
  if (storyToggle && window.matchMedia("(max-width: 600px)").matches) {
    var hero = page.querySelector(".recipe-hero");
    hero.classList.add("story-folded");
    storyToggle.hidden = false;
    storyToggle.addEventListener("click", function () {
      var open = hero.classList.toggle("story-folded") === false;
      storyToggle.setAttribute("aria-expanded", String(open));
      storyToggle.textContent = open ? "Hide the story" : "Read the story";
    });
  }

  // ---- Pinned ingredients panel: how many are still out of sight below ----
  var more = document.createElement("button");
  more.type = "button";
  more.className = "panel-more";
  more.hidden = true;
  ingredientsPanel.appendChild(more);
  function countBelow() {
    var scrolls = ingredientsPanel.scrollHeight - ingredientsPanel.clientHeight > 8;
    var edge = Math.min(ingredientsPanel.getBoundingClientRect().bottom, window.innerHeight) - 24;
    var below = scrolls ? ingredients.filter(function (li) { return li.getBoundingClientRect().top > edge; }).length : 0;
    more.hidden = !below;
    more.textContent = "↓ " + below + " more ingredient" + (below === 1 ? "" : "s");
  }
  more.addEventListener("click", function () {
    ingredientsPanel.scrollBy({ top: ingredientsPanel.clientHeight * 0.7, behavior: "smooth" });
  });
  ingredientsPanel.addEventListener("scroll", countBelow, { passive: true });
  window.addEventListener("resize", countBelow);
  window.addEventListener("scroll", countBelow, { passive: true });
  setTimeout(countBelow, 0);

  // ---- Serving scaler ----
  var FRACTIONS = { "½": 0.5, "¼": 0.25, "¾": 0.75, "⅓": 1 / 3, "⅔": 2 / 3, "⅛": 0.125 };
  var GLYPHS = [[0.125, "⅛"], [0.25, "¼"], [1 / 3, "⅓"], [0.5, "½"], [2 / 3, "⅔"], [0.75, "¾"]];
  var NUMBER = /(\d+(?:\.\d+)?)?\s?([½¼¾⅓⅔⅛])?/g;
  // Only amounts followed by a unit (or the count at the very start of a line) are
  // scaled; sizes like "5 cm" and counts mid-sentence are left alone.
  var UNIT = /^\s*(?:[–-]\s*[\d.½¼¾⅓⅔⅛]+\s*)?(kg|g|ml|l|litres?|cups?|tbsp|tsp|oz|lb)\b/;
  function value(whole, frac) { return (whole ? parseFloat(whole) : 0) + (frac ? FRACTIONS[frac] : 0); }
  function friendly(n) {
    var whole = Math.floor(n), rest = n - whole, best = null, bestGap = 0.1;
    GLYPHS.forEach(function (g) { var gap = Math.abs(rest - g[0]); if (gap < bestGap) { best = g; bestGap = gap; } });
    if (rest < 0.07) return String(whole || GLYPHS[0][1]);
    if (rest > 0.93) return String(whole + 1);
    if (!best) return String(Math.round(n * 10) / 10);
    return (whole ? whole : "") + best[1];
  }
  function format(n, unit) {
    if (unit === "g" || unit === "ml") {
      if (n >= 100) return String(Math.round(n / 5) * 5);
      if (n >= 10) return String(Math.round(n));
      return String(Math.round(n * 10) / 10);
    }
    if (unit === "kg" || unit === "l" || /^litre/.test(unit || "")) return String(Math.round(n * 100) / 100);
    return friendly(n);
  }
  // In method steps, an amount that sets a size rather than how much to use stays put: "a
  // 45 ml scoop", "a bird (about 1.5 kg) takes 45 minutes", "100 ml at a time", "per ramekin".
  var FIXED = /^\)?\s*(?:\([^)]*\)\s*)?(?:scoop|takes\b|\d[\d\s–-]*(?:hours?|min)|at a time)|^[^.;]*\b(?:each|per)\b/;
  function scaleLine(text, ratio, prose) {
    var changed = false;
    // A line that opens with a bare count ("1 whole chicken, about 1.5 kg") scales the
    // count only: later weights describe the size of each one.
    var countOnly = false;
    var out = text.replace(NUMBER, function (match, whole, frac, offset) {
      if (!whole && !frac) return match;
      var rest = text.slice(offset + match.length), unit = UNIT.exec(rest);
      // Prose never scales a bare count ("cut into 6 pieces"), only amounts with a unit.
      if (prose && (!unit || FIXED.test(rest.slice(unit[0].length)))) return match;
      if (offset === 0 && !unit) countOnly = true;
      else if (countOnly || !unit) return match;
      changed = true;
      var trailing = /\s$/.test(match) ? " " : "";
      return format(value(whole, frac) * ratio, unit && unit[1]) + trailing;
    });
    // "(1 cup)" doubled should read "(2 cups)".
    out = out.replace(/(^|[^\d.])((?:[2-9]|\d{2,})[½¼¾⅓⅔⅛]?|1[½¼¾⅓⅔⅛]) cup\b/g, "$1$2 cups");
    return { text: out, changed: changed };
  }
  // Amounts scale to servings plus leftover portions (lunches, another dinner), counted
  // separately so the list can say "Serves 2 + 2 leftovers".
  var scaler = page.querySelector(".scaler:not(.leftovers-scaler)");
  var keeper = page.querySelector(".leftovers-scaler");
  var base = scaler ? parseInt(scaler.getAttribute("data-base"), 10) : 1;
  var serves = base, leftovers = 0;
  if (scaler) {
    var output = scaler.querySelector("output");
    var down = scaler.querySelector(".scale-down");
    var note = ingredientsPanel.querySelector(".scale-note");
    var apply = function () {
      var ratio = (serves + leftovers) / base;
      output.textContent = serves;
      down.disabled = serves <= 1;
      if (keeper) {
        keeper.querySelector("output").textContent = leftovers;
        keeper.querySelector(".scale-down").disabled = leftovers <= 0;
      }
      note.hidden = ratio === 1;
      ingredients.concat(optionIngredients).forEach(function (li) {
        var original = li.getAttribute("data-original");
        var text = li.querySelector(".ing-text");
        if (ratio === 1) { text.textContent = original; li.classList.remove("scaled"); return; }
        var result = scaleLine(original, ratio);
        text.textContent = result.text;
        li.classList.toggle("scaled", result.changed);
      });
      // Amounts written into the method and topping steps follow too ("Bring 600 ml of the
      // milk to the boil"), text node by text node so underlined ingredients and timers stay.
      if (!proseNodes) {
        proseNodes = [];
        [].forEach.call(page.querySelectorAll(".method-panel .step-text, .option ol"), function (el) {
          var walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT), t;
          while ((t = walker.nextNode())) if (/\d/.test(t.nodeValue)) proseNodes.push([t, t.nodeValue]);
        });
      }
      proseNodes.forEach(function (pair) {
        pair[0].nodeValue = ratio === 1 ? pair[1] : scaleLine(pair[1], ratio, true).text;
      });
    };
    var proseNodes = null;
    down.addEventListener("click", function () { if (serves > 1) { serves--; apply(); } });
    scaler.querySelector(".scale-up").addEventListener("click", function () { serves++; apply(); });
    if (keeper) {
      keeper.querySelector(".scale-down").addEventListener("click", function () { if (leftovers > 0) { leftovers--; apply(); } });
      keeper.querySelector(".scale-up").addEventListener("click", function () { leftovers++; apply(); });
    }
  }

  // ---- Phone: Ingredients / Method switch ----
  var tabs = page.querySelector(".recipe-tabs");
  var layout = page.querySelector(".recipe-layout");
  tabs.hidden = false;
  layout.classList.add("tabbed");
  [].forEach.call(tabs.querySelectorAll("[data-tab]"), function (b) {
    b.addEventListener("click", function () {
      layout.setAttribute("data-tab", b.getAttribute("data-tab"));
      [].forEach.call(tabs.querySelectorAll("[data-tab]"), function (x) { x.setAttribute("aria-selected", String(x === b)); });
    });
  });

  // ---- Add to shopping list ----
  var addButton = page.querySelector(".add-to-list");
  if (entry) {
    addButton.hidden = false;
    var label = addButton.lastChild;
    var syncAdd = function () {
      var inList = stored("fk-list", []).some(function (x) { return x.url === url; });
      // Short labels on phones, where the button shares a row with "Start cooking".
      var narrow = window.matchMedia("(max-width: 600px)").matches;
      label.textContent = inList ? (narrow ? "On your list" : "In your shopping list") : (narrow ? "Add to list" : "Add to shopping list");
      addButton.classList.toggle("added", inList);
    };
    // Each topping option can go on the list too; it brings the recipe with it.
    var optionButtons = [].slice.call(page.querySelectorAll(".option-add"));
    var syncOptions = function () {
      var mine = stored("fk-list", []).filter(function (x) { return x.url === url; })[0];
      optionButtons.forEach(function (b) {
        var on = !!mine && (mine.options || []).indexOf(b.parentNode.getAttribute("data-option")) !== -1;
        b.lastChild.textContent = on ? "On your shopping list" : "Add to shopping list";
        b.classList.toggle("added", on);
      });
    };
    var saveList = function (items) {
      store("fk-list", items);
      document.dispatchEvent(new Event("fk-list-changed"));
      syncAdd();
      syncOptions();
    };
    addButton.addEventListener("click", function () {
      var items = stored("fk-list", []).filter(function (x) { return x.url !== url; });
      if (!addButton.classList.contains("added")) items.push({ url: url, serves: serves, leftovers: leftovers });
      saveList(items);
    });
    optionButtons.forEach(function (b) {
      b.hidden = false;
      b.addEventListener("click", function () {
        var name = b.parentNode.getAttribute("data-option");
        var items = stored("fk-list", []);
        var mine = items.filter(function (x) { return x.url === url; })[0];
        if (!mine) { mine = { url: url, serves: serves, leftovers: leftovers }; items.push(mine); }
        var picked = mine.options || [];
        var i = picked.indexOf(name);
        if (i === -1) picked.push(name); else picked.splice(i, 1);
        mine.options = picked;
        saveList(items);
      });
    });
    syncAdd();
    syncOptions();
  }

  // ---- Share: the phone's share sheet where there is one, otherwise copy the link ----
  var shareButton = page.querySelector(".share-recipe");
  if (shareButton && (navigator.share || (navigator.clipboard && window.isSecureContext))) {
    shareButton.hidden = false;
    var link = location.href.split("#")[0].split("?")[0];
    var title = (page.querySelector("h1") || document).textContent.trim();
    var copiedTimer;
    shareButton.addEventListener("click", function () {
      if (navigator.share) { navigator.share({ title: title, url: link }).catch(function () {}); return; }
      navigator.clipboard.writeText(link).then(function () {
        shareButton.classList.add("copied");
        shareButton.setAttribute("aria-label", "Link copied");
        clearTimeout(copiedTimer);
        copiedTimer = setTimeout(function () {
          shareButton.classList.remove("copied");
          shareButton.setAttribute("aria-label", "Share this recipe");
        }, 2000);
      });
    });
  }

  // ---- Favourite, and how often we've cooked it (both kept in this browser) ----
  var favButton = page.querySelector(".fav-toggle");
  var syncFav = function () {
    var on = stored("fk-favs", []).indexOf(url) !== -1;
    favButton.setAttribute("aria-pressed", String(on));
    favButton.setAttribute("aria-label", on ? "Remove from favourites" : "Add to favourites");
  };
  favButton.hidden = false;
  favButton.addEventListener("click", function () {
    var favs = stored("fk-favs", []);
    var i = favs.indexOf(url);
    if (i === -1) favs.unshift(url); else favs.splice(i, 1);
    store("fk-favs", favs);
    syncFav();
    if (i === -1) { favButton.classList.remove("pop"); void favButton.offsetWidth; favButton.classList.add("pop"); }
  });
  syncFav();
  var cookedNote = page.querySelector(".cooked");
  function showCooked() {
    var c = stored("fk-cooked", {})[url];
    if (!c) return;
    var when = new Date(c.last).toLocaleDateString("en-AU", { day: "numeric", month: "short", year: "numeric" });
    cookedNote.textContent = "Cooked " + (c.n === 1 ? "once" : c.n + " times") + ", last on " + when;
    cookedNote.hidden = false;
  }
  function markCooked() {
    var all = stored("fk-cooked", {});
    var c = all[url] || { n: 0 };
    all[url] = { n: c.n + 1, last: new Date().toISOString().slice(0, 10) };
    store("fk-cooked", all);
    showCooked();
  }
  showCooked();

  // ---- Upvotes and comments (Supabase, set up by supabase/setup.sql) ----
  // build.py only adds the project's address when FEEDBACK_URL is set; if Supabase can't be
  // reached the button and comments simply stay hidden.
  (function () {
    var api = page.getAttribute("data-feedback"), key = page.getAttribute("data-feedback-key");
    if (!api || !key || !window.fetch) return;
    var recipe = url.split("/").pop().replace(/\.html$/, "");
    var headers = { apikey: key, "Content-Type": "application/json" };
    if (key.indexOf("eyJ") === 0) headers.Authorization = "Bearer " + key;  // legacy anon keys are JWTs
    function call(path, body, prefer) {
      var h = Object.assign({}, headers);
      if (prefer) h.Prefer = prefer;
      return fetch(api + "/rest/v1/" + path, { method: body ? "POST" : "GET", headers: h, body: body && JSON.stringify(body) })
        .then(function (res) {
          if (!res.ok) throw new Error("Supabase " + res.status);
          return res.status === 200 ? res.json() : null;
        });
    }
    // One vote per browser: a random id kept here and sent with each vote.
    var voter = stored("fk-voter", "");
    if (!/^[0-9a-f-]{36}$/.test(voter)) {
      voter = crypto.randomUUID ? crypto.randomUUID() : "10000000-1000-4000-8000-100000000000".replace(/[018]/g, function (c) {
        return (c ^ crypto.getRandomValues(new Uint8Array(1))[0] & 15 >> c / 4).toString(16);
      });
      store("fk-voter", voter);
    }

    var vote = page.querySelector(".upvote"), count = vote.querySelector(".upvote-count");
    function showVotes(v) {
      count.textContent = v.votes;
      vote.setAttribute("aria-pressed", String(v.mine));
      vote.setAttribute("aria-label", (v.mine ? "Take back your upvote" : "Upvote this recipe") + ", " + v.votes + (v.votes === 1 ? " vote" : " votes"));
      vote.hidden = false;
    }
    call("rpc/recipe_votes_get", { p_recipe: recipe, p_voter: voter }).then(showVotes).catch(function () {});
    vote.addEventListener("click", function () {
      var on = vote.getAttribute("aria-pressed") !== "true", n = Number(count.textContent);
      var before = { votes: n, mine: !on };
      showVotes({ votes: n + (on ? 1 : -1), mine: on });
      if (on) { vote.classList.remove("pop"); void vote.offsetWidth; vote.classList.add("pop"); }
      vote.disabled = true;
      call("rpc/recipe_votes_set", { p_recipe: recipe, p_voter: voter, p_on: on })
        .then(showVotes, function () { showVotes(before); })
        .then(function () { vote.disabled = false; });
    });

    var box = page.querySelector(".comments"), list = box.querySelector(".comment-list");
    var form = box.querySelector(".comment-form"), status = box.querySelector(".comment-status");
    function addComment(c) {
      var li = document.createElement("li"), head = document.createElement("p"), who = document.createElement("strong");
      var when = document.createElement("time"), body = document.createElement("p");
      who.textContent = c.name;
      when.dateTime = c.created_at;
      when.textContent = new Date(c.created_at).toLocaleDateString("en-AU", { day: "numeric", month: "short", year: "numeric" });
      body.textContent = c.body;
      head.className = "comment-head";
      head.append(who, when);
      li.append(head, body);
      list.append(li);
    }
    call("recipe_comments?recipe=eq." + encodeURIComponent(recipe) + "&select=name,body,created_at&order=created_at.asc")
      .then(function (rows) { rows.forEach(addComment); box.hidden = false; })
      .catch(function () {});
    form.elements.name.value = stored("fk-commenter", "");
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var name = form.elements.name.value.trim(), text = form.elements.body.value.trim();
      if (!name || !text) return;
      var done = function () {
        form.elements.body.value = "";
        status.textContent = "Thanks. It will show here once it's approved.";
      };
      if (form.elements.website.value) { done(); return; }  // filled in only by spam bots
      store("fk-commenter", name);
      var button = form.querySelector("button");
      button.disabled = true;
      status.textContent = "";
      call("recipe_comments", { recipe: recipe, name: name, body: text }, "return=minimal")
        .then(done, function () { status.textContent = "Couldn't post that. Try again in a moment."; })
        .then(function () { button.disabled = false; });
    });
  })();

  // ---- Timers ----
  var tray = null;
  var timers = [];
  var audio = null;
  function chime() {
    try {
      audio = audio || new (window.AudioContext || window.webkitAudioContext)();
      [0, 0.35, 0.7].forEach(function (t) {
        var o = audio.createOscillator(), g = audio.createGain();
        o.frequency.value = 880; o.connect(g); g.connect(audio.destination);
        g.gain.setValueAtTime(0.0001, audio.currentTime + t);
        g.gain.exponentialRampToValueAtTime(0.3, audio.currentTime + t + 0.02);
        g.gain.exponentialRampToValueAtTime(0.0001, audio.currentTime + t + 0.3);
        o.start(audio.currentTime + t); o.stop(audio.currentTime + t + 0.32);
      });
    } catch (e) { /* no sound available; the flashing timer still shows */ }
    if (navigator.vibrate) navigator.vibrate([300, 150, 300, 150, 300]);
  }
  function clock(ms) {
    var s = Math.max(0, Math.ceil(ms / 1000)), h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60);
    return (h ? h + ":" + String(m).padStart(2, "0") : m) + ":" + String(s % 60).padStart(2, "0");
  }
  function renderTimers() {
    if (!tray) {
      tray = document.createElement("div");
      tray.className = "timer-tray";
      tray.setAttribute("aria-live", "polite");
      document.body.appendChild(tray);
    }
    tray.textContent = "";
    timers.forEach(function (t) {
      var row = document.createElement("div");
      row.className = "timer" + (t.done ? " ringing" : "");
      var name = document.createElement("span"); name.textContent = t.label;
      var time = document.createElement("strong"); time.textContent = t.done ? "Done!" : clock(t.end - Date.now());
      var x = document.createElement("button"); x.type = "button"; x.textContent = t.done ? "OK" : "×";
      x.setAttribute("aria-label", "Dismiss " + t.label + " timer");
      x.addEventListener("click", function () { timers.splice(timers.indexOf(t), 1); renderTimers(); });
      row.appendChild(name); row.appendChild(time); row.appendChild(x);
      tray.appendChild(row);
    });
    tray.hidden = !timers.length;
  }
  setInterval(function () {
    if (!timers.length) return;
    timers.forEach(function (t) {
      if (!t.done && Date.now() >= t.end) { t.done = true; chime(); }
    });
    renderTimers();
  }, 1000);
  function startTimer(minutes, label) {
    timers.push({ label: label, end: Date.now() + minutes * 60000, done: false });
    renderTimers();
  }
  var DURATION = /(\d+(?:\.\d+)?[½¼¾]?|[½¼¾])(?:\s*[–-]\s*(\d+(?:\.\d+)?))?\s*(seconds?|secs?|minutes?|mins?|hours?|hrs?|hr)\b/gi;
  function durations(text) {
    var out = [], m;
    DURATION.lastIndex = 0;
    while ((m = DURATION.exec(text))) {
      var raw = m[1], frac = FRACTIONS[raw.slice(-1)] || 0;
      var n = (frac ? (parseFloat(raw.slice(0, -1)) || 0) + frac : parseFloat(raw));
      var unit = m[3].toLowerCase();
      var minutes = /^s/.test(unit) ? n / 60 : /^h/.test(unit) ? n * 60 : n;
      if (minutes > 0) out.push({ minutes: minutes, label: m[0] });
    }
    return out;
  }

  // Which ingredient group ("For the sauce") each ingredient line sits under.
  ingredients.forEach(function (li) {
    var el = li.parentNode.previousElementSibling;
    while (el && el.tagName !== "H5" && el.tagName !== "H2") el = el.previousElementSibling;
    li.setAttribute("data-group", el && el.tagName === "H5" ? el.textContent.toLowerCase() : "");
  });
  var STOP = ["for", "the", "and", "with", "to", "of", "a", "serve", "finish"];
  function words(text) {
    return text.toLowerCase().split(/[^a-zà-ÿ]+/).filter(function (w) { return w.length > 2 && STOP.indexOf(w) === -1; });
  }
  // The lines a step needs. When the same ingredient appears more than once (the
  // marinade's Shaoxing wine and the sauce's), keep the line whose amount the step
  // mentions, else the one from the group the step is about, else all of them.
  function ingredientsForStep(s) {
    var text = s.text.textContent.toLowerCase();
    var about = words(text + " " + s.stage);
    var found = ingredientsIn(s.text.textContent);
    // Lines compete when they matched the same word in the step: "the coriander"
    // could be the seeds or the fresh garnish.
    var term = function (li) { var m = patternOf(li).exec(s.text.textContent); return m ? m[0].toLowerCase() : ""; };
    var byTerm = {};
    found.forEach(function (li) { (byTerm[term(li)] = byTerm[term(li)] || []).push(li); });
    return found.filter(function (li) {
      var twins = byTerm[term(li)];
      if (twins.length < 2) return true;
      var named = twins.filter(function (t) {
        var amount = amountAndName(t.getAttribute("data-original")).amount.toLowerCase();
        return amount && amount.split(/[()]/).some(function (a) { a = a.trim(); return a && text.indexOf(a) !== -1; });
      });
      if (named.length) return named.indexOf(li) !== -1;
      var score = function (t) {
        return words(t.getAttribute("data-group")).filter(function (w) { return about.indexOf(w) !== -1; }).length;
      };
      var best = Math.max.apply(null, twins.map(score));
      return best === 0 || score(li) === best;
    });
  }

  // "125 g (4½ oz) guanciale (or pancetta...)" -> { amount: "125 g (4½ oz)", name: "guanciale" }.
  // Uses the line as currently shown, so scaled amounts come through. Prep notes after a
  // comma and bracketed alternatives are dropped to keep the chip short.
  var AMOUNT = /^((?:[\d.½¼¾⅓⅔⅛]+(?:\s*[–-]\s*[\d.½¼¾⅓⅔⅛]+)?)\s*(?:kg|g|ml|l|tsp|tbsp|cups?|cloves?|cm|sticks?|sprigs?|rashers?|bunch|head|punnet|packet|tins?|cans?)?\b(?:\s*\([^)]*[\d½¼¾⅓⅔⅛][^)]*\))?)\s+/i;
  function amountAndName(text) {
    var m = AMOUNT.exec(text);
    var amount = m ? m[1].trim() : "";
    var name = (m ? text.slice(m[0].length) : text).split(",")[0];
    name = name.replace(/\s*\((?!\s*[\d½¼¾⅓⅔⅛])[^)]*\)/g, "").trim();
    return { amount: amount, name: name };
  }

  // ---- How much? Ingredient names in the method show their amount ----
  // The first mention of each ingredient a step uses becomes a quiet link: hover (or tap on
  // a phone) for a bubble with the amount from the ingredients list, scaled with servings.
  var pop = document.createElement("div");
  pop.className = "ing-pop";
  pop.setAttribute("role", "tooltip");
  pop.id = "ing-pop";
  pop.hidden = true;
  document.body.appendChild(pop);
  var popFor = null, popScroll = 0;
  function showPop(ref) {
    var li = ingredients[parseInt(ref.getAttribute("data-ing"), 10)];
    var text = li.querySelector(".ing-text").textContent;
    var part = amountAndName(text);
    pop.textContent = "";
    var line = document.createElement("span");
    if (part.amount) {
      var b = document.createElement("b");
      b.textContent = part.amount;
      line.appendChild(b);
      line.appendChild(document.createTextNode(" " + text.slice(text.indexOf(part.amount) + part.amount.length).trim()));
    } else {
      line.textContent = text;
    }
    pop.appendChild(line);
    var group = li.getAttribute("data-group");
    if (group) {
      var small = document.createElement("small");
      small.textContent = group.charAt(0).toUpperCase() + group.slice(1);
      pop.appendChild(small);
    }
    pop.hidden = false;
    var r = ref.getBoundingClientRect(), w = pop.offsetWidth, h = pop.offsetHeight;
    var left = Math.max(8, Math.min(window.innerWidth - w - 8, r.left + r.width / 2 - w / 2));
    var above = r.top - h - 8 > 70;
    pop.style.left = left + window.scrollX + "px";
    pop.style.top = (above ? r.top - h - 8 : r.bottom + 8) + window.scrollY + "px";
    pop.classList.toggle("below", !above);
    if (popFor && popFor !== ref) popFor.setAttribute("aria-expanded", "false");
    popFor = ref;
    popScroll = window.scrollY;
    ref.setAttribute("aria-expanded", "true");
  }
  function hidePop() {
    pop.hidden = true;
    if (popFor) popFor.setAttribute("aria-expanded", "false");
    popFor = null;
  }
  // "taken" holds the words already linked in this step: a second "chicken" or "butter" isn't
  // linked again to a different ingredient.
  var POT_OF = /\b(pot|pan|saucepan|wok)\b(?: \w+)? (?:of|with) $/i;
  var bare = function (word) { return word.toLowerCase().replace(/s$/, "").replace(/e$/, ""); };  // orange, oranges; potato, potatoes
  function wrapFirst(container, rx, index, taken) {
    var walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT, {
      acceptNode: function (n) { return n.parentNode.closest(".ing-ref") ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT; }
    });
    var node;
    while ((node = walker.nextNode())) {
      var m = new RegExp(rx.source, "i").exec(node.nodeValue);
      if (!m) continue;
      // "a saucepan of water" is for boiling, not the water in the ingredients.
      if (/^water$/i.test(m[0]) && POT_OF.test(node.nodeValue.slice(0, m.index))) continue;
      if (taken) {
        var word = bare(m[0]);
        // "the flour" after "Tipo 00 flour" is that flour, not the béchamel's (but "onion" after
        // "spring onions" is a different one).
        if (taken.some(function (t) { return t === word || (word === "flour" && / flour$/.test(t)); })) return;
        taken.push(bare(m[0]));
      }
      var hit = node.splitText(m.index);
      hit.splitText(m[0].length);
      var ref = document.createElement("button");
      ref.type = "button";
      ref.className = "ing-ref";
      ref.setAttribute("data-ing", index);
      ref.setAttribute("aria-describedby", "ing-pop");
      ref.setAttribute("aria-expanded", "false");
      hit.parentNode.replaceChild(ref, hit);
      ref.appendChild(hit);
      return;
    }
  }
  // Longest match first, so "sunflower oil" is linked whole before a plain "oil" can take its last word.
  steps.forEach(function (s) {
    var text = s.text.textContent;
    var hit = function (li) { var m = patternOf(li).exec(text); return m ? m[0] : ""; };
    // Two lines matching the same words: the one whose own text has them ("coconut milk", not
    // "oil, or coconut cream"; "2 eggs", not "1 egg" for "the eggs") goes first.
    var own = function (li) { return li.getAttribute("data-original").toLowerCase().indexOf(hit(li).toLowerCase()) !== -1 ? 1 : 0; };
    var taken = [];
    ingredientsForStep(s).slice().sort(function (a, b) { return hit(b).length - hit(a).length || own(b) - own(a); })
      .forEach(function (li) { wrapFirst(s.text, patternOf(li), ingredients.indexOf(li), taken); });
  });
  var hoverable = window.matchMedia("(hover: hover) and (pointer: fine)").matches;
  [].forEach.call(methodPanel.querySelectorAll(".ing-ref"), function (ref) {
    if (hoverable) {
      ref.addEventListener("mouseenter", function () { showPop(ref); });
      ref.addEventListener("mouseleave", hidePop);
    }
    // A tap focuses the button before it clicks, so note whether it was already open first.
    var wasOpen = false;
    ref.addEventListener("pointerdown", function () { wasOpen = popFor === ref; });
    ref.addEventListener("focus", function () { showPop(ref); });
    ref.addEventListener("blur", hidePop);
    ref.addEventListener("click", function (e) {
      e.stopPropagation();  // a tap shows the amount; it doesn't highlight the whole step
      if (wasOpen && !hoverable) hidePop(); else showPop(ref);
      wasOpen = false;
    });
  });
  document.addEventListener("click", function (e) { if (popFor && !e.target.closest(".ing-ref")) hidePop(); });
  // Close once the reader has properly scrolled on, not on the nudge a tap can cause.
  window.addEventListener("scroll", function () {
    if (popFor && Math.abs(window.scrollY - popScroll) > 60) hidePop();
  }, { passive: true });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") hidePop(); });

  // ---- Step-by-step cooking view ----
  // Line icons in the same style as the rest of the site (see NAV_ICONS in build.py).
  var ICONS = {
    speaker: '<path d="M4 9.5v5h3.5L12 18V6L7.5 9.5z"/><path d="M15.5 9.5a3.5 3.5 0 0 1 0 5M18 7a7 7 0 0 1 0 10"/>',
    mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3"/>',
    close: '<path d="M6 6l12 12M18 6 6 18"/>',
    timer: '<circle cx="12" cy="13.5" r="7"/><path d="M12 13.5V10M9.5 3h5"/>',
    left: '<path d="M19 12H5M11 6l-6 6 6 6"/>',
    right: '<path d="M5 12h14M13 6l6 6-6 6"/>'
  };
  function icon(name) {
    return '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" ' +
      'stroke-linecap="round" stroke-linejoin="round">' + ICONS[name] + "</svg>";
  }
  var startButton = page.querySelector(".start-cooking");
  if (!steps.length) return;
  startButton.hidden = false;
  var view = null, at = 0, wakeLock = null, listening = false, reading = false, recognition = null;
  var Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  var canSpeak = "speechSynthesis" in window;

  // ---- Voices: use the most natural one the device has ----
  // Devices ship robotic default voices alongside much better ones (Edge's "Natural"
  // voices, Chrome's Google voices, Apple's Enhanced/Premium voices); rank and pick.
  function voiceScore(v) {
    var name = v.name.toLowerCase(), lang = (v.lang || "").toLowerCase().replace("_", "-");
    var s = 0;
    if (/natural|neural|premium|enhanced|online/.test(name)) s += 50;
    if (/google/.test(name)) s += 20;
    if (lang === "en-au") s += 30; else if (lang === "en-gb" || lang === "en-nz") s += 20; else if (lang.indexOf("en") === 0) s += 10;
    if (/compact|espeak|robot|novelty|bad news|bells|whisper|zarvox|trinoids|bubbles/.test(name)) s -= 80;
    return s;
  }
  function englishVoices() {
    if (!canSpeak) return [];
    return speechSynthesis.getVoices()
      .filter(function (v) { return /^en/i.test(v.lang || ""); })
      .sort(function (a, b) { return voiceScore(b) - voiceScore(a) || a.name.localeCompare(b.name); });
  }
  function chosenVoice() {
    var all = englishVoices();
    var saved = stored("fk-voice", "");
    return all.filter(function (v) { return v.voiceURI === saved; })[0] || all[0] || null;
  }

  function speak(text) {
    if (!canSpeak) return;
    speechSynthesis.cancel();
    var u = new SpeechSynthesisUtterance(text);
    var voice = chosenVoice();
    if (voice) { u.voice = voice; u.lang = voice.lang; } else { u.lang = "en-AU"; }
    u.rate = 0.97;
    speechSynthesis.speak(u);
  }
  function fillVoicePicker() {
    var pick = view && view.querySelector(".cv-voice-pick");
    if (!pick) return;
    var all = englishVoices(), current = chosenVoice();
    pick.textContent = "";
    all.forEach(function (v) {
      var o = document.createElement("option");
      o.value = v.voiceURI;
      o.textContent = v.name.replace(/^Microsoft /, "").replace(/ - English.*$/, "") + " (" + v.lang + ")";
      if (current && v.voiceURI === current.voiceURI) o.selected = true;
      pick.appendChild(o);
    });
    pick.hidden = !all.length;
  }
  if (canSpeak) speechSynthesis.addEventListener("voiceschanged", fillVoicePicker);
  // Keep the screen on for the whole cooking view (hands-free or not), and say so
  // only once the device has actually agreed.
  function lockScreen() {
    if (!("wakeLock" in navigator)) return;
    navigator.wakeLock.request("screen").then(function (l) {
      wakeLock = l;
      var awake = view && view.querySelector(".cv-awake");
      if (awake) awake.hidden = false;
      l.addEventListener("release", function () { if (view && document.visibilityState === "visible") lockScreen(); });
    }).catch(function () {});
  }
  function showStep(i) {
    at = Math.max(0, Math.min(steps.length - 1, i));
    var s = steps[at];
    view.querySelector(".cv-stage").textContent = s.stage;
    view.querySelector(".cv-count").textContent = "Step " + (at + 1) + " of " + steps.length;
    [].forEach.call(view.querySelectorAll(".cv-track button"), function (b, i) {
      b.classList.toggle("done", i < at);
      if (i === at) b.setAttribute("aria-current", "step"); else b.removeAttribute("aria-current");
    });
    var text = view.querySelector(".cv-text");
    text.textContent = s.text.textContent;
    // Short steps are set huge, to read from across the bench; long ones step down to fit.
    var length = s.text.textContent.length;
    text.setAttribute("data-size", length > 260 ? "long" : length > 130 ? "medium" : "short");
    text.classList.remove("enter"); void text.offsetWidth; text.classList.add("enter");
    var uses = view.querySelector(".cv-uses");
    uses.textContent = "";
    ingredientsForStep(s).forEach(function (li) {
      var part = amountAndName(li.querySelector(".ing-text").textContent);
      var chip = document.createElement("span");
      if (part.amount) {
        var b = document.createElement("b");
        b.textContent = part.amount;
        chip.appendChild(b);
        chip.appendChild(document.createTextNode(" "));
      }
      // "680 g boneless, skin-on chicken thighs" would shorten to "boneless": when the
      // short name has lost the ingredient itself, use its shopping name instead.
      var rx = patternOf(li), name = part.name;
      if (!name || (rx && !rx.test(name))) name = (li.getAttribute("data-name") || name || "").toLowerCase();
      chip.appendChild(document.createTextNode(name));
      uses.appendChild(chip);
    });
    uses.hidden = !uses.childNodes.length;
    if (window.FieldKitchenNames) FieldKitchenNames.swap(view.querySelector(".cv-body"), false);
    var timerBox = view.querySelector(".cv-timers");
    timerBox.textContent = "";
    durations(s.text.textContent).forEach(function (d) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "pill pill-outline";
      b.innerHTML = icon("timer");
      b.appendChild(document.createTextNode("Start " + d.label + " timer"));
      b.addEventListener("click", function () { startTimer(d.minutes, (s.stage ? s.stage + ": " : "") + d.label); });
      timerBox.appendChild(b);
    });
    view.querySelector(".cv-prev").disabled = at === 0;
    view.querySelector(".cv-next").innerHTML = at === steps.length - 1 ? "Finish" : "Next" + icon("right");
    if (listening || reading) speak(s.text.textContent);
  }
  function setReading(on) {
    reading = on && canSpeak;
    view.querySelector(".cv-read").setAttribute("aria-pressed", String(reading));
    if (reading) speak(steps[at].text.textContent);
    else if (canSpeak && !listening) speechSynthesis.cancel();
  }
  // "Finish" on the last step counts as having cooked it.
  function next() { if (at === steps.length - 1) { at = steps.length; markCooked(); closeView(); } else showStep(at + 1); }
  function prev() { showStep(at - 1); }
  function setListening(on) {
    listening = on && !!Recognition;
    var b = view && view.querySelector(".cv-voice");
    if (b) b.setAttribute("aria-pressed", String(listening));
    if (listening) {
      recognition = new Recognition();
      recognition.lang = "en-AU";
      recognition.continuous = true;
      recognition.interimResults = false;
      recognition.onresult = function (e) {
        var said = e.results[e.results.length - 1][0].transcript.toLowerCase();
        if (/\b(next|done|okay next)\b/.test(said)) next();
        else if (/\b(back|previous|go back)\b/.test(said)) prev();
        else if (/\b(repeat|again|what)\b/.test(said)) speak(steps[at].text.textContent);
        else if (/\btimer\b/.test(said)) { var t = view.querySelector(".cv-timers button"); if (t) t.click(); }
        else if (/\b(stop|close|exit)\b/.test(said)) closeView();
      };
      recognition.onend = function () { if (listening) { try { recognition.start(); } catch (e) {} } };
      try { recognition.start(); } catch (e) { listening = false; }
      speak(steps[at].text.textContent);
    } else if (recognition) {
      recognition.onend = null;
      try { recognition.stop(); } catch (e) {}
      recognition = null;
      if ("speechSynthesis" in window) speechSynthesis.cancel();
    }
  }
  function openView() {
    view = document.createElement("div");
    view.className = "cook-view";
    view.setAttribute("role", "dialog");
    view.setAttribute("aria-modal", "true");
    view.setAttribute("aria-label", "Cooking " + title);
    view.innerHTML =
      '<header class="cv-head"><span class="cv-title"></span>' +
      '<select class="cv-voice-pick" aria-label="Reading voice" hidden></select>' +
      '<button type="button" class="cv-read" aria-pressed="false" hidden>' + icon("speaker") + 'Read aloud</button>' +
      '<button type="button" class="cv-voice" aria-pressed="false" hidden>' + icon("mic") + 'Hands-free</button>' +
      '<button type="button" class="cv-close" aria-label="Close">' + icon("close") + '</button></header>' +
      '<ol class="cv-track" aria-label="Steps"></ol>' +
      '<div class="cv-body"><p class="cv-stage"></p><p class="cv-count"></p><p class="cv-text" aria-live="polite"></p>' +
      '<div class="cv-uses"></div><div class="cv-timers"></div></div>' +
      '<footer class="cv-foot"><button type="button" class="pill pill-outline cv-prev">' + icon("left") + 'Back</button>' +
      '<p class="cv-hint"></p><button type="button" class="pill pill-solid cv-next"></button>' +
      '<p class="cv-awake" hidden>Screen stays on while you cook</p></footer>';
    // One segment per step: see how far along you are, and tap to jump.
    var track = view.querySelector(".cv-track");
    steps.forEach(function (s, i) {
      var li = document.createElement("li");
      var b = document.createElement("button");
      b.type = "button";
      b.setAttribute("aria-label", "Go to step " + (i + 1));
      b.addEventListener("click", function () { showStep(i); });
      li.appendChild(b);
      track.appendChild(li);
    });
    view.querySelector(".cv-title").textContent = title;
    view.querySelector(".cv-hint").textContent = Recognition
      ? "Swipe, use the arrow keys, or turn on hands-free and say “next”, “back”, “repeat” or “timer”."
      : "Swipe or use the arrow keys to move between steps.";
    document.body.appendChild(view);
    document.documentElement.classList.add("cooking");
    var voice = view.querySelector(".cv-voice");
    voice.hidden = !Recognition;
    voice.addEventListener("click", function () { setListening(!listening); });
    var read = view.querySelector(".cv-read");
    read.hidden = !canSpeak;
    read.addEventListener("click", function () { setReading(!reading); });
    var pick = view.querySelector(".cv-voice-pick");
    pick.addEventListener("change", function () {
      store("fk-voice", pick.value);
      speak("This is how I'll read your recipe.");
    });
    fillVoicePicker();
    view.querySelector(".cv-close").addEventListener("click", closeView);
    view.querySelector(".cv-next").addEventListener("click", next);
    view.querySelector(".cv-prev").addEventListener("click", prev);
    var x0 = null;
    view.addEventListener("touchstart", function (e) { x0 = e.touches[0].clientX; }, { passive: true });
    view.addEventListener("touchend", function (e) {
      if (x0 === null) return;
      var dx = e.changedTouches[0].clientX - x0;
      if (Math.abs(dx) > 60) { if (dx < 0) next(); else prev(); }
      x0 = null;
    });
    lockScreen();
    var firstUndone = steps.findIndex(function (s) { return !s.li.classList.contains("done"); });
    showStep(firstUndone < 0 ? 0 : firstUndone);
    view.querySelector(".cv-next").focus();
  }
  function closeView() {
    if (!view) return;
    // Steps you've moved past count as done on the page.
    steps.slice(0, at).forEach(function (s) { setDone(s.li, true); });
    saveTicks();
    setListening(false);
    reading = false;
    if (canSpeak) speechSynthesis.cancel();
    view.remove(); view = null;
    document.documentElement.classList.remove("cooking");
    var lock = wakeLock;
    wakeLock = null;
    if (lock) lock.release();
    (startButton.getBoundingClientRect().bottom > 0 ? startButton : document.querySelector(".cook-fab") || startButton).focus();
  }
  startButton.addEventListener("click", openView);
  // On phones, a floating copy of the button once the header's own has scrolled away.
  if ("IntersectionObserver" in window) {
    var fab = document.createElement("button");
    fab.type = "button";
    fab.className = "pill pill-solid cook-fab";
    fab.innerHTML = startButton.innerHTML;
    fab.hidden = true;
    fab.addEventListener("click", openView);
    document.body.appendChild(fab);
    new IntersectionObserver(function (entries) { fab.hidden = entries[0].isIntersecting; }).observe(startButton);
  }
  document.addEventListener("keydown", function (e) {
    if (!view) return;
    if (e.key === "ArrowRight" || e.key === " ") { e.preventDefault(); next(); }
    if (e.key === "ArrowLeft") { e.preventDefault(); prev(); }
    if (e.key === "Escape") closeView();
  });
  // The browser drops the wake lock when the tab is hidden; take it back on return.
  document.addEventListener("visibilitychange", function () {
    if (view && document.visibilityState === "visible") lockScreen();
  });
})();
