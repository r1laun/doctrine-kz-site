// Doctrine shared JS: burger menu + auto-archive + conference gallery +
// schedule filters (URL-only, never stuck in localStorage) + footer year + lang-link query carry-over
(function () {
  var burger = document.getElementById("burgerBtn");
  var nav = document.getElementById("nav");
  if (burger && nav) {
    burger.addEventListener("click", function (e) {
      e.stopPropagation();
      var open = nav.classList.toggle("open");
      burger.setAttribute("aria-expanded", open ? "true" : "false");
    });
    nav.querySelectorAll("a").forEach(function (a) {
      a.addEventListener("click", function () {
        nav.classList.remove("open");
        burger.setAttribute("aria-expanded", "false");
      });
    });
    document.addEventListener("click", function (e) {
      if (nav.classList.contains("open") && !nav.contains(e.target) && e.target !== burger && !burger.contains(e.target)) {
        nav.classList.remove("open");
        burger.setAttribute("aria-expanded", "false");
      }
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") {
        nav.classList.remove("open");
        burger.setAttribute("aria-expanded", "false");
      }
    });
  }
  document.querySelectorAll("[data-year]").forEach(function (el) {
    el.textContent = new Date().getFullYear();
  });
  // keep ?id=... when switching language on the course page
  if (window.location.search) {
    document.querySelectorAll("a[data-langlink]").forEach(function (a) {
      var href = a.getAttribute("href");
      if (href && href.indexOf("course.html") !== -1 && href.indexOf("?") === -1) {
        a.setAttribute("href", href + window.location.search);
      }
    });
  }
  // auto-archive: courses whose latest date passed move to Archive
  // (courses with data-open="1" — rolling intake / recordings — never close)
  var archLang = document.documentElement.lang || "ru";
  var archL = {
    ru: {
      done: "Завершён",
      record: "Доступен в записи",
      buyRecord: "Купить запись",
      waRecordMsg: "Здравствуйте! Хочу приобрести курс «{title}» в записи. Подскажите, пожалуйста, стоимость и как оплатить?",
      brunchBadge: "Офлайн-мероприятие завершено",
      brunchBtn: "О следующем бранче →",
      waBrunchMsg: "Здравствуйте! Когда планируется следующий докторский бранч?",
      stressBadge: "Набор закрыт",
      stressBtn: "В лист ожидания →",
      waStressMsg: "Здравствуйте! Хочу записаться в лист ожидания на следующий поток по нагрузочному тестированию."
    },
    kk: {
      done: "Аяқталды",
      record: "Жазбада қолжетімді",
      buyRecord: "Жазбаны сатып алу",
      waRecordMsg: "Сәлеметсіз бе! «{title}» курсын жазбада сатып алғым келеді. Бағасы мен төлем тәсілін айтып жібересіз бе?",
      brunchBadge: "Офлайн шара аяқталды",
      brunchBtn: "Келесі бранч туралы →",
      waBrunchMsg: "Сәлеметсіз бе! Келесі дәрігерлік бранч қашан жоспарланып отыр?",
      stressBadge: "Қабылдау жабылды",
      stressBtn: "Күту парағына жазылу →",
      waStressMsg: "Сәлеметсіз бе! Жүктемелік тестілеу бойынша келесі ағынның күту парағына жазылғым келеді."
    },
    en: {
      done: "Finished",
      record: "Available on demand",
      buyRecord: "Buy recording",
      waRecordMsg: "Hello! I would like to purchase the recording of the course “{title}”. Could you please provide the price and payment details?",
      brunchBadge: "Offline event ended",
      brunchBtn: "Next brunch info →",
      waBrunchMsg: "Hello! When is the next physician brunch scheduled?",
      stressBadge: "Enrollment closed",
      stressBtn: "Join waitlist →",
      waStressMsg: "Hello! I would like to join the waiting list for the next stress testing intake."
    }
  }[archLang] || {};
  var waLink = document.querySelector('a[href*="wa.me"]');
  var waHref = waLink ? waLink.getAttribute("href") : null;
  function todayStamp() {
    var d = new Date();
    return d.getFullYear() * 10000 + (d.getMonth() + 1) * 100 + d.getDate();
  }
  function isPastCard(card) {
    if (card.hasAttribute("data-open")) return false;
    var ts = parseInt(card.getAttribute("data-ts") || "0", 10);
    return !!ts && ts < todayStamp();
  }
  function markPastCard(card) {
    if (card.classList.contains("is-past")) return;
    card.classList.add("is-past");
    // Strip stale schedule dates and session count badges when course moves to recording/archive
    card.querySelectorAll(".card-dates, .badge-sessions").forEach(function (el) { el.remove(); });
    var recSt = card.getAttribute("data-record-status") || "available";
    var badges = card.querySelector(".badges");
    var btn = card.querySelector('a.btn-primary[href*="forms.gle"]');
    var cTitle = card.querySelector("h3") ? card.querySelector("h3").textContent.trim() : "";
    var baseWa = (waHref || "https://wa.me/77770357345").split("?")[0];

    if (recSt === "brunch") {
      if (badges && !badges.querySelector(".badge-past")) {
        var b = document.createElement("span");
        b.className = "badge badge-past";
        b.textContent = archL.brunchBadge || "Офлайн-мероприятие завершено";
        badges.insertBefore(b, badges.firstChild);
      }
      if (btn) {
        btn.textContent = archL.brunchBtn || "О следующем бранче →";
        btn.className = "btn btn-ghost";
        btn.setAttribute("href", baseWa + "?text=" + encodeURIComponent(archL.waBrunchMsg || ""));
      }
    } else if (recSt === "stress_test") {
      if (badges && !badges.querySelector(".badge-past")) {
        var b = document.createElement("span");
        b.className = "badge badge-past";
        b.textContent = archL.stressBadge || "Набор закрыт";
        badges.insertBefore(b, badges.firstChild);
      }
      if (btn) {
        btn.textContent = archL.stressBtn || "В лист ожидания →";
        btn.className = "btn btn-ghost";
        btn.setAttribute("href", baseWa + "?text=" + encodeURIComponent(archL.waStressMsg || ""));
      }
    } else {
      card.setAttribute("data-record", "1");
      if (badges && !badges.querySelector(".badge-record")) {
        var b = document.createElement("span");
        b.className = "badge badge-record";
        b.textContent = archL.record || "Доступен в записи";
        badges.insertBefore(b, badges.firstChild);
      }
      if (btn) {
        btn.textContent = archL.buyRecord || "Купить запись";
        btn.classList.add("btn-record");
        var msg = (archL.waRecordMsg || "").replace("{title}", cTitle);
        btn.setAttribute("href", baseWa + "?text=" + encodeURIComponent(msg));
      }
    }
  }
  (function runArchive() {
    var today = todayStamp();
    if (!today) return;
    var archGrid = document.getElementById("archiveGrid");
    var archCount = document.getElementById("archiveCount");
    var schedGrid = document.getElementById("courseGrid");
    if (schedGrid && archGrid) {
      Array.prototype.slice.call(schedGrid.querySelectorAll("[data-fmt]")).forEach(function (card) {
        if (isPastCard(card)) {
          markPastCard(card);
          card.style.display = "";
          archGrid.appendChild(card);
        }
      });
      if (archCount) archCount.textContent = archGrid.querySelectorAll("[data-fmt]").length;
    }
    var popGrid = document.getElementById("popGrid");
    if (popGrid) {
      popGrid.querySelectorAll("[data-fmt]").forEach(function (card) {
        if (isPastCard(card)) markPastCard(card);
      });
    }
  })();
  // conference: the banner is not a course card, so it lives outside the grids
  // (always on top, never filtered/sorted). After the date it does not vanish:
  // registration is swapped out for the "Мероприятие завершено" note
  (function conference() {
    var blocks = document.querySelectorAll("[data-conf-until]");
    if (!blocks.length) return;
    var today = todayStamp();
    var lg = document.documentElement.lang || "ru";
    var waL = {ru: "Написать в WhatsApp", kk: "WhatsApp-қа жазу",
               en: "Message on WhatsApp"}[lg] || "Написать в WhatsApp";
    blocks.forEach(function (el) {
      var until = parseInt(el.getAttribute("data-conf-until") || "", 10);
      if (!until || until >= today) return;
      el.classList.add("is-over");
      var isKeep = el.classList.contains("conf-keep");
      var note = isKeep
        ? (el.parentNode ? el.parentNode.querySelector(".conf-past-note") : null)
        : el.querySelector(".conf-past-note");
      if (note) note.style.display = "block";
      el.querySelectorAll("[data-conf-gallery]").forEach(function (b) { b.hidden = false; });
      el.querySelectorAll(".conf-fact-reg").forEach(function (f) { f.style.display = "none"; });
      if (isKeep) {
        var galBtn = el.parentNode ? el.parentNode.querySelector("[data-conf-gallery]") : null;
        if (galBtn) galBtn.hidden = false;
        el.querySelectorAll(".conf-reg").forEach(function (b) {
          if (waHref) b.setAttribute("href", waHref);
          b.textContent = waL;
          b.classList.remove("btn-primary");
          b.classList.add("btn-ghost");
        });
        return;
      }
      el.querySelectorAll(".conf-reg").forEach(function (b) { b.style.display = "none"; });
    });
  })();
  // conference gallery: «Как проходило мероприятие» — modal grid + lightbox
  (function confGallery() {
    var btns = document.querySelectorAll("[data-conf-gallery]");
    var modal = document.getElementById("confGal");
    if (!btns.length || !modal) return;
    var lightbox = document.getElementById("confLightbox");
    var lbImg = document.getElementById("confLightboxImg");
    var items = Array.prototype.slice.call(modal.querySelectorAll(".conf-gal-item"));
    var current = -1;

    function openModal() {
      modal.hidden = false;
      document.body.classList.add("t-modal-open");
    }
    function closeModal() {
      modal.hidden = true;
      if (!lightbox || lightbox.hidden) document.body.classList.remove("t-modal-open");
    }
    function openLightbox(i) {
      current = (i + items.length) % items.length;
      lbImg.src = items[current].getAttribute("data-full");
      lbImg.alt = items[current].getAttribute("aria-label") || "";
      lightbox.hidden = false;
    }
    function step(dir) { openLightbox(current + dir); }
    function closeLightbox() {
      lightbox.hidden = true;
    }

    btns.forEach(function (b) { b.addEventListener("click", openModal); });
    modal.querySelectorAll("[data-gal-close]").forEach(function (el) {
      el.addEventListener("click", closeModal);
    });
    items.forEach(function (item, i) {
      item.addEventListener("click", function () { openLightbox(i); });
    });
    if (lightbox) {
      lightbox.querySelector(".conf-lb-prev").addEventListener("click", function () { step(-1); });
      lightbox.querySelector(".conf-lb-next").addEventListener("click", function () { step(1); });
      lightbox.querySelector("[data-lb-close]").addEventListener("click", closeLightbox);
      lightbox.addEventListener("click", function (e) {
        if (e.target === lightbox) closeLightbox();
      });
    }
    document.addEventListener("keydown", function (e) {
      var lbOpen = lightbox && !lightbox.hidden;
      var mOpen = !modal.hidden;
      if (!lbOpen && !mOpen) return;
      if (e.key === "Escape") {
        if (lbOpen) closeLightbox(); else closeModal();
      } else if (lbOpen && e.key === "ArrowLeft") { step(-1); }
      else if (lbOpen && e.key === "ArrowRight") { step(1); }
    });
  })();

  // Clean up legacy stuck localStorage schedule filter for returning visitors
  try { localStorage.removeItem("doctrine_sched_filter"); } catch (e) { /* ignore */ }

  // schedule filters (URL-only — clean visit to schedule.html always opens unfiltered)
  var fbtns = document.querySelectorAll("[data-filter]");
  var sbtns = document.querySelectorAll("[data-sort]");
  var grid = document.getElementById("courseGrid");
  var archGridEl = document.getElementById("archiveGrid");
  var archSecEl = document.getElementById("archiveSec");
  var archCountEl = document.getElementById("archiveCount");
  var search = document.getElementById("courseSearch");
  var count = document.getElementById("courseCount");
  var resetBtn = document.getElementById("filterReset");
  var emptyBox = document.getElementById("courseEmpty");

  function readStateFromUrl() {
    var st = {fmt: "all", q: "", sort: "new"};
    try {
      var p = new URLSearchParams(window.location.search);
      if (p.get("fmt")) st.fmt = p.get("fmt");
      if (p.get("q")) st.q = p.get("q");
      if (p.get("sort")) st.sort = p.get("sort");
    } catch (e) { /* ignore */ }
    return st;
  }
  function norm(s) {
    return (s || "").toLowerCase().replace(/ё/g, "е").trim();
  }
  if (fbtns.length) {
    var state = readStateFromUrl();
    var activeFmt = (state.fmt === "online" || state.fmt === "offline" || state.fmt === "record") ? state.fmt : "all";
    var sortOrder = (state.sort === "old") ? "old" : "new";
    if (search) search.value = state.q || "";

    function syncButtons() {
      fbtns.forEach(function (b) {
        b.classList.toggle("active", b.getAttribute("data-filter") === activeFmt);
      });
      sbtns.forEach(function (b) {
        b.classList.toggle("active", b.getAttribute("data-sort") === sortOrder);
      });
    }
    syncButtons();

    function syncUrl() {
      try {
        var url = new URL(window.location.href);
        if (activeFmt === "all") url.searchParams.delete("fmt");
        else url.searchParams.set("fmt", activeFmt);
        var qVal = search ? search.value.trim() : "";
        if (qVal) url.searchParams.set("q", qVal);
        else url.searchParams.delete("q");
        if (sortOrder === "new") url.searchParams.delete("sort");
        else url.searchParams.set("sort", sortOrder);
        history.replaceState(null, "", url.toString());
      } catch (e) { /* ignore */ }
    }

    function apply(updateUrl) {
      var q = norm(search && search.value);
      var shown = 0, total = 0, activeShown = 0, archShown = 0;
      var scope = document.getElementById("scheduleRoot") || document.querySelector("main") || document;
      scope.querySelectorAll("[data-fmt]").forEach(function (card) {
        total++;
        var okFmt = true;
        if (activeFmt === "online" || activeFmt === "offline") {
          okFmt = (card.getAttribute("data-fmt") === activeFmt);
        } else if (activeFmt === "record") {
          okFmt = card.hasAttribute("data-record") || (card.getAttribute("data-record-status") === "available" && card.classList.contains("is-past"));
        }
        var okQ = !q || norm(card.textContent).indexOf(q) !== -1;
        var show = okFmt && okQ;
        card.style.display = show ? "" : "none";
        if (show) {
          shown++;
          if (archGridEl && archGridEl.contains(card)) archShown++;
          else activeShown++;
        }
      });
      if (count) count.textContent = shown + " / " + total;
      if (archCountEl) archCountEl.textContent = archShown;
      if (grid) grid.hidden = (activeShown === 0);
      if (archSecEl) archSecEl.hidden = (archShown === 0);
      if (emptyBox) emptyBox.hidden = (shown > 0);
      if (resetBtn) {
        resetBtn.hidden = (activeFmt === "all" && sortOrder === "new" && !q);
      }
      if (updateUrl) syncUrl();
    }

    function applySort(updateUrl) {
      // Upcoming grid: "new" = nearest upcoming date FIRST (asc by data-start); "old" = farthest first
      if (grid) {
        var activeCards = Array.prototype.slice.call(grid.querySelectorAll("[data-fmt]"));
        activeCards.sort(function (a, b) {
          var ta = a.getAttribute("data-start") || a.getAttribute("data-ts") || "";
          var tb = b.getAttribute("data-start") || b.getAttribute("data-ts") || "";
          if (!ta && !tb) return 0;
          if (!ta) return 1;
          if (!tb) return -1;
          if (ta === tb) return 0;
          return (sortOrder === "old") ? (ta > tb ? -1 : 1) : (ta < tb ? -1 : 1);
        });
        activeCards.forEach(function (c) { grid.appendChild(c); });
      }
      // Archive grid: "new" = most recently completed FIRST (desc by data-ts); "old" = oldest first
      if (archGridEl) {
        var archCards = Array.prototype.slice.call(archGridEl.querySelectorAll("[data-fmt]"));
        archCards.sort(function (a, b) {
          var ta = a.getAttribute("data-ts") || "";
          var tb = b.getAttribute("data-ts") || "";
          if (!ta && !tb) return 0;
          if (!ta) return 1;
          if (!tb) return -1;
          if (ta === tb) return 0;
          return (sortOrder === "old") ? (ta < tb ? -1 : 1) : (ta > tb ? -1 : 1);
        });
        archCards.forEach(function (c) { archGridEl.appendChild(c); });
      }
      if (updateUrl) syncUrl();
    }

    function resetFilters() {
      activeFmt = "all";
      sortOrder = "new";
      if (search) search.value = "";
      syncButtons();
      applySort(false);
      apply(true);
    }

    fbtns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        activeFmt = btn.getAttribute("data-filter");
        syncButtons();
        apply(true);
      });
    });
    sbtns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        sortOrder = btn.getAttribute("data-sort");
        syncButtons();
        applySort(true);
      });
    });
    if (search) {
      var t = null;
      search.addEventListener("input", function () {
        clearTimeout(t);
        t = setTimeout(function () { apply(true); }, 200);
        apply(false);
      });
    }
    if (resetBtn) {
      resetBtn.addEventListener("click", resetFilters);
    }
    document.querySelectorAll("[data-filter-reset]").forEach(function (el) {
      el.addEventListener("click", resetFilters);
    });
    // Guard against browser form-value restoration on fresh visit without ?q=
    window.addEventListener("pageshow", function () {
      var st = readStateFromUrl();
      if (!st.q && search && search.value) {
        search.value = "";
        apply(false);
      }
    });

    applySort(false);
    apply(false);
  }
  // highlight "Cabinet" nav item when doctor is signed in
  window.updateDoctrineCabinetNav = function () {
    try {
      var u = JSON.parse(localStorage.getItem("doctrine_cabinet_user") || "null");
      document.querySelectorAll('a[href="cabinet.html"]').forEach(function (a) {
        a.classList.toggle("has-user", !!(u && u.uid));
      });
    } catch (e) { /* ignore */ }
  };
  window.updateDoctrineCabinetNav();
})();
