function applyQuickShopPreset(cat, bulkOnly, btn) {
  document.querySelectorAll(".vibe-pill").forEach((b) => b.classList.remove("active"));
  if (btn) btn.classList.add("active");
  const catEl = document.getElementById("filterCategory");
  const bulkEl = document.getElementById("filterBulk");
  if (catEl) catEl.value = cat;
  if (bulkEl) bulkEl.checked = bulkOnly;
  loadShopFlowers();
}

async function loadShopFlowers() {
  const q = document.getElementById("filterQ")?.value || "";
  const category = document.getElementById("filterCategory")?.value || "all";
  const color = document.getElementById("filterColor")?.value || "all";
  const city = document.getElementById("filterCity")?.value || "all";
  const maxPrice = document.getElementById("filterMaxPrice")?.value || "";
  const sort = document.getElementById("filterSort")?.value || "featured";
  const bulkOnly = document.getElementById("filterBulk")?.checked ? "1" : "0";

  const params = new URLSearchParams({ q, category, color, city, max_price: maxPrice, sort, bulk_only: bulkOnly });
  const grid = document.getElementById("shopGrid");
  const countEl = document.getElementById("shopCount");

  try {
    const data = await apiFetch("/api/flowers?" + params.toString());
    const flowers = data.flowers || [];
    const wishSet = new Set(window.USER_WISHLIST_IDS || []);
    countEl.textContent = `Showing ${flowers.length} farm-fresh flower listing(s) • Distances calculated from ${data.buyer_city}`;

    if (!flowers.length) {
      grid.innerHTML = `
        <div class="card" style="grid-column:1/-1;padding:32px;text-align:center;">
          <h3>No matching flowers found</h3>
          <p style="color:var(--muted);margin-top:6px;">Try clearing your color, price limit, or selecting All Categories.</p>
        </div>`;
      return;
    }

    grid.innerHTML = flowers
      .map(
        (f) => `
      <div class="card product-card-3d">
        <div class="product-img-wrap">
          <a href="/product/${f._id}" style="display:block;height:100%;">
            <img src="${escapeHtml(f.image_url)}" alt="${escapeHtml(f.name)}" />
          </a>
          <span class="badge badge-green fresh-float">${f.freshness.freshness_pct}% Fresh</span>
          <button class="wish-heart-btn ${wishSet.has(f._id) ? "active" : ""}" type="button" data-wish-id="${f._id}" onclick="toggleWishlist('${f._id}', this)" title="Save to Wishlist">&#9829;</button>
          ${f.bulk_available ? `<span class="badge badge-pink bulk-float" style="top:auto;bottom:10px;right:10px;">Bulk -${Math.round(f.bulk_discount_pct)}%</span>` : ""}
        </div>
        <div class="card-body">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
            <span style="font-size:0.75rem;color:var(--pink-600);font-weight:700;">${escapeHtml(f.category)}</span>
            ${colorSwatchHtml(f.color)}
          </div>
          <a href="/product/${f._id}" style="font-weight:700;font-size:1.02rem;display:block;margin:4px 0 2px;">${escapeHtml(f.name)}</a>
          <div style="font-size:0.8rem;color:var(--muted);">
            <a href="/farm/${f.seller_id}" style="color:var(--green-700);font-weight:600;">${escapeHtml(f.farm_name)}</a> ${f.seller_verified ? '<span class="badge badge-green">Verified</span>' : ""}
          </div>
          <div style="font-size:0.78rem;color:var(--muted);margin-top:4px;">
            ${escapeHtml(f.city)} (~${f.distance_km} km) • ${escapeHtml(f.freshness.age_text)} • &#11088; ${f.rating || 5.0}
          </div>
          <div style="font-size:0.76rem;color:var(--green-700);margin-top:3px;">
            Stock: ${f.stock_qty} ${escapeHtml(f.unit)} • Save &#8377;${f.middleman_savings}/${escapeHtml(f.unit)} direct
          </div>
          <div class="price-row">
            <div>
              <span class="price-main">&#8377;${f.price}</span>
              <span style="font-size:0.82rem;color:var(--muted);">/ ${escapeHtml(f.unit)}</span>
            </div>
            <span class="price-strike">&#8377;${f.market_reference_price}</span>
          </div>
          <div style="display:flex;gap:8px;">
            <button class="btn btn-primary btn-sm" style="flex:1;" type="button" onclick="addToCart('${f._id}', 1, this)">Add to Cart</button>
            <a class="btn btn-outline btn-sm" href="/product/${f._id}">Details</a>
          </div>
        </div>
      </div>`
      )
      .join("");
    if (typeof initCardTiltEffect === "function") initCardTiltEffect();
  } catch (err) {
    showToast(err.message, true);
  }
}

document.addEventListener("DOMContentLoaded", () => {
  const urlSort = new URLSearchParams(window.location.search).get("sort");
  if (urlSort && document.getElementById("filterSort")) {
    document.getElementById("filterSort").value = urlSort;
  }
  loadShopFlowers();
  document.getElementById("filterQ")?.addEventListener("keydown", (e) => {
    if (e.key === "Enter") loadShopFlowers();
  });
});
