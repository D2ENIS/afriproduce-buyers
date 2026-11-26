function escapeHtml(value) {
  const div = document.createElement("div");
  div.textContent = value || "";
  return div.innerHTML;
}

function categoryBadgeClass(category) {
  return (category || "").toLowerCase().includes("coffee") ? "tag coffee-tag" : "tag";
}

function offeringImagePath(item) {
  const text = `${item.title || ""} ${item.category || ""}`.toLowerCase();
  if (text.includes("coffee")) {
    return encodeURI("/static/images/roasted coffee.jpg");
  }
  if (text.includes("pineapple") || text.includes("fruit") || text.includes("organic")) {
    return encodeURI("/static/images/pineapples.jpg");
  }
  return encodeURI("/static/images/matooke.jpg");
}

async function refreshStats() {
  try {
    const [allRes, leadsRes] = await Promise.all([
      fetch("/api/goods-buyers"),
      fetch("/api/buyer-leads")
    ]);
    if (allRes.ok) {
      const allData = await allRes.json();
      const buyers = allData.buyers || [];
      const coffeeCount = buyers.filter((b) => (b.category || "").toLowerCase() === "coffee").length;
      const foodCount = buyers.filter((b) => (b.category || "").toLowerCase() === "organic fresh food").length;

      const coffeeEl = document.getElementById("statCoffeeCount");
      const foodEl = document.getElementById("statFoodCount");
      if (coffeeEl) coffeeEl.textContent = String(coffeeCount);
      if (foodEl) foodEl.textContent = String(foodCount);
    }
    if (leadsRes.ok) {
      const leadsData = await leadsRes.json();
      const countText = String(leadsData.count ?? 0);
      const savedEl = document.getElementById("statSavedLeads");
      const inquiryCountEl = document.getElementById("inquiryLeadsCount");
      if (savedEl) savedEl.textContent = countText;
      if (inquiryCountEl) inquiryCountEl.textContent = countText;
    }
  } catch (err) {
    // Keep existing UI numbers if a background check fails
  }
}

async function loadOfferings() {
  const grid = document.getElementById("offeringsGrid");
  if (!grid) return;

  const q = encodeURIComponent(document.getElementById("searchInput")?.value || "");
  const category = encodeURIComponent(document.getElementById("categorySelect")?.value || "all");

  try {
    const res = await fetch(`/api/offerings?q=${q}&category=${category}`);
    if (!res.ok) throw new Error("Failed to fetch offerings");
    const data = await res.json();

    if (!data.offerings.length) {
      grid.innerHTML = "<div class='card'><p class='meta'>No coffee or organic food lines match your filter.</p></div>";
      return;
    }

    grid.innerHTML = data.offerings.map((item) => `
      <article class="card">
        <div>
          <img class="card-img" src="${escapeHtml(offeringImagePath(item))}" alt="${escapeHtml(item.title)}" />
          <h3>${escapeHtml(item.title)}</h3>
          <p class="meta"><strong>Origin:</strong> ${escapeHtml(item.origin)}</p>
          <p class="meta"><strong>Order Scale:</strong> ${escapeHtml(item.moq)} · ${escapeHtml(item.supply_window)}</p>
          <p style="margin: 8px 0 0;">${escapeHtml(item.summary)}</p>
          <div class="tags">
            <span class="${categoryBadgeClass(item.category)}">${escapeHtml(item.category)}</span>
            ${(item.highlights || []).map((tag) => `<span class="tag">${escapeHtml(tag)}</span>`).join("")}
          </div>
        </div>
        <button type="button" onclick="selectProduce(${JSON.stringify(item.title)})">Request Quote</button>
      </article>
    `).join("");
  } catch (err) {
    grid.innerHTML = "<div class='card'><p class='meta'>Could not load produce lines right now.</p></div>";
  }
}

