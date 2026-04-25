/* ============================================================
   LocalRx — Frontend Logic (vanilla JS, no frameworks)
   ============================================================ */

(function () {
  "use strict";

  var API = "";

  var dom = {
    searchForm:    document.getElementById("search-form"),
    searchInput:   document.getElementById("search-input"),
    searchSubmit:  document.getElementById("search-submit"),
    filterToggle:  document.getElementById("filter-toggle"),
    filterChevron: document.getElementById("filter-chevron"),
    filterBar:     document.getElementById("filter-bar"),
    results:       document.getElementById("results"),
    spinner:       document.getElementById("spinner"),
    emptyState:    document.getElementById("empty-state"),
    analytics:     document.getElementById("analytics-panel"),
    errorBanner:   document.getElementById("error-banner"),
    errorMessage:  document.getElementById("error-message"),
    errorRetry:    document.getElementById("error-retry"),
    errorDismiss:  document.getElementById("error-dismiss"),
    tabs:          document.getElementById("collection-tabs"),
    analyticCount:       document.getElementById("analytic-count"),
    analyticLatency:     document.getElementById("analytic-latency"),
    analyticTopSemantic: document.getElementById("analytic-top-semantic"),
    analyticTopKeyword:  document.getElementById("analytic-top-keyword"),
    analyticTopRrf:      document.getElementById("analytic-top-rrf"),
  };

  var FILTER_IDS = [
    "filter-category",
    "filter-specialty",
    "filter-age_group",
    "filter-route",
    "filter-risk_level",
    "filter-drug_class",
  ];

  var FILTER_KEYS = {
    "filter-category":  "categories",
    "filter-specialty":  "specialties",
    "filter-age_group":  "age_groups",
    "filter-route":      "routes",
    "filter-risk_level": "risk_levels",
    "filter-drug_class": "drug_classes",
  };

  var COLLECTION_TYPES = {
    drugs:        "drug",
    guidelines:   "guideline",
    conditions:   "condition",
    interactions: "interaction",
  };

  var activeCollection = "drugs";
  var lastQuery = null;

  /* ---- Filters ---- */

  function loadFilters() {
    fetch(API + "/filters")
      .then(function (r) { return r.json(); })
      .then(function (data) {
        FILTER_IDS.forEach(function (id) {
          var select = document.getElementById(id);
          var key = FILTER_KEYS[id];
          var values = data[key] || [];
          values.forEach(function (v) {
            var opt = document.createElement("option");
            opt.value = v;
            opt.textContent = v;
            select.appendChild(opt);
          });
        });
      })
      .catch(function () {
        /* filters are non-critical — silently degrade */
      });
  }

  function gatherFilters() {
    var filters = {};
    FILTER_IDS.forEach(function (id) {
      var select = document.getElementById(id);
      var field = id.replace("filter-", "");
      if (select.value) {
        filters[field] = select.value;
      }
    });
    return filters;
  }

  /* ---- UI State ---- */

  function showSpinner() {
    dom.spinner.classList.remove("hidden");
    dom.results.innerHTML = "";
    dom.emptyState.classList.add("hidden");
    dom.analytics.classList.add("hidden");
  }

  function hideSpinner() {
    dom.spinner.classList.add("hidden");
  }

  function showError(msg) {
    dom.errorMessage.textContent = msg;
    dom.errorBanner.classList.remove("hidden");
  }

  function hideError() {
    dom.errorBanner.classList.add("hidden");
  }

  function setSearchEnabled(enabled) {
    dom.searchSubmit.disabled = !enabled;
  }

  /* ---- Analytics ---- */

  function updateAnalytics(response) {
    dom.analytics.classList.remove("hidden");
    dom.analyticCount.textContent = response.total_results;
    dom.analyticLatency.textContent = response.query_time_ms.toFixed(1);

    if (response.results.length > 0) {
      var top = response.results[0];
      dom.analyticTopSemantic.textContent = top.semantic_score.toFixed(3);
      dom.analyticTopKeyword.textContent = top.keyword_score.toFixed(3);
      dom.analyticTopRrf.textContent = top.score.toFixed(3);
    } else {
      dom.analyticTopSemantic.textContent = "\u2014";
      dom.analyticTopKeyword.textContent = "\u2014";
      dom.analyticTopRrf.textContent = "\u2014";
    }
  }

  /* ---- Render Results ---- */

  function riskPillClass(level) {
    if (level === "high") return "pill pill-risk-high";
    if (level === "moderate") return "pill pill-risk-moderate";
    return "pill pill-risk-low";
  }

  function escapeHtml(str) {
    var div = document.createElement("div");
    div.appendChild(document.createTextNode(str));
    return div.innerHTML;
  }

  function renderCard(item, index) {
    var type = COLLECTION_TYPES[activeCollection] || "drug";

    var keywordsHtml = "";
    if (item.matched_keywords && item.matched_keywords.length > 0) {
      keywordsHtml = '<div class="card-keywords">' +
        item.matched_keywords.map(function (kw) {
          return '<span class="kw-tag">' + escapeHtml(kw) + '</span>';
        }).join("") +
        '</div>';
    }

    var riskHtml = "";
    if (item.risk_level) {
      riskHtml = '<span class="' + riskPillClass(item.risk_level) + '">' +
        escapeHtml(item.risk_level) + ' risk</span>';
    }

    var html =
      '<article class="result-card" data-type="' + type + '">' +
        '<div class="card-header" data-card-toggle>' +
          '<div class="card-header-left">' +
            '<div class="card-rank">#' + (index + 1) + '</div>' +
            '<div class="card-title">' + escapeHtml(item.title) + '</div>' +
            '<div class="card-summary">' + escapeHtml(item.summary) + '</div>' +
          '</div>' +
          '<div class="card-header-right">' +
            '<span class="card-score">' + (item.score * 100).toFixed(0) + '%</span>' +
            '<div class="card-score-bar"><div class="card-score-fill" style="width:' + (item.score * 100) + '%"></div></div>' +
          '</div>' +
        '</div>' +
        '<div class="card-tags">' +
          (item.category ? '<span class="pill pill-category">' + escapeHtml(item.category) + '</span>' : '') +
          (item.specialty ? '<span class="pill pill-specialty">' + escapeHtml(item.specialty) + '</span>' : '') +
          riskHtml +
          (item.source ? '<span class="pill pill-source">' + escapeHtml(item.source) + '</span>' : '') +
        '</div>' +
        '<div class="card-expand-hint">click to expand</div>' +
        '<div class="card-body">' +
          '<div class="card-body-inner">' +
            '<div class="card-section-label">Detail</div>' +
            '<div class="card-content">' + escapeHtml(item.content_body) + '</div>' +
            '<div class="card-section-label">Score Breakdown</div>' +
            '<div class="card-scores">' +
              '<div class="score-item"><span class="score-value semantic">' + item.semantic_score.toFixed(3) + '</span><span class="score-label">Semantic</span></div>' +
              '<div class="score-item"><span class="score-value keyword">' + item.keyword_score.toFixed(3) + '</span><span class="score-label">Keyword</span></div>' +
              '<div class="score-item"><span class="score-value rrf">' + item.score.toFixed(3) + '</span><span class="score-label">RRF Fused</span></div>' +
            '</div>' +
            (keywordsHtml ? '<div class="card-section-label">Matched Keywords</div>' + keywordsHtml : '') +
          '</div>' +
        '</div>' +
      '</article>';

    return html;
  }

  function renderResults(response) {
    hideSpinner();
    hideError();

    if (response.results.length === 0) {
      dom.results.innerHTML = "";
      dom.emptyState.classList.remove("hidden");
      return;
    }

    dom.emptyState.classList.add("hidden");
    dom.results.innerHTML = response.results.map(renderCard).join("");
    updateAnalytics(response);
  }

  /* ---- Search ---- */

  function doSearch(query) {
    if (!query || !query.trim()) return;
    query = query.trim();
    lastQuery = query;

    hideError();
    showSpinner();
    setSearchEnabled(false);

    var body = {
      query: query,
      filters: gatherFilters(),
      top_k: 10,
      collection: activeCollection,
    };

    fetch(API + "/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    })
      .then(function (r) {
        if (!r.ok) throw new Error("Search failed (" + r.status + ")");
        return r.json();
      })
      .then(function (data) {
        renderResults(data);
      })
      .catch(function (err) {
        hideSpinner();
        showError(err.message || "Search request failed. Check that the backend is running.");
      })
      .finally(function () {
        setSearchEnabled(true);
      });
  }

  /* ---- Event Listeners ---- */

  dom.searchForm.addEventListener("submit", function (e) {
    e.preventDefault();
    doSearch(dom.searchInput.value);
  });

  /* Quick search buttons */
  document.querySelectorAll(".quick-btn").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var query = btn.getAttribute("data-query");
      dom.searchInput.value = query;
      doSearch(query);
    });
  });

  /* Filter toggle */
  dom.filterToggle.addEventListener("click", function () {
    dom.filterBar.classList.toggle("collapsed");
    dom.filterChevron.classList.toggle("open");
  });

  /* Collection tabs */
  dom.tabs.addEventListener("click", function (e) {
    var btn = e.target.closest(".tab");
    if (!btn) return;
    dom.tabs.querySelectorAll(".tab").forEach(function (t) { t.classList.remove("active"); });
    btn.classList.add("active");
    activeCollection = btn.getAttribute("data-collection");
    if (lastQuery) doSearch(lastQuery);
  });

  /* Card expand/collapse */
  dom.results.addEventListener("click", function (e) {
    var header = e.target.closest("[data-card-toggle]");
    if (!header) return;
    var card = header.closest(".result-card");
    var body = card.querySelector(".card-body");
    body.classList.toggle("open");
  });

  /* Error retry */
  dom.errorRetry.addEventListener("click", function () {
    if (lastQuery) doSearch(lastQuery);
  });

  dom.errorDismiss.addEventListener("click", function () {
    hideError();
  });

  /* ---- Init ---- */

  loadFilters();
})();
