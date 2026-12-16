(() => {
  "use strict";

  const FLAG_MEAL = 1;
  const FLAG_RESTO = 2;
  const FLAG_DINING = 4;
  const FLAG_QR = 8;

  const state = {
    dir: null,
    online: null,
    searchStrings: [],
    matchingIndices: [],
    activeTab: "outlets",
    filtersExpanded: true,
    q: "",
    stateVal: "",
    cityVal: "",
    pincodeVal: "",
    areaVal: "",
    categoryVal: "",
    selectedCards: new Set(),
    cardMatchMode: "any",
    qrOnly: false,
    sortBy: "pincode",
    page: 1,
    pageSize: 24,
    onlineQ: "",
    onlineCat: "",
    onlineRestoOnly: false,
  };

  const els = {};
  let searchTimer = null;

  function $(id) {
    return document.getElementById(id);
  }

  function escapeHtml(text) {
    return String(text || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function initDomRefs() {
    [
      "periodBadge", "outletsTabCount", "onlineTabCount",
      "tabOutlets", "tabOnline", "outletsView", "onlineView",
      "themeToggleBtn", "themeIconSun", "themeIconMoon", "themeColorMeta",
      "infoBtn", "infoDialog", "infoDialogBody", "closeInfoBtn", "okInfoBtn",
      "loadErrorBanner", "filterCard", "filterCollapsible",
      "filterToggleBar", "filterSummaryText", "filterToggleLabel",
      "searchInput", "clearSearchBtn",
      "stateSelect", "citySelect", "pincodeSelect", "areaSelect", "categorySelect",
      "chipMeal", "chipResto", "chipDining", "cntMeal", "cntResto", "cntDining",
      "chipMatchMode", "matchModeLabel", "chipQr", "cntQr",
      "sortSelect", "resetFiltersBtn", "activeTagsRow",
      "resultCountText", "queryTimeBadge", "pageSizeSelect",
      "outletsGrid", "outletsEmpty", "emptyResetBtn",
      "paginationBar", "prevPageBtn", "nextPageBtn", "pageIndicator",
      "onlineSearchInput", "clearOnlineSearchBtn", "onlineCategorySelect", "chipOnlineResto",
      "onlineCountText", "onlineGrid", "onlineEmpty",
      "scrollTopBtn",
    ].forEach((id) => {
      els[id] = $(id);
    });
  }

  function initTheme() {
    const saved = localStorage.getItem("pluxee_theme") || "auto";
    applyTheme(saved);
    if (window.matchMedia) {
      const mql = window.matchMedia("(prefers-color-scheme: dark)");
      const onSchemeChange = () => {
        if ((document.documentElement.getAttribute("data-theme") || "auto") === "auto") {
          applyTheme("auto");
        }
      };
      if (typeof mql.addEventListener === "function") mql.addEventListener("change", onSchemeChange);
      else if (typeof mql.addListener === "function") mql.addListener(onSchemeChange);
    }
    els.themeToggleBtn.addEventListener("click", () => {
      const curr = document.documentElement.getAttribute("data-theme") || "auto";
      const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
      const isCurrentlyDark = curr === "dark" || (curr === "auto" && prefersDark);
      const next = isCurrentlyDark ? "light" : "dark";
      localStorage.setItem("pluxee_theme", next);
      applyTheme(next);
    });
  }

  function applyTheme(mode) {
    document.documentElement.setAttribute("data-theme", mode);
    const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    const isDark = mode === "dark" || (mode === "auto" && prefersDark);
    els.themeIconSun.classList.toggle("hidden", !isDark);
    els.themeIconMoon.classList.toggle("hidden", isDark);
    if (els.themeColorMeta) {
      els.themeColorMeta.setAttribute("content", isDark ? "#0b1220" : "#0f5d7a");
    }
  }

  function renderLoadingSkeletons() {
    let html = "";
    for (let i = 0; i < 6; i++) {
      html += '<div class="skeleton-card" aria-hidden="true"></div>';
    }
    els.outletsGrid.innerHTML = html;
  }

  function buildSearchIndex(dir) {
    const { rows, cities } = dir;
    const blobs = new Array(rows.length);
    for (let i = 0; i < rows.length; i++) {
      const r = rows[i];
      const city = r[5] >= 0 ? cities[r[5]] : "";
      blobs[i] = `${r[0]} ${r[1]} ${r[2]} ${r[4]} ${city} ${r[6]}`.toLowerCase();
    }
    state.searchStrings = blobs;
  }

  function computeAndRender() {
    if (!state.dir) return;
    const t0 = performance.now();

    const { rows, states, cities, categories } = state.dir;
    const stateIdxFilter = state.stateVal ? states.indexOf(state.stateVal) : -1;
    const cityIdxFilter = state.cityVal ? cities.indexOf(state.cityVal) : -1;
    const catIdxFilter = state.categoryVal ? categories.indexOf(state.categoryVal) : -1;
    const pinFilter = state.pincodeVal;
    const areaNormFilter = state.areaVal.toLowerCase();

    const tokens = state.q
      .trim()
      .toLowerCase()
      .split(/[^a-z0-9]+/)
      .filter((t) => t.length > 0);

    let cardMask = 0;
    state.selectedCards.forEach((bit) => {
      cardMask |= bit;
    });
    const matchAllCards = state.cardMatchMode === "all";
    const needQr = state.qrOnly;

    const stateCounts = new Int32Array(states.length);
    const cityCounts = new Int32Array(cities.length);
    const catCounts = new Int32Array(categories.length);
    const pinCounts = new Map();
    const hasAreaScope = Boolean(state.stateVal || state.cityVal || pinFilter || tokens.length > 0);
    const areaCounts = hasAreaScope ? new Map() : null;

    let mealCount = 0;
    let restoCount = 0;
    let diningCount = 0;
    let qrYesCount = 0;
    const matches = [];

    const blobs = state.searchStrings;
    const nRows = rows.length;

    for (let i = 0; i < nRows; i++) {
      // 1. Text search check
      if (tokens.length > 0) {
        const blob = blobs[i];
        let hit = true;
        for (let k = 0; k < tokens.length; k++) {
          if (blob.indexOf(tokens[k]) === -1) {
            hit = false;
            break;
          }
        }
        if (!hit) continue;
      }

      const r = rows[i];
      const sId = r[7];
      const cId = r[5];
      const pin = r[6];
      const area = r[4];
      const kId = r[8];
      const flags = r[9];

      const cardOk = cardMask === 0
        ? true
        : (matchAllCards ? (flags & cardMask) === cardMask : (flags & cardMask) !== 0);
      const catOk = catIdxFilter === -1 ? true : kId === catIdxFilter;
      const qrOk = needQr ? (flags & FLAG_QR) !== 0 : true;

      // Cross-filtered location cascade facets
      if (cardOk && catOk && qrOk) {
        if (sId >= 0) stateCounts[sId]++;
        if (stateIdxFilter === -1 || sId === stateIdxFilter) {
          if (cId >= 0) cityCounts[cId]++;
          if (cityIdxFilter === -1 || cId === cityIdxFilter) {
            if (pin) pinCounts.set(pin, (pinCounts.get(pin) || 0) + 1);
            if (areaCounts && (pinFilter === "" || pin === pinFilter) && area) {
              areaCounts.set(area, (areaCounts.get(area) || 0) + 1);
            }
          }
        }
      }

      // Location filter check
      const locOk =
        (stateIdxFilter === -1 || sId === stateIdxFilter) &&
        (cityIdxFilter === -1 || cId === cityIdxFilter) &&
        (pinFilter === "" || pin === pinFilter) &&
        (areaNormFilter === "" || area.toLowerCase() === areaNormFilter);

      if (!locOk) continue;

      if (cardOk && qrOk && kId >= 0) catCounts[kId]++;
      if (catOk && qrOk) {
        if (flags & FLAG_MEAL) mealCount++;
        if (flags & FLAG_RESTO) restoCount++;
        if (flags & FLAG_DINING) diningCount++;
      }
      if (catOk && cardOk && (flags & FLAG_QR)) qrYesCount++;

      if (catOk && cardOk && qrOk) {
        matches.push(i);
      }
    }

    // Apply requested ordering (rows are pre-sorted by pincode -> area -> name)
    if (state.sortBy === "outlet_name") {
      matches.sort((a, b) => {
        const ra = rows[a];
        const rb = rows[b];
        const cmp = ra[0].localeCompare(rb[0]);
        return cmp !== 0 ? cmp : ra[6].localeCompare(rb[6]);
      });
    } else if (state.sortBy === "city") {
      matches.sort((a, b) => {
        const ra = rows[a];
        const rb = rows[b];
        const ca = ra[5] >= 0 ? cities[ra[5]] : "";
        const cb = rb[5] >= 0 ? cities[rb[5]] : "";
        const cmp = ca.localeCompare(cb);
        return cmp !== 0 ? cmp : ra[6].localeCompare(rb[6]);
      });
    }

    state.matchingIndices = matches;

    // Build sorted dropdown option lists
    const stateOpts = [];
    for (let i = 0; i < states.length; i++) {
      if (stateCounts[i] > 0 || states[i] === state.stateVal) {
        stateOpts.push([states[i], stateCounts[i]]);
      }
    }

    const cityOpts = [];
    for (let i = 0; i < cities.length; i++) {
      if (cityCounts[i] > 0 || cities[i] === state.cityVal) {
        cityOpts.push([cities[i], cityCounts[i]]);
      }
    }

    const pinOpts = Array.from(pinCounts.entries()).sort((a, b) => a[0].localeCompare(b[0]));
    if (pinFilter && !pinCounts.has(pinFilter)) {
      pinOpts.unshift([pinFilter, 0]);
    }

    const areaOpts = areaCounts
      ? Array.from(areaCounts.entries()).sort((a, b) => a[0].localeCompare(b[0]))
      : [];

    const catOpts = [];
    for (let i = 0; i < categories.length; i++) {
      if (catCounts[i] > 0 || categories[i] === state.categoryVal) {
        catOpts.push([categories[i], catCounts[i]]);
      }
    }

    renderSelectOptions(els.stateSelect, `All States (${stateOpts.length})`, stateOpts, state.stateVal);
    renderSelectOptions(els.citySelect, `All Cities (${cityOpts.length})`, cityOpts, state.cityVal);
    renderSelectOptions(els.pincodeSelect, `All Pincodes (${pinOpts.length})`, pinOpts, state.pincodeVal);

    els.areaSelect.disabled = !hasAreaScope;
    if (hasAreaScope) {
      renderSelectOptions(els.areaSelect, `All Areas (${areaOpts.length})`, areaOpts, state.areaVal);
    } else {
      els.areaSelect.innerHTML = '<option value="">Pick State/City/Pin first</option>';
      els.areaSelect.dataset.sig = "locked";
    }
    renderSelectOptions(els.categorySelect, `All Categories (${catOpts.length})`, catOpts, state.categoryVal);

    // Update chip counters
    els.cntMeal.textContent = mealCount.toLocaleString();
    els.cntResto.textContent = restoCount.toLocaleString();
    els.cntDining.textContent = diningCount.toLocaleString();
    els.cntQr.textContent = qrYesCount.toLocaleString();

    syncChipStyles();
    renderActiveTagsAndSummary();
    renderResultsPage();

    const elapsedMs = Math.max(1, Math.round(performance.now() - t0));
    els.queryTimeBadge.textContent = `${elapsedMs} ms`;
    els.queryTimeBadge.classList.remove("hidden");
  }

  function renderSelectOptions(selectEl, defaultLabel, optionsList, selectedValue) {
    // Signature avoids redundant DOM rewrites while typing when option counts are identical
    const head = optionsList.length > 0 ? optionsList[0][0] + optionsList[0][1] : "";
    const tail = optionsList.length > 0 ? optionsList[optionsList.length - 1][0] + optionsList[optionsList.length - 1][1] : "";
    const sig = `${defaultLabel}|${optionsList.length}|${head}|${tail}|${selectedValue}`;
    if (selectEl.dataset.sig === sig) {
      if (selectEl.value !== selectedValue) selectEl.value = selectedValue;
      return;
    }
    selectEl.dataset.sig = sig;

    const parts = [`<option value="">${escapeHtml(defaultLabel)}</option>`];
    for (let i = 0; i < optionsList.length; i++) {
      const [val, cnt] = optionsList[i];
      const sel = val === selectedValue ? " selected" : "";
      parts.push(`<option value="${escapeHtml(val)}"${sel}>${escapeHtml(val)} (${cnt.toLocaleString()})</option>`);
    }
    selectEl.innerHTML = parts.join("");
  }

  function syncChipStyles() {
    const mealOn = state.selectedCards.has(FLAG_MEAL);
    const restoOn = state.selectedCards.has(FLAG_RESTO);
    const diningOn = state.selectedCards.has(FLAG_DINING);
    const matchAll = state.cardMatchMode === "all";
    els.chipMeal.classList.toggle("active", mealOn);
    els.chipMeal.setAttribute("aria-pressed", String(mealOn));
    els.chipResto.classList.toggle("active", restoOn);
    els.chipResto.setAttribute("aria-pressed", String(restoOn));
    els.chipDining.classList.toggle("active", diningOn);
    els.chipDining.setAttribute("aria-pressed", String(diningOn));
    els.chipMatchMode.classList.toggle("active", matchAll);
    els.chipMatchMode.setAttribute("aria-pressed", String(matchAll));
    els.matchModeLabel.textContent = state.cardMatchMode.toUpperCase();
    els.chipQr.classList.toggle("active", state.qrOnly);
    els.chipQr.setAttribute("aria-pressed", String(state.qrOnly));
    els.clearSearchBtn.classList.toggle("hidden", state.q.length === 0);
  }

  function renderActiveTagsAndSummary() {
    const tags = [];
    if (state.q.trim()) tags.push({ key: "q", label: `Search: "${state.q.trim()}"` });
    if (state.stateVal) tags.push({ key: "state", label: `State: ${state.stateVal}` });
    if (state.cityVal) tags.push({ key: "city", label: `City: ${state.cityVal}` });
    if (state.pincodeVal) tags.push({ key: "pincode", label: `Pin: ${state.pincodeVal}` });
    if (state.areaVal) tags.push({ key: "area", label: `Area: ${state.areaVal}` });
    if (state.categoryVal) tags.push({ key: "category", label: state.categoryVal });
    if (state.selectedCards.has(FLAG_MEAL)) tags.push({ key: "meal", label: "Meal Pass" });
    if (state.selectedCards.has(FLAG_RESTO)) tags.push({ key: "resto", label: "Resto Card" });
    if (state.selectedCards.has(FLAG_DINING)) tags.push({ key: "dining", label: "Dining Card" });
    if (state.qrOnly) tags.push({ key: "qr", label: "QR Only" });

    if (tags.length === 0) {
      els.activeTagsRow.innerHTML = "";
      els.activeTagsRow.classList.add("hidden");
      els.filterSummaryText.textContent = "Filters \u2022 All outlets";
    } else {
      els.activeTagsRow.classList.remove("hidden");
      els.activeTagsRow.innerHTML = tags
        .map((t) => `<button type="button" class="active-tag" data-clear="${t.key}">${escapeHtml(t.label)} &times;</button>`)
        .join("");
      els.filterSummaryText.textContent = `Filters (${tags.length}): ${tags.map((t) => t.label).join(" \u2022 ")}`;
    }
  }

  function renderResultsPage() {
    const total = state.matchingIndices.length;
    const totalPages = Math.max(1, Math.ceil(total / state.pageSize));
    if (state.page > totalPages) state.page = totalPages;
    if (state.page < 1) state.page = 1;

    const outletWord = total === 1 ? "outlet" : "outlets";
    els.resultCountText.innerHTML = `${total.toLocaleString()} ${outletWord}<span class="hide-mobile"> &bull; Page ${state.page.toLocaleString()} / ${totalPages.toLocaleString()}</span>`;
    els.pageIndicator.textContent = `Page ${state.page.toLocaleString()} of ${totalPages.toLocaleString()}`;
    els.prevPageBtn.disabled = state.page <= 1;
    els.nextPageBtn.disabled = state.page >= totalPages;

    if (total === 0) {
      els.outletsGrid.innerHTML = "";
      els.outletsEmpty.classList.remove("hidden");
      return;
    }
    els.outletsEmpty.classList.add("hidden");

    const start = (state.page - 1) * state.pageSize;
    const end = Math.min(total, start + state.pageSize);
    const { rows, states, cities, categories } = state.dir;

    const cardsHtml = [];
    for (let k = start; k < end; k++) {
      const idx = state.matchingIndices[k];
      const r = rows[idx];
      const outletName = r[0];
      const merchantName = r[1];
      const addr1 = r[2];
      const addr2 = r[3];
      const area = r[4];
      const city = r[5] >= 0 ? cities[r[5]] : "";
      const pincode = r[6];
      const stateName = r[7] >= 0 ? states[r[7]] : "";
      const category = r[8] >= 0 ? categories[r[8]] : "";
      const flags = r[9];

      const fullAddress = [addr1, addr2].filter(Boolean).join(", ");
      const locLine = [area, city, pincode, stateName].filter(Boolean).join(" \u2022 ");
      const copyPayload = [outletName, fullAddress, area, city, pincode, stateName].filter(Boolean).join(", ");

      const isQr = (flags & FLAG_QR) !== 0;
      const pills = [];
      if (category) pills.push(`<span class="pill pill-cat">${escapeHtml(category)}</span>`);
      if (flags & FLAG_MEAL) pills.push('<span class="pill pill-meal">Meal Pass</span>');
      if (flags & FLAG_RESTO) pills.push('<span class="pill pill-resto">Resto Card</span>');
      if (flags & FLAG_DINING) pills.push('<span class="pill pill-dining">Dining Card</span>');

      const merchantRow = merchantName && merchantName !== outletName
        ? `<p class="merchant-name">${escapeHtml(merchantName)}</p>`
        : "";

      cardsHtml.push(`
        <article class="outlet-card">
          <div class="card-top">
            <div class="card-titles">
              <h3 class="outlet-name">${escapeHtml(outletName)}</h3>
              ${merchantRow}
            </div>
            <div class="card-right-badges">
              <span class="pill ${isQr ? "pill-qr-yes" : "pill-qr-no"}">${isQr ? "QR Yes" : "QR No"}</span>
              <button type="button" class="copy-btn" data-copy="${escapeHtml(copyPayload)}" title="Copy address">Copy</button>
            </div>
          </div>
          ${fullAddress ? `<p class="card-address">${escapeHtml(fullAddress)}</p>` : ""}
          <p class="card-location">${escapeHtml(locLine)}</p>
          <div class="pill-row">${pills.join("")}</div>
        </article>
      `);
    }
    els.outletsGrid.innerHTML = cardsHtml.join("");
  }

  function renderOnlineMerchants() {
    if (!state.online) return;
    const all = state.online.results || [];
    const q = state.onlineQ.trim().toLowerCase();
    const cat = state.onlineCat;
    const restoOnly = state.onlineRestoOnly;

    const filtered = all.filter((m) => {
      if (restoOnly && !m.resto_pass) return false;
      if (cat && m.category !== cat) return false;
      if (q) {
        const hay = `${m.brand_name} ${m.service_availability} ${m.category} ${m.medium}`.toLowerCase();
        if (hay.indexOf(q) === -1) return false;
      }
      return true;
    });

    els.clearOnlineSearchBtn.classList.toggle("hidden", state.onlineQ.length === 0);
    const brandWord = filtered.length === 1 ? "brand" : "brands";
    els.onlineCountText.textContent = `${filtered.length} online ${brandWord}`;
    if (filtered.length === 0) {
      els.onlineGrid.innerHTML = "";
      els.onlineEmpty.classList.remove("hidden");
      return;
    }
    els.onlineEmpty.classList.add("hidden");

    els.onlineGrid.innerHTML = filtered
      .map((m) => {
        const badge = m.resto_pass
          ? '<span class="pill pill-qr-yes">Resto Pass</span>'
          : '<span class="pill pill-meal">Meal Pass</span>';
        const site = m.website && m.website.toUpperCase() !== "NO"
          ? `<a class="online-link" href="${escapeHtml(m.website.startsWith("http") ? m.website : "https://" + m.website)}" target="_blank" rel="noopener noreferrer">Visit Website &nearr;</a>`
          : "";
        return `
          <article class="outlet-card">
            <div class="card-top">
              <div class="card-titles">
                <h3 class="outlet-name">${escapeHtml(m.brand_name)}</h3>
                <p class="merchant-name">${escapeHtml([m.category, m.medium].filter(Boolean).join(" \u2022 "))}</p>
              </div>
              ${badge}
            </div>
            ${m.service_availability ? `<p class="card-address">Available: ${escapeHtml(m.service_availability)}</p>` : ""}
            ${site ? `<div class="pill-row">${site}</div>` : ""}
          </article>
        `;
      })
      .join("");
  }

  function populateOnlineCategories() {
    const all = state.online?.results || [];
    const cats = Array.from(new Set(all.map((m) => m.category).filter(Boolean))).sort();
    const parts = [`<option value="">All Categories (${cats.length})</option>`];
    cats.forEach((c) => {
      parts.push(`<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`);
    });
    els.onlineCategorySelect.innerHTML = parts.join("");
  }

  function resetAllFilters() {
    state.q = "";
    state.stateVal = "";
    state.cityVal = "";
    state.pincodeVal = "";
    state.areaVal = "";
    state.categoryVal = "";
    state.selectedCards.clear();
    state.cardMatchMode = "any";
    state.qrOnly = false;
    state.sortBy = "pincode";
    state.page = 1;
    els.searchInput.value = "";
    els.sortSelect.value = "pincode";
    computeAndRender();
  }

  function setFiltersExpanded(expanded) {
    state.filtersExpanded = expanded;
    els.filterCard.classList.toggle("collapsed", !expanded);
    els.filterCollapsible.setAttribute("aria-hidden", String(!expanded));
    els.filterToggleBar.setAttribute("aria-expanded", String(expanded));
    els.filterToggleLabel.textContent = expanded ? "Minimize" : "Show Filters";
  }

  function toggleFilterCollapse() {
    setFiltersExpanded(!state.filtersExpanded);
  }

  async function copyText(text) {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      try {
        await navigator.clipboard.writeText(text);
        return true;
      } catch (_) {
        // Fallback to textarea copy below
      }
    }
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    ta.style.pointerEvents = "none";
    document.body.appendChild(ta);
    ta.select();
    let ok = false;
    try {
      ok = document.execCommand("copy");
    } catch (_) {
      ok = false;
    }
    document.body.removeChild(ta);
    return ok;
  }

  function bindEvents() {
    // Tab switching
    [els.tabOutlets, els.tabOnline].forEach((btn) => {
      btn.addEventListener("click", () => {
        const next = btn.dataset.tab;
        state.activeTab = next;
        const isOutlets = next === "outlets";
        els.tabOutlets.classList.toggle("active", isOutlets);
        els.tabOnline.classList.toggle("active", !isOutlets);
        els.tabOutlets.setAttribute("aria-selected", String(isOutlets));
        els.tabOnline.setAttribute("aria-selected", String(!isOutlets));
        els.outletsView.classList.toggle("hidden", !isOutlets);
        els.onlineView.classList.toggle("hidden", isOutlets);
        if (!isOutlets) renderOnlineMerchants();
      });
    });

    // Animated collapse bar toggle
    els.filterToggleBar.addEventListener("click", toggleFilterCollapse);

    // Search with tiny debounce for rapid keystrokes + keyboard / shortcut
    els.searchInput.addEventListener("input", () => {
      state.q = els.searchInput.value;
      state.page = 1;
      clearTimeout(searchTimer);
      searchTimer = setTimeout(computeAndRender, 80);
    });
    els.clearSearchBtn.addEventListener("click", () => {
      state.q = "";
      state.page = 1;
      els.searchInput.value = "";
      computeAndRender();
      els.searchInput.focus();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "/" && document.activeElement.tagName !== "INPUT" && document.activeElement.tagName !== "SELECT") {
        e.preventDefault();
        if (state.activeTab === "outlets") {
          els.searchInput.focus();
        } else {
          els.onlineSearchInput.focus();
        }
      }
    });

    // Cascading location selects
    els.stateSelect.addEventListener("change", () => {
      state.stateVal = els.stateSelect.value;
      state.cityVal = "";
      state.pincodeVal = "";
      state.areaVal = "";
      state.page = 1;
      computeAndRender();
    });
    els.citySelect.addEventListener("change", () => {
      state.cityVal = els.citySelect.value;
      state.pincodeVal = "";
      state.areaVal = "";
      state.page = 1;
      computeAndRender();
    });
    els.pincodeSelect.addEventListener("change", () => {
      state.pincodeVal = els.pincodeSelect.value;
      state.areaVal = "";
      state.page = 1;
      computeAndRender();
    });
    els.areaSelect.addEventListener("change", () => {
      state.areaVal = els.areaSelect.value;
      state.page = 1;
      computeAndRender();
    });
    els.categorySelect.addEventListener("change", () => {
      state.categoryVal = els.categorySelect.value;
      state.page = 1;
      computeAndRender();
    });

    // Chips & sort
    [els.chipMeal, els.chipResto, els.chipDining].forEach((chip) => {
      chip.addEventListener("click", () => {
        const bit = Number(chip.dataset.card);
        if (state.selectedCards.has(bit)) state.selectedCards.delete(bit);
        else state.selectedCards.add(bit);
        state.page = 1;
        computeAndRender();
      });
    });
    els.chipMatchMode.addEventListener("click", () => {
      state.cardMatchMode = state.cardMatchMode === "any" ? "all" : "any";
      state.page = 1;
      if (state.selectedCards.size > 0) computeAndRender();
      else syncChipStyles();
    });
    els.chipQr.addEventListener("click", () => {
      state.qrOnly = !state.qrOnly;
      state.page = 1;
      computeAndRender();
    });
    els.sortSelect.addEventListener("change", () => {
      state.sortBy = els.sortSelect.value;
      state.page = 1;
      computeAndRender();
    });
    els.resetFiltersBtn.addEventListener("click", resetAllFilters);
    els.emptyResetBtn.addEventListener("click", resetAllFilters);

    // Clear individual active tags
    els.activeTagsRow.addEventListener("click", (e) => {
      const btn = e.target.closest("[data-clear]");
      if (!btn) return;
      const key = btn.dataset.clear;
      if (key === "q") { state.q = ""; els.searchInput.value = ""; }
      else if (key === "state") { state.stateVal = ""; state.cityVal = ""; state.pincodeVal = ""; state.areaVal = ""; }
      else if (key === "city") { state.cityVal = ""; state.pincodeVal = ""; state.areaVal = ""; }
      else if (key === "pincode") { state.pincodeVal = ""; state.areaVal = ""; }
      else if (key === "area") { state.areaVal = ""; }
      else if (key === "category") { state.categoryVal = ""; }
      else if (key === "meal") { state.selectedCards.delete(FLAG_MEAL); }
      else if (key === "resto") { state.selectedCards.delete(FLAG_RESTO); }
      else if (key === "dining") { state.selectedCards.delete(FLAG_DINING); }
      else if (key === "qr") { state.qrOnly = false; }
      state.page = 1;
      computeAndRender();
    });

    // Copy address button delegation
    els.outletsGrid.addEventListener("click", async (e) => {
      const btn = e.target.closest("[data-copy]");
      if (!btn) return;
      const text = btn.dataset.copy || "";
      const copied = await copyText(text);
      const orig = btn.textContent;
      btn.textContent = copied ? "Copied" : "Failed";
      setTimeout(() => { btn.textContent = orig; }, 1200);
    });

    // Pagination
    els.pageSizeSelect.addEventListener("change", () => {
      state.pageSize = Number(els.pageSizeSelect.value) || 24;
      state.page = 1;
      renderResultsPage();
    });
    els.prevPageBtn.addEventListener("click", () => {
      if (state.page > 1) {
        state.page--;
        renderResultsPage();
        window.scrollTo({ top: 0, behavior: "smooth" });
      }
    });
    els.nextPageBtn.addEventListener("click", () => {
      const totalPages = Math.max(1, Math.ceil(state.matchingIndices.length / state.pageSize));
      if (state.page < totalPages) {
        state.page++;
        renderResultsPage();
        window.scrollTo({ top: 0, behavior: "smooth" });
      }
    });

    // Online brands filters
    els.onlineSearchInput.addEventListener("input", () => {
      state.onlineQ = els.onlineSearchInput.value;
      renderOnlineMerchants();
    });
    els.clearOnlineSearchBtn.addEventListener("click", () => {
      state.onlineQ = "";
      els.onlineSearchInput.value = "";
      renderOnlineMerchants();
      els.onlineSearchInput.focus();
    });
    els.onlineCategorySelect.addEventListener("change", () => {
      state.onlineCat = els.onlineCategorySelect.value;
      renderOnlineMerchants();
    });
    els.chipOnlineResto.setAttribute("aria-pressed", String(state.onlineRestoOnly));
    els.chipOnlineResto.addEventListener("click", () => {
      state.onlineRestoOnly = !state.onlineRestoOnly;
      els.chipOnlineResto.classList.toggle("active", state.onlineRestoOnly);
      els.chipOnlineResto.setAttribute("aria-pressed", String(state.onlineRestoOnly));
      renderOnlineMerchants();
    });

    // Floating scroll-to-top button
    const syncScrollTopVisibility = () => {
      els.scrollTopBtn.classList.toggle("visible", window.scrollY > 360);
    };
    window.addEventListener("scroll", syncScrollTopVisibility, { passive: true });
    els.scrollTopBtn.addEventListener("click", () => {
      window.scrollTo({ top: 0, behavior: "smooth" });
    });

    // Info dialog
    els.infoBtn.addEventListener("click", () => {
      const d = state.dir || {};
      const o = state.online || {};
      els.infoDialogBody.innerHTML = `
        <div class="meta-kv"><span>Directory Period</span><strong>${escapeHtml(d.directory_period || "—")}</strong></div>
        <div class="meta-kv"><span>Physical Outlets</span><strong>${(d.total_outlets || 0).toLocaleString()}</strong></div>
        <div class="meta-kv"><span>Online Brands</span><strong>${(o.total || 0).toLocaleString()}</strong></div>
        <div class="meta-kv"><span>States / Cities</span><strong>${(d.states?.length || 0)} / ${(d.cities?.length || 0).toLocaleString()}</strong></div>
        <div class="meta-kv"><span>Source Workbook</span><strong>${escapeHtml(d.source_file || "—")}</strong></div>
        <div class="meta-kv"><span>Generated At (UTC)</span><strong>${escapeHtml(d.generated_at || "—")}</strong></div>
        <div class="meta-kv"><span>Architecture</span><strong>100% Static JSON + Client Engine</strong></div>
      `;
      if (typeof els.infoDialog.showModal === "function") els.infoDialog.showModal();
      else els.infoDialog.setAttribute("open", "");
    });
    const closeInfo = () => {
      if (typeof els.infoDialog.close === "function") els.infoDialog.close();
      else els.infoDialog.removeAttribute("open");
    };
    els.closeInfoBtn.addEventListener("click", closeInfo);
    els.okInfoBtn.addEventListener("click", closeInfo);
    els.infoDialog.addEventListener("click", (e) => {
      if (e.target === els.infoDialog) closeInfo();
    });
  }

  async function boot() {
    initDomRefs();
    initTheme();
    if (window.matchMedia && window.matchMedia("(max-width: 640px)").matches) {
      setFiltersExpanded(false);
    }
    bindEvents();
    renderLoadingSkeletons();

    try {
      const [dirResp, onlineResp] = await Promise.all([
        fetch("./data/directory.json"),
        fetch("./data/online.json"),
      ]);
      if (!dirResp.ok) throw new Error(`Failed to load directory.json (HTTP ${dirResp.status})`);
      if (!onlineResp.ok) throw new Error(`Failed to load online.json (HTTP ${onlineResp.status})`);

      const [dirData, onlineData] = await Promise.all([dirResp.json(), onlineResp.json()]);
      state.dir = dirData;
      state.online = onlineData;

      els.periodBadge.textContent = `${dirData.directory_period || "Current"} \u2022 Static`;
      els.outletsTabCount.textContent = (dirData.total_outlets || 0).toLocaleString();
      els.onlineTabCount.textContent = (onlineData.total || 0).toLocaleString();

      buildSearchIndex(dirData);
      populateOnlineCategories();
      computeAndRender();
      renderOnlineMerchants();
    } catch (err) {
      els.outletsGrid.innerHTML = "";
      els.loadErrorBanner.classList.remove("hidden");
      const protocolHint = window.location.protocol === "file:"
        ? " Open this site via a local HTTP server (e.g. python -m http.server 8090) or GitHub Pages instead of file://."
        : "";
      els.loadErrorBanner.textContent = `Unable to load directory data: ${err.message}.${protocolHint}`;
      els.resultCountText.textContent = "Failed to load directory";
    }
  }

  document.addEventListener("DOMContentLoaded", boot);
})();
