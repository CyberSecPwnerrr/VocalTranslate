(function () {
  var REPO = "cybersecpwner/VocalTranslate";
  var API = "https://api.github.com/repos/" + REPO;
  var reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function compact(value) {
    try {
      return new Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 1 }).format(value);
    } catch (e) {
      return String(value);
    }
  }

  function loadStats() {
    fetch(API)
      .then(function (r) { return r.ok ? r.json() : Promise.reject(); })
      .then(function (repo) {
        document.getElementById("stat-stars").textContent = compact(repo.stargazers_count || 0);
      })
      .catch(function () {});

    fetch(API + "/releases?per_page=100")
      .then(function (r) { return r.ok ? r.json() : Promise.reject(); })
      .then(function (releases) {
        var total = 0;
        var latest = null;
        releases.forEach(function (release) {
          if (release.draft) return;
          (release.assets || []).forEach(function (asset) { total += asset.download_count || 0; });
          if (!latest && !release.prerelease) latest = release;
        });
        document.getElementById("stat-downloads").textContent = compact(total);
        if (!latest) return;
        document.getElementById("stat-version").textContent = latest.tag_name;
        var asset = (latest.assets || []).filter(function (a) { return /setup.*\.exe$/i.test(a.name); })[0];
        if (asset) {
          document.querySelectorAll("[data-download]").forEach(function (link) { link.href = asset.browser_download_url; });
          var mb = Math.round(asset.size / 1048576);
          document.getElementById("download-note").textContent = latest.tag_name + ", about " + mb + " MB.";
        }
      })
      .catch(function () {});
  }

  function sleep(ms) {
    return new Promise(function (resolve) { setTimeout(resolve, reduced ? Math.min(ms, 250) : ms); });
  }

  function makeBars(id, count) {
    var host = document.getElementById(id);
    var bars = [];
    for (var i = 0; i < count; i++) {
      var bar = document.createElement("i");
      host.appendChild(bar);
      bars.push(bar);
    }
    return bars;
  }

  var micBars = makeBars("mic-bars", 44);
  var outBars = makeBars("out-bars", 44);

  function animate(bars, seconds) {
    if (reduced) return Promise.resolve();
    return new Promise(function (resolve) {
      var end = Date.now() + seconds * 1000;
      var timer = setInterval(function () {
        var now = Date.now();
        bars.forEach(function (bar, index) {
          var wave = Math.sin(now / 130 + index * 0.55) * 0.5 + 0.5;
          var height = 4 + Math.round(wave * Math.random() * 22);
          bar.style.height = height + "px";
          bar.className = height > 8 ? "on" : "";
        });
        if (now > end) {
          clearInterval(timer);
          bars.forEach(function (bar) { bar.style.height = "4px"; bar.className = ""; });
          resolve();
        }
      }, 90);
    });
  }

  var scenes = [
    { lang: "Spanish", src: "Hola, quisiera reservar una mesa para dos.", out: "Hello, I would like to book a table for two." },
    { lang: "German", src: "Wie komme ich am schnellsten zum Bahnhof?", out: "What is the fastest way to the train station?" },
    { lang: "French", src: "Pouvez-vous m'aider avec mon ordinateur ?", out: "Can you help me with my computer?" },
    { lang: "Japanese", src: "駅はどこですか。", out: "Where is the station?" }
  ];

  var fix = {
    wrong: "Portuguese",
    right: "Spanish",
    src: "Nos vemos manana en la oficina.",
    bad: "We see each other tomorrow in the Oficina.",
    good: "See you tomorrow at the office."
  };

  var feed = document.getElementById("feed");

  function entry(lang) {
    var el = document.createElement("div");
    el.className = "entry";
    el.innerHTML =
      '<div class="top"><span class="badge"></span><span class="state"></span></div>' +
      '<div class="src"></div><div class="out"></div><div class="actions"></div>';
    el.querySelector(".badge").textContent = lang;
    feed.appendChild(el);
    while (feed.children.length > 3) feed.removeChild(feed.firstChild);
    return {
      el: el,
      badge: el.querySelector(".badge"),
      state: function (text, tone) {
        var s = el.querySelector(".state");
        s.textContent = text;
        s.className = "state" + (tone ? " " + tone : "");
      },
      src: function (text) { el.querySelector(".src").textContent = text; },
      out: function (text) { el.querySelector(".out").textContent = text; },
      actions: el.querySelector(".actions")
    };
  }

  async function typeOut(card, text) {
    if (reduced) { card.out(text); return; }
    for (var i = 1; i <= text.length; i++) {
      card.out(text.slice(0, i));
      await sleep(18);
    }
  }

  async function play(scene) {
    var card = entry("Listening");
    card.state("Listening", "warn");
    await animate(micBars, 2.2);
    card.badge.textContent = scene.lang;
    card.src(scene.src);
    card.state("Translating", "warn");
    await sleep(700);
    await typeOut(card, scene.out);
    card.state("Speaking", "good");
    await animate(outBars, 2.2);
    card.state("Done", "good");
    await sleep(900);
  }

  async function playFix() {
    var card = entry("Listening");
    card.state("Listening", "warn");
    await animate(micBars, 2);
    card.badge.textContent = fix.wrong;
    card.badge.className = "badge wrong";
    card.src(fix.src);
    card.state("Translating", "warn");
    await sleep(600);
    await typeOut(card, fix.bad);
    card.state("Done", "good");
    var chip = document.createElement("span");
    chip.className = "chip";
    chip.textContent = "Wrong language";
    card.actions.appendChild(chip);
    await sleep(1200);
    chip.className = "chip hot";
    await sleep(1000);
    chip.className = "chip";
    card.badge.textContent = fix.right + " - set by you";
    card.badge.className = "badge";
    card.state("Translating", "warn");
    card.out("");
    await sleep(700);
    await typeOut(card, fix.good);
    card.state("Speaking", "good");
    await animate(outBars, 2);
    card.state("Done", "good");
    await sleep(2200);
  }

  async function loop() {
    var index = 0;
    while (true) {
      await play(scenes[index % scenes.length]);
      index++;
      if (index % 3 === 0) await playFix();
    }
  }

  loadStats();
  loop();
})();
