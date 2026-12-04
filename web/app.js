(function () {
  var REPO = "cybersecpwnerrr/VocalTranslate";
  var API = "https://api.github.com/repos/" + REPO;
  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function $(id) { return document.getElementById(id); }
  function all(selector) { return Array.prototype.slice.call(document.querySelectorAll(selector)); }

  function el(tag, text, className) {
    var node = document.createElement(tag);
    if (text) node.textContent = text;
    if (className) node.className = className;
    return node;
  }

  function press(buttons, active) {
    buttons.forEach(function (button) { button.setAttribute("aria-pressed", String(button === active)); });
  }

  function compact(value) {
    return new Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 1 }).format(value);
  }

  function day(value) {
    return new Date(value).toLocaleDateString("en", { day: "numeric", month: "short", year: "numeric" });
  }

  var themes = [
    { id: "classic", name: "Classic", color: "#2b3be0", dots: ["#2b3be0", "#ffd43b", "#ff9fc8"] },
    { id: "dark", name: "Dark", color: "#1f2a9e", dots: ["#1f2a9e", "#ffd43b", "#ff9fc8"] },
    { id: "sunset", name: "Sunset", color: "#b92d17", dots: ["#b92d17", "#ffbe3b", "#ff8fa8"] },
    { id: "forest", name: "Forest", color: "#1f6b4a", dots: ["#1f6b4a", "#f4d35e", "#a6e3b4"] },
    { id: "neon", name: "Neon", color: "#5b21d6", dots: ["#5b21d6", "#3dffc0", "#ff4fd8"] }
  ];
  var palette = { pink: "#ff9fc8", sun: "#ffd43b", ink: "#10112a", ink4: "#34376d", inkWire: "#3b3e70", inkBar: "#4a4d7c", mute: "#a9acd0" };
  var simReady = false;
  var themeRoot = document.documentElement;
  var themeTimer = 0;
  var themeBox = $("theme");
  var themeToggle = $("theme-btn");
  var themeMenu = $("theme-menu");

  function swatch(theme) {
    return "conic-gradient(" + theme.dots[0] + " 0 33.3%, " + theme.dots[1] + " 33.3% 66.6%, " + theme.dots[2] + " 66.6% 100%)";
  }

  function readPalette() {
    var style = getComputedStyle(themeRoot);
    function value(name, fallback) { return style.getPropertyValue(name).trim() || fallback; }
    palette.pink = value("--pink", palette.pink);
    palette.sun = value("--sun", palette.sun);
    palette.ink = value("--ink", palette.ink);
    palette.ink4 = value("--ink-4", palette.ink4);
    palette.inkWire = value("--ink-wire", palette.inkWire);
    palette.inkBar = value("--ink-bar", palette.inkBar);
    palette.mute = value("--mute", palette.mute);
  }

  var themeButtons = themes.map(function (theme) {
    var button = el("button");
    var dot = el("span", "", "dot");
    button.type = "button";
    button.setAttribute("aria-pressed", "false");
    dot.setAttribute("aria-hidden", "true");
    dot.style.background = swatch(theme);
    button.appendChild(dot);
    button.appendChild(document.createTextNode(theme.name));
    button.addEventListener("click", function () { applyTheme(theme.id, true); });
    themeMenu.appendChild(button);
    return button;
  });

  function applyTheme(id, animate) {
    var theme = themes.filter(function (item) { return item.id === id; })[0] || themes[0];
    if (animate && !reduced) {
      themeRoot.classList.add("theme-anim");
      clearTimeout(themeTimer);
      themeTimer = setTimeout(function () { themeRoot.classList.remove("theme-anim"); }, 600);
    }
    themeRoot.setAttribute("data-theme", theme.id);
    document.querySelector('meta[name="theme-color"]').setAttribute("content", theme.color);
    themeToggle.firstElementChild.style.background = swatch(theme);
    press(themeButtons, themeButtons[themes.indexOf(theme)]);
    readPalette();
    if (simReady) renderSim();
    if (animate) {
      try { localStorage.setItem("vt-theme", theme.id); } catch (error) {}
    }
  }

  function setMenu(open) {
    themeBox.classList.toggle("open", open);
    themeToggle.setAttribute("aria-expanded", String(open));
  }

  themeToggle.addEventListener("click", function () { setMenu(!themeBox.classList.contains("open")); });
  document.addEventListener("click", function (event) {
    if (!themeBox.contains(event.target)) setMenu(false);
  });
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && themeBox.classList.contains("open")) {
      setMenu(false);
      themeToggle.focus();
    }
  });

  var storedTheme = null;
  try { storedTheme = localStorage.getItem("vt-theme"); } catch (error) {}
  applyTheme(storedTheme, false);

  all("img.logo").forEach(function (img) {
    function drop() {
      if (img.classList.contains("invert")) img.remove();
      else img.replaceWith(el("span", img.parentNode.textContent.trim().charAt(0), "letter"));
    }
    if (img.complete && !img.naturalWidth) drop();
    else img.addEventListener("error", drop);
  });

  $("stars-chart").addEventListener("error", function () {
    this.parentNode.textContent = "The chart didn't load. Open star history in a new page.";
  });

  var scenes = [
    { lang: "Spanish", code: "es", src: "Hola, quisiera reservar una mesa para dos.", out: "Hello, I would like to book a table for two." },
    { lang: "German", code: "de", src: "Wie komme ich am schnellsten zum Bahnhof?", out: "What is the fastest way to the train station?" },
    { lang: "French", code: "fr", src: "Pouvez-vous m'aider avec mon ordinateur ?", out: "Can you help me with my computer?" },
    { lang: "Japanese", code: "ja", src: "駅はどこですか。", out: "Where is the station?" }
  ];

  var current = 0;
  var run = 0;
  var energy = reduced ? 0.6 : 1;
  var autoPlay = !reduced;
  var analyser = null;
  var micStream = null;
  var audio = null;

  var picker = $("picker");
  var sceneButtons = scenes.map(function (scene, index) {
    var button = el("button", scene.lang);
    button.type = "button";
    button.setAttribute("aria-pressed", String(index === 0));
    button.addEventListener("click", function () {
      autoPlay = false;
      show(index);
    });
    picker.appendChild(button);
    return button;
  });

  function wait(ms) { return new Promise(function (resolve) { setTimeout(resolve, ms); }); }

  async function type(node, text, id, speed) {
    var letters = Array.from(text);
    if (reduced) { node.textContent = text; return; }
    for (var i = 1; i <= letters.length; i++) {
      if (id !== run) return;
      node.textContent = letters.slice(0, i).join("");
      await wait(speed);
    }
  }

  function state(text, level, busy) {
    $("node-state").textContent = text;
    $("node").classList.toggle("busy", busy);
    energy = level;
  }

  async function show(index) {
    var id = ++run;
    var scene = scenes[index];
    current = index;
    press(sceneButtons, sceneButtons[index]);
    $("you-lang").textContent = scene.lang;
    $("you-text").lang = scene.code;
    $("them-text").textContent = "";
    state("Listening", 1, false);
    await type($("you-text"), scene.src, id, 34);
    if (id !== run) return;
    state("Translating", 0.25, true);
    await wait(reduced ? 0 : 850);
    if (id !== run) return;
    state("Speaking", 0.85, false);
    await type($("them-text"), scene.out, id, 26);
    if (id !== run) return;
    await wait(2600);
    if (id !== run) return;
    state("Ready", 0.3, false);
    if (autoPlay && !document.hidden) show((index + 1) % scenes.length);
  }

  document.addEventListener("visibilitychange", function () {
    if (!document.hidden && autoPlay) show(current);
  });

  $("speak").addEventListener("click", function () {
    if (!window.speechSynthesis) {
      $("hint").textContent = "This browser can't read text aloud.";
      return;
    }
    autoPlay = false;
    run++;
    var scene = scenes[current];
    $("you-text").textContent = scene.src;
    $("them-text").textContent = scene.out;
    window.speechSynthesis.cancel();
    var line = new SpeechSynthesisUtterance(scene.out);
    line.lang = "en-US";
    line.onstart = function () { state("Speaking", 1, false); };
    line.onend = line.onerror = function () { state("Ready", 0.3, false); };
    window.speechSynthesis.speak(line);
    $("hint").textContent = "You're hearing your browser's voice, not one of the app's voices.";
  });

  function stopMic() {
    if (micStream) micStream.getTracks().forEach(function (track) { track.stop(); });
    if (audio) audio.close();
    micStream = analyser = audio = null;
    $("mic").setAttribute("aria-pressed", "false");
    $("mic").textContent = "Move the wave with your mic";
  }

  $("mic").addEventListener("click", async function () {
    if (micStream) { stopMic(); return; }
    try {
      micStream = await navigator.mediaDevices.getUserMedia({ audio: true });
      audio = new (window.AudioContext || window.webkitAudioContext)();
      analyser = audio.createAnalyser();
      analyser.fftSize = 512;
      audio.createMediaStreamSource(micStream).connect(analyser);
      this.setAttribute("aria-pressed", "true");
      this.textContent = "Turn the mic off";
      $("hint").textContent = "Say something. The sound stays in this tab and isn't recorded or translated.";
    } catch (error) {
      stopMic();
      $("hint").textContent = "The mic didn't open. Allow microphone access in your browser, then try again.";
    }
  });

  var canvas = $("wave");
  var context = canvas.getContext("2d");
  var samples = new Uint8Array(512);
  var smooth = 0.5;
  var waveVisible = true;

  function draw(time) {
    var ratio = window.devicePixelRatio || 1;
    var width = canvas.clientWidth;
    var height = canvas.clientHeight;
    if (canvas.width !== Math.round(width * ratio) || canvas.height !== Math.round(height * ratio)) {
      canvas.width = Math.round(width * ratio);
      canvas.height = Math.round(height * ratio);
    }
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
    context.clearRect(0, 0, width, height);
    var target = energy;
    if (analyser) {
      analyser.getByteTimeDomainData(samples);
      var sum = 0;
      for (var i = 0; i < samples.length; i++) sum += Math.pow((samples[i] - 128) / 128, 2);
      target = Math.min(1.35, Math.sqrt(sum / samples.length) * 9 + 0.05);
    }
    smooth += (target - smooth) * 0.09;
    var vertical = window.matchMedia("(max-width: 1000px)").matches;
    var length = vertical ? height : width;
    var cross = vertical ? width : height;
    var strands = [[1, 6, 0], [0.65, 2, 1.9], [0.4, 2, 4.1]];
    var gradient = vertical ? context.createLinearGradient(0, 0, 0, height) : context.createLinearGradient(0, 0, width, 0);
    gradient.addColorStop(0, palette.pink);
    gradient.addColorStop(0.45, palette.pink);
    gradient.addColorStop(0.55, palette.sun);
    gradient.addColorStop(1, palette.sun);
    context.strokeStyle = gradient;
    context.lineCap = "round";
    strands.forEach(function (strand) {
      context.beginPath();
      context.lineWidth = strand[1];
      context.globalAlpha = strand[1] > 3 ? 1 : 0.55;
      for (var p = 0; p <= length; p += 3) {
        var t = p / length;
        var envelope = Math.sin(Math.PI * t);
        var wave = Math.sin(t * 34 - time / 190 + strand[2]) * 0.65 + Math.sin(t * 13 - time / 310 + strand[2] * 2) * 0.35;
        var offset = cross / 2 + wave * envelope * smooth * strand[0] * Math.min(cross * 0.4, 90);
        var x = vertical ? offset : p;
        var y = vertical ? p : offset;
        if (p === 0) context.moveTo(x, y); else context.lineTo(x, y);
      }
      context.stroke();
    });
    context.globalAlpha = 1;
  }

  function frame(time) {
    if (waveVisible) draw(reduced && !analyser ? 0 : time);
    requestAnimationFrame(frame);
  }

  new IntersectionObserver(function (entries) { waveVisible = entries[0].isIntersecting; }).observe(canvas);

  all(".track").forEach(function (track) {
    var words = track.dataset.words.split(",");
    words.concat(words).forEach(function (word) { track.appendChild(el("span", word)); });
  });

  var meters = [$("level"), $("level2")].map(function (host) {
    var bars = [];
    for (var i = 0; i < 30; i++) bars.push(host.appendChild(el("i")));
    return bars;
  });

  function tickMeters() {
    var now = Date.now();
    meters.forEach(function (bars, m) {
      bars.forEach(function (bar, i) {
        var value = Math.abs(Math.sin(now / 310 + i * 0.47 + m * 2) * Math.sin(now / 790 + i * 0.13));
        bar.style.transform = "scaleY(" + (0.1 + value * 0.9).toFixed(2) + ")";
      });
    });
  }

  tickMeters();
  if (!reduced) setInterval(tickMeters, 130);

  var chunks = $("chunks");
  for (var c = 0; c < 44; c++) {
    var chunk = chunks.appendChild(el("i"));
    var quiet = c > 19 && c < 27;
    chunk.style.height = (quiet ? 6 : 24 + Math.abs(Math.sin(c * 1.7)) * 76) + "%";
    chunk.style.animationDelay = -(c % 9) / 11 + "s";
    if (quiet) chunk.className = "quiet";
  }

  var appButtons = all(".app-list button");
  appButtons.forEach(function (button) {
    button.addEventListener("click", function () {
      press(appButtons, button);
      $("device-app").textContent = button.dataset.app;
      $("device-place").textContent = button.dataset.place;
      var device = $("device");
      device.classList.remove("swap");
      void device.offsetWidth;
      device.classList.add("swap");
    });
  });

  var steps = all(".step");

  function onScroll() {
    document.querySelector(".nav").classList.toggle("scrolled", window.scrollY > 10);
    var line = window.innerHeight * (window.innerWidth <= 700 ? 0.72 : 0.55);
    var active = 0;
    steps.forEach(function (step, index) {
      if (step.getBoundingClientRect().top < line) active = index;
    });
    steps.forEach(function (step, index) {
      step.classList.toggle("active", index === active);
      step.classList.toggle("passed", index < active);
    });
    $("screen").dataset.view = active;
  }

  window.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("resize", onScroll);

  var fixed = false;
  $("fix-btn").addEventListener("click", async function () {
    var button = this;
    var box = button.parentNode;
    fixed = !fixed;
    button.disabled = true;
    box.classList.toggle("done", fixed);
    $("fix-tag").textContent = fixed ? "Spanish, set by you" : "Heard as Portuguese";
    var text = fixed ? "See you tomorrow at the office." : "We see each other tomorrow in the Oficina.";
    var out = $("fix-out");
    if (!reduced) {
      for (var i = 1; i <= text.length; i++) {
        out.textContent = text.slice(0, i);
        await wait(20);
      }
    }
    out.textContent = text;
    button.textContent = fixed ? "Show the wrong guess again" : "It was Spanish";
    button.disabled = false;
  });

  var voiceTypes = all(".switch button");
  voiceTypes.forEach(function (button) {
    button.addEventListener("click", function () {
      press(voiceTypes, button);
      $("leaves").textContent = button.dataset.voice === "local" ? "Nothing leaves your PC." : "Only the finished sentence goes to the voice you pick.";
    });
  });

  var voices = [
    ["Custom and cloned voices, fast", "Yes", "Yes"],
    ["Very natural voices", "Yes", "Yes"],
    ["Simple setup, self-hosted servers too", "Yes", "Yes"],
    ["Privacy, offline use, zero cost", "No", "No"]
  ];
  var voiceButtons = all(".voice-list button");
  voiceButtons.forEach(function (button) {
    button.addEventListener("click", function () {
      var voice = voices[Number(button.dataset.i)];
      press(voiceButtons, button);
      $("voice-good").textContent = voice[0];
      $("voice-net").textContent = voice[1];
      $("voice-key").textContent = voice[2];
    });
  });

  var counter = new IntersectionObserver(function (entries) {
    entries.forEach(function (entry) {
      if (!entry.isIntersecting || reduced) return;
      counter.unobserve(entry.target);
      var end = Number(entry.target.dataset.count);
      var start = null;
      requestAnimationFrame(function step(time) {
        start = start || time;
        var progress = Math.min(1, (time - start) / 1100);
        entry.target.textContent = Math.round(end * (1 - Math.pow(1 - progress, 3)));
        if (progress < 1) requestAnimationFrame(step);
      });
    });
  }, { threshold: 0.8 });
  all("[data-count]").forEach(function (node) { counter.observe(node); });

  function get(path) {
    var key = "vt:" + path;
    try {
      var saved = JSON.parse(sessionStorage.getItem(key));
      if (saved && Date.now() - saved.at < 600000) return Promise.resolve(saved.data);
    } catch (error) {}
    return fetch(API + path).then(function (response) {
      if (!response.ok) return Promise.reject(new Error(String(response.status)));
      return response.json().then(function (data) {
        try { sessionStorage.setItem(key, JSON.stringify({ at: Date.now(), data: data })); } catch (error) {}
        return data;
      });
    });
  }

  function link(text, href) {
    var a = el("a", text);
    a.href = href;
    return a;
  }

  function fill(id, items, emptyText) {
    var host = $(id);
    host.textContent = "";
    if (!items.length) items = [el("li", emptyText, "empty")];
    items.forEach(function (item) { host.appendChild(item); });
  }

  function showReleases(releases) {
    var published = releases.filter(function (r) { return !r.draft; });
    var counted = published.map(function (release) {
      var total = (release.assets || []).reduce(function (sum, asset) { return sum + (asset.download_count || 0); }, 0);
      return { release: release, total: total };
    });
    var sum = counted.reduce(function (acc, item) { return acc + item.total; }, 0);
    var max = Math.max.apply(null, counted.map(function (item) { return item.total; }).concat(1));
    $("stat-downloads").textContent = compact(sum);
    fill("releases", counted.slice(0, 6).map(function (item) {
      var row = el("li");
      var bar = el("div", "", "bar");
      var inner = bar.appendChild(el("i"));
      row.appendChild(link(item.release.tag_name, item.release.html_url));
      row.appendChild(bar);
      row.appendChild(el("span", compact(item.total)));
      setTimeout(function () { inner.style.width = (item.total / max * 100) + "%"; }, 120);
      return row;
    }), "No releases published yet.");
    var latest = published.filter(function (r) { return !r.prerelease; })[0];
    if (!latest) return;
    $("stat-version").textContent = latest.tag_name;
    var asset = (latest.assets || []).filter(function (a) { return /setup.*\.exe$/i.test(a.name); })[0];
    if (asset) {
      all("[data-download]").forEach(function (a) { a.href = asset.browser_download_url; });
      $("download-note").textContent = latest.tag_name + ", about " + Math.round(asset.size / 1048576) + " MB.";
    }
  }

  function showCommits(commits) {
    fill("commits", commits.slice(0, 5).map(function (item) {
      var row = el("li");
      row.appendChild(link(item.commit.message.split("\n")[0], item.html_url));
      row.appendChild(el("small", item.commit.author.name + ", " + day(item.commit.author.date)));
      return row;
    }), "No commits to show.");
  }

  function showPeople(people) {
    if (!people.length) return;
    var rows = people.slice(0, 6).map(function (person) {
      var row = el("li");
      var img = row.appendChild(el("img"));
      img.src = person.avatar_url;
      img.alt = "";
      row.appendChild(link(person.login, person.html_url));
      return row;
    });
    var listed = people.map(function (p) { return p.login.toLowerCase(); });
    all("#people li").forEach(function (row) {
      if (listed.indexOf(row.textContent.trim().toLowerCase()) === -1) rows.push(row);
    });
    fill("people", rows, "");
  }

  function showLanguages(languages) {
    var names = Object.keys(languages);
    var total = names.reduce(function (sum, name) { return sum + languages[name]; }, 0);
    var colors = ["var(--sun)", "var(--pink)", "#6f7dff", "#8ee6c0", "#ffffff"];
    var bar = $("langbar");
    bar.textContent = "";
    fill("legend", names.slice(0, 5).map(function (name, index) {
      var share = languages[name] / total * 100;
      var part = bar.appendChild(el("i"));
      part.style.width = share + "%";
      part.style.background = colors[index];
      var row = el("li");
      row.appendChild(el("i")).style.background = colors[index];
      row.appendChild(document.createTextNode(name + " " + share.toFixed(1) + "%"));
      return row;
    }), "GitHub lists no languages.");
  }

  function loadGitHub() {
    var jobs = [
      get("").then(function (repo) {
        $("stat-stars").textContent = compact(repo.stargazers_count || 0);
        $("stat-issues").textContent = compact(repo.open_issues_count || 0);
      }),
      get("/releases?per_page=100").then(showReleases),
      get("/commits?per_page=5").then(showCommits),
      get("/contributors?per_page=6").then(showPeople),
      get("/languages").then(showLanguages)
    ];
    Promise.allSettled(jobs).then(function (results) {
      var failed = results.filter(function (r) { return r.status === "rejected"; }).length;
      $("gh-note").textContent = failed === 0 ? "Live from the GitHub API." : failed === results.length ? "GitHub data didn't load. Open the repository to see it, or reload in a few minutes." : "Some GitHub data didn't load. Reload in a few minutes.";
    });
  }

  function showRoadmap(items) {
    fill("roadmap", items.map(function (item) {
      var row = el("li");
      row.appendChild(el("strong", "Version " + item.version));
      row.appendChild(el("span", item.title));
      row.appendChild(el("small", item.eta.charAt(0).toUpperCase() + item.eta.slice(1)));
      return row;
    }), "More Ideas Soon....");
  }

  function loadRoadmap() {
    fetch("news.json")
      .then(function (r) { return r.ok ? r.json() : Promise.reject(); })
      .then(function (data) { showRoadmap(data.upcoming || []); })
      .catch(function () { showRoadmap([]); });
  }

  var stages = [
    { tab: "Listen", title: "Your mic is listening", text: "Audio comes in from the microphone you already use. A small voice detector watches it for speech.", input: "Sound from your mic", output: "A live audio stream", where: "On your PC" },
    { tab: "Cut", title: "Sentences are cut out", text: "When you pause, the detector closes the sentence. Silence is ignored, so only speech moves on.", input: "The audio stream", output: "One clip per sentence", where: "On your PC" },
    { tab: "Understand", title: "Whisper writes it down", text: "The Whisper model turns the clip into text and works out which language you spoke. If it guesses wrong, you can correct it.", input: "A sentence clip", output: "Text and a language", where: "On your PC" },
    { tab: "Translate", title: "Argos translates it", text: "Argos Translate converts the text into your target language, with no account and no rate limits.", input: "Text in your language", output: "Text in theirs", where: "On your PC" },
    { tab: "Voice", title: "Your chosen voice says it", text: "The translated sentence becomes speech. Piper does this locally. Fish Audio, ElevenLabs and OpenAI compatible voices do it through their service.", input: "Translated text", output: "Spoken audio", where: "Your PC or the online voice" },
    { tab: "Deliver", title: "Your app hears it", text: "The speech plays into the virtual microphone. Discord, Teams, Zoom, OBS or your game picks it up as mic input.", input: "Spoken audio", output: "Sound in your call", where: "Virtual mic on your PC" }
  ];
  var sourceWords = ["Nos", "vemos", "mañana", "en", "la", "oficina."];
  var targetWords = ["See", "you", "tomorrow", "at", "the", "office."];
  var simCanvas = $("sim-canvas");
  var simContext = simCanvas.getContext("2d");
  var simTime = 0;
  var simPlaying = !reduced;
  var simVisible = false;
  var simSlow = false;
  var simStage = -1;
  var simLast = null;

  function makeLine(label, words, className) {
    var line = $("sim-layer").appendChild(el("div", "", "sim-line"));
    line.appendChild(el("b", label));
    return { line: line, words: words.map(function (word) { return line.appendChild(el("span", word, className)); }) };
  }

  var heard = makeLine("Heard: Spanish", sourceWords, "word");
  var said = makeLine("Translated: English", targetWords, "word sun-word");

  var simTabs = stages.map(function (stage, index) {
    var button = $("sim-tabs").appendChild(el("button", stage.tab));
    button.type = "button";
    button.appendChild(el("i"));
    button.addEventListener("click", function () {
      setPlaying(false);
      simTime = (index + 0.85) / stages.length;
      renderSim();
    });
    return button;
  });

  function setPlaying(value) {
    simPlaying = value;
    $("sim-play").textContent = value ? "Pause" : "Play";
  }

  function clamp(value) { return Math.max(0, Math.min(1, value)); }

  function pill(x, y, w, h, color) {
    simContext.fillStyle = color;
    simContext.beginPath();
    if (simContext.roundRect) simContext.roundRect(x, y, w, h, Math.min(w, h) / 2);
    else simContext.rect(x, y, w, h);
    simContext.fill();
  }

  function label(text, x, y, color, size) {
    simContext.fillStyle = color;
    simContext.font = "700 " + (size || 14) + "px 'Instrument Sans', Inter, sans-serif";
    simContext.textAlign = "center";
    simContext.textBaseline = "middle";
    simContext.fillText(text, x, y);
  }

  function bars(width, middle, reveal, cut, color, tall) {
    var count = Math.floor((width - 48) / 9);
    for (var i = 0; i < count; i++) {
      var t = i / count;
      if (t > reveal) break;
      var speech = t > 0.18 && t < 0.82;
      var shape = Math.abs(Math.sin(i * 1.73) * 0.6 + Math.sin(i * 0.41) * 0.4);
      var h = speech ? 10 + shape * tall : 5;
      simContext.globalAlpha = !speech ? 1 - cut * 0.8 : 1;
      pill(24 + i * 9, middle - h / 2, 5, h, speech ? color : palette.inkBar);
    }
    simContext.globalAlpha = 1;
  }

  function renderSim() {
    var ratio = window.devicePixelRatio || 1;
    var width = simCanvas.clientWidth;
    var height = simCanvas.clientHeight;
    if (simCanvas.width !== Math.round(width * ratio) || simCanvas.height !== Math.round(height * ratio)) {
      simCanvas.width = Math.round(width * ratio);
      simCanvas.height = Math.round(height * ratio);
    }
    simContext.setTransform(ratio, 0, 0, ratio, 0, 0);
    simContext.clearRect(0, 0, width, height);
    var position = Math.min(simTime * stages.length, stages.length - 0.001);
    var index = Math.floor(position);
    var progress = clamp((position - index) / 0.8);
    var middle = index < 2 ? height / 2 : 80;

    if (index === 0) {
      bars(width, middle, progress, 0, palette.pink, 120);
      pill(24 + progress * (width - 52), middle - 100, 4, 200, palette.sun);
      label("Microphone input", width / 2, 40, "#ffffff", 18);
    } else if (index === 1) {
      bars(width, middle, 1, progress, palette.pink, 120);
      var left = 24 + (width - 48) * 0.17;
      var span = (width - 48) * 0.66;
      simContext.strokeStyle = palette.sun;
      simContext.lineWidth = 4;
      simContext.strokeRect(width / 2 - span * progress / 2, middle - 90, span * progress, 180);
      label("One sentence", width / 2, middle - 120, palette.sun, 18);
      label("silence", left / 2 + 8, middle + 120, palette.mute);
      label("silence", width - left / 2 - 8, middle + 120, palette.mute);
    } else if (index === 2 || index === 3) {
      bars(width, middle, 1, 1, palette.pink, 70);
      if (index === 2) pill(24 + progress * (width - 52), 30, 4, 100, palette.sun);
      label(index === 2 ? "Reading the clip" : "Text goes to the translator", width / 2, 160, palette.mute);
    } else if (index === 4) {
      bars(width, middle, progress, 1, palette.sun, 90);
      label("New speech in the voice you picked", width / 2, 160, palette.mute);
    } else {
      var apps = ["Discord", "Teams", "Zoom", "OBS", "Game"];
      var hubY = height * 0.3;
      var endY = height * 0.74;
      apps.forEach(function (name, i) {
        var x = width * (0.1 + i * 0.2);
        simContext.strokeStyle = i === 0 ? palette.sun : palette.inkWire;
        simContext.lineWidth = 3;
        simContext.beginPath();
        simContext.moveTo(width / 2, hubY);
        simContext.bezierCurveTo(width / 2, height * 0.55, x, height * 0.48, x, endY);
        simContext.stroke();
        pill(x - Math.min(36, width * 0.09), endY, Math.min(72, width * 0.18), 40, i === 0 ? palette.sun : palette.ink4);
        label(name, x, endY + 20, i === 0 ? palette.ink : "#ffffff", width < 420 ? 11 : 14);
      });
      for (var d = 0; d < 4; d++) {
        var u = (progress * 2 + d / 4) % 1;
        var v = 1 - u;
        var x0 = width * 0.1;
        var px = v * v * v * width / 2 + 3 * v * v * u * width / 2 + 3 * v * u * u * x0 + u * u * u * x0;
        var py = v * v * v * hubY + 3 * v * v * u * height * 0.55 + 3 * v * u * u * height * 0.48 + u * u * u * endY;
        pill(px - 7, py - 7, 14, 14, palette.pink);
      }
      pill(width / 2 - 100, hubY - 54, 200, 54, "#ffffff");
      label("Virtual microphone", width / 2, hubY - 27, palette.ink, 16);
      label("Example: Discord is set to use it", width / 2, height - 28, palette.mute);
    }

    heard.line.hidden = index < 2 || index > 3;
    said.line.hidden = index < 3 || index > 4;
    heard.words.forEach(function (word, i) { word.classList.toggle("on", index > 2 || (index === 2 && progress > i / 7)); });
    said.words.forEach(function (word, i) { word.classList.toggle("on", index > 3 || (index === 3 && progress > i / 7)); });

    simTabs.forEach(function (tab, i) {
      tab.lastChild.style.transform = "scaleX(" + clamp(position - i) + ")";
    });
    $("sim-range").value = Math.round(simTime * 1000);
    if (index !== simStage) {
      simStage = index;
      var stage = stages[index];
      press(simTabs, simTabs[index]);
      $("sim-title").textContent = stage.title;
      $("sim-text").textContent = stage.text;
      $("sim-in").textContent = stage.input;
      $("sim-out").textContent = stage.output;
      $("sim-where").textContent = stage.where;
    }
  }

  function simFrame(time) {
    if (simLast !== null && simPlaying && simVisible) {
      simTime += Math.min(time - simLast, 50) / (simSlow ? 48000 : 24000);
      if (simTime >= 1) simTime = 0;
    }
    simLast = time;
    if (simVisible) renderSim();
    requestAnimationFrame(simFrame);
  }

  $("sim-play").addEventListener("click", function () { setPlaying(!simPlaying); });
  $("sim-speed").addEventListener("click", function () {
    simSlow = !simSlow;
    this.setAttribute("aria-pressed", String(simSlow));
  });
  $("sim-range").addEventListener("input", function () {
    setPlaying(false);
    simTime = Math.min(this.value / 1000, 0.999);
    renderSim();
  });
  new IntersectionObserver(function (entries) { simVisible = entries[0].isIntersecting; }).observe($("sim"));
  window.addEventListener("resize", renderSim);
  setPlaying(simPlaying);
  renderSim();
  simReady = true;
  requestAnimationFrame(simFrame);

  var pathMode = "local";
  var pathStep = 0;
  var pathButtons = all("[data-path]");
  var routeNodes = all(".route li");

  function paintPath() {
    routeNodes.forEach(function (node, i) { node.classList.toggle("lit-node", i === pathStep); });
    var sending = pathMode === "online" && pathStep === 4;
    $("cloud").classList.toggle("receiving", sending);
    $("cloud-text").textContent = pathMode === "local" ? "Not used. Nothing is sent." : sending ? "Receiving the translated sentence and returning speech." : "Waits for the translated sentence. Your mic audio is not sent.";
  }

  pathButtons.forEach(function (button) {
    button.addEventListener("click", function () {
      press(pathButtons, button);
      pathMode = button.dataset.path;
      $("map").dataset.mode = pathMode;
      $("voice-node").textContent = pathMode === "local" ? "Piper voice" : "Online voice";
      $("voice-node-sub").textContent = pathMode === "local" ? "speech made here" : "asks the service";
      pathStep = 4;
      paintPath();
    });
  });
  paintPath();
  if (!reduced) setInterval(function () { pathStep = (pathStep + 1) % routeNodes.length; paintPath(); }, 1400);

  var setupButtons = all("#setup-list button");
  var panes = all(".pane");
  setupButtons.forEach(function (button, index) {
    button.addEventListener("click", function () {
      press(setupButtons, button);
      panes.forEach(function (pane, i) { pane.classList.toggle("on", i === index); });
    });
  });

  var category = "all";
  var catButtons = all(".faq-cats button");
  var groups = all(".faq-group");

  function filterFaq() {
    var query = $("faq-search").value.trim().toLowerCase();
    var shown = 0;
    groups.forEach(function (group) {
      var inCategory = category === "all" || group.dataset.group === category;
      var count = 0;
      Array.prototype.forEach.call(group.querySelectorAll("details"), function (item) {
        var match = inCategory && item.textContent.toLowerCase().indexOf(query) !== -1;
        item.hidden = !match;
        if (match) count++;
      });
      group.hidden = count === 0;
      shown += count;
    });
    $("faq-count").textContent = shown === 1 ? "1 answer" : shown + " answers";
    $("faq-none").hidden = shown !== 0;
  }

  catButtons.forEach(function (button) {
    button.addEventListener("click", function () {
      press(catButtons, button);
      category = button.dataset.cat;
      filterFaq();
    });
  });
  $("faq-search").addEventListener("input", filterFaq);
  filterFaq();

  var scrollBar = $("progress");
  var topButton = $("to-top");

  function track() {
    var max = document.documentElement.scrollHeight - window.innerHeight;
    var ratio = max > 0 ? Math.min(1, window.scrollY / max) : 0;
    scrollBar.style.transform = "scaleX(" + ratio.toFixed(4) + ")";
    topButton.classList.toggle("show", window.scrollY > 700);
  }

  window.addEventListener("scroll", track, { passive: true });
  window.addEventListener("resize", track);
  topButton.addEventListener("click", function () {
    window.scrollTo({ top: 0, behavior: reduced ? "auto" : "smooth" });
  });
  track();

  if (!reduced && "IntersectionObserver" in window) {
    var revealer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        entry.target.classList.add("in");
        revealer.unobserve(entry.target);
      });
    }, { threshold: 0.08 });
    all(".section h2, .section .big, .tile, .panel, .path, .pc, .cloud, .device, .voice-card, .setup-stage, .table-wrap, .gh-stats > div, .sim, .gh-actions, .final h2, .final > p").forEach(function (node) {
      var place = Array.prototype.indexOf.call(node.parentNode.children, node);
      node.style.setProperty("--d", (place % 4) * 0.08 + "s");
      node.classList.add("reveal");
      revealer.observe(node);
    });
  }

  onScroll();
  requestAnimationFrame(frame);
  show(0);
  loadGitHub();
  loadRoadmap();
})();