async function loadGoodsBuyers(showPullStatus = false) {
  const grid = document.getElementById("buyersGrid");
  const statusEl = document.getElementById("buyersPullStatus");
  if (!grid) return;

  const q = encodeURIComponent(document.getElementById("buyerSearchInput")?.value || "");
  const category = encodeURIComponent(document.getElementById("buyerCategorySelect")?.value || "all");

  try {
    const res = await fetch(`/api/goods-buyers?q=${q}&category=${category}`);
    if (!res.ok) throw new Error("Failed to pull buyers");
    const data = await res.json();

    const buyersCountEl = document.getElementById("statBuyersCount");
    if (buyersCountEl) buyersCountEl.textContent = String(data.count ?? 0);

    if (statusEl && showPullStatus) {
      statusEl.style.color = "#145c34";
      statusEl.textContent = data.feed_configured
        ? `Pulled ${data.count} matching buyer request(s) (including local/configured feed).`
        : `Showing ${data.count} matching buyer request(s). Set BUYER_FEED_URL=sample_buyers.json to pull local feed items too.`;
    }

    if (!data.buyers || !data.buyers.length) {
      grid.innerHTML = "<div class='card'><p class='meta'>No buyers match that filter yet.</p></div>";
      return;
    }

    grid.innerHTML = data.buyers.map((buyer) => `
      <article class="card">
        <div>
          <h3>${escapeHtml(buyer.buyer_name)}</h3>
          <p class="meta"><strong>Wants:</strong> ${escapeHtml(buyer.produce_interest)}</p>
          <p class="meta"><strong>Volume:</strong> ${escapeHtml(buyer.estimated_volume)} · <strong>Market:</strong> ${escapeHtml(buyer.destination_market)}</p>
          <p class="meta"><strong>Source:</strong> ${escapeHtml(buyer.source || "Buyer Board")}</p>
          ${buyer.notes ? `<p style="margin: 8px 0 0;">${escapeHtml(buyer.notes)}</p>` : ""}
          <div class="tags">
            <span class="${categoryBadgeClass(buyer.category)}">${escapeHtml(buyer.category || "goods")}</span>
            <span class="tag">${escapeHtml(buyer.destination_market || "Global")}</span>
          </div>
        </div>
        <button type="button" onclick="selectProduce(${JSON.stringify(buyer.produce_interest)})">Match Buyer Request</button>
      </article>
    `).join("");
  } catch (err) {
    grid.innerHTML = "<div class='card'><p class='meta'>Could not load buyer requests right now.</p></div>";
  }
}

function resetFilters() {
  const searchEl = document.getElementById("searchInput");
  const catEl = document.getElementById("categorySelect");
  if (searchEl) searchEl.value = "";
  if (catEl) catEl.value = "all";
  loadOfferings();
}

function selectProduce(title) {
  const encoded = encodeURIComponent(title || "");
  window.location.href = `/inquiry?produce=${encoded}`;
}

function setVolume(vol) {
  const volEl = document.getElementById("estimatedVolume");
  if (volEl) volEl.value = vol;
}

async function submitBuyerInquiry(event) {
  event.preventDefault();
  const statusEl = document.getElementById("buyerStatus");

  const payload = {
    buyer_name: document.getElementById("buyerName").value,
    company: document.getElementById("companyName").value,
    email: document.getElementById("buyerEmail").value,
    destination_market: document.getElementById("destinationMarket").value,
    produce_interest: document.getElementById("produceWanted").value,
    estimated_volume: document.getElementById("estimatedVolume").value,
    notes: document.getElementById("buyerNotes").value
  };

  try {
    const res = await fetch("/api/buyer-leads", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const data = await res.json();

    if (!res.ok) {
      statusEl.style.color = "#b91c1c";
      statusEl.textContent = data.error || "Please check your inquiry details.";
      return;
    }

    statusEl.style.color = "#145c34";
    statusEl.textContent = "Thank you — your buyer inquiry has been saved to buyer_leads.json.";
    document.getElementById("buyerForm").reset();
    refreshStats();
  } catch (err) {
    statusEl.style.color = "#b91c1c";
    statusEl.textContent = "Network error while sending your inquiry.";
  }
}

document.addEventListener("DOMContentLoaded", () => {
  const params = new URLSearchParams(window.location.search);
  const prefillProduce = params.get("produce");
  const produceWantedEl = document.getElementById("produceWanted");
  if (prefillProduce && produceWantedEl) {
    produceWantedEl.value = prefillProduce;
    document.getElementById("buyerName")?.focus();
  }

  document.getElementById("searchInput")?.addEventListener("input", loadOfferings);
  document.getElementById("categorySelect")?.addEventListener("change", loadOfferings);
  document.getElementById("resetBtn")?.addEventListener("click", resetFilters);

  document.getElementById("buyerSearchInput")?.addEventListener("input", () => loadGoodsBuyers(false));
  document.getElementById("buyerCategorySelect")?.addEventListener("change", () => loadGoodsBuyers(false));
  document.getElementById("pullBuyersBtn")?.addEventListener("click", () => loadGoodsBuyers(true));

  document.getElementById("buyerForm")?.addEventListener("submit", submitBuyerInquiry);

  loadOfferings();
  loadGoodsBuyers(false);
  refreshStats();
});