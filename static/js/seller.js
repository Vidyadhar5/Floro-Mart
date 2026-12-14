let sellerFlowersCache = [];

const PREVIEW_PHOTO_MAP = {
  "Rose|red": "/static/images/flowers/red-rose.png",
  "Rose|pink": "/static/images/flowers/pink-rose.png",
  "Rose|yellow": "/static/images/flowers/yellow-rose.png",
  "Rose|white": "/static/images/flowers/white-rose.png",
  "Rose|orange": "/static/images/flowers/orange-rose.png",
  "Rose|purple": "/static/images/flowers/purple-rose.png",
  "Rose|peach": "/static/images/flowers/peach-rose.png",
  "Jasmine (Mallige)|white": "/static/images/flowers/white-jasmine.png",
  "Marigold (Chendu Hoovu)|orange": "/static/images/flowers/orange-marigold.png",
  "Marigold (Chendu Hoovu)|yellow": "/static/images/flowers/yellow-marigold.png",
  "Chrysanthemum (Chamanthi)|white": "/static/images/flowers/white-chrysanthemum.png",
  "Chrysanthemum (Chamanthi)|yellow": "/static/images/flowers/yellow-chrysanthemum.png",
  "Chrysanthemum (Chamanthi)|purple": "/static/images/flowers/purple-chrysanthemum.png",
  "Lotus|pink": "/static/images/flowers/pink-lotus.png",
  "Lotus|white": "/static/images/flowers/white-lotus.png",
  "Lily|pink": "/static/images/flowers/pink-lily.png",
  "Lily|white": "/static/images/flowers/white-lily.png",
  "Lily|orange": "/static/images/flowers/orange-lily.png",
  "Sunflower|yellow": "/static/images/flowers/yellow-sunflower.png",
  "Kanakambara|orange": "/static/images/flowers/orange-kanakambara.png",
  "Gerbera|pink": "/static/images/flowers/pink-gerbera.png",
  "Gerbera|red": "/static/images/flowers/red-gerbera.png",
  "Gerbera|yellow": "/static/images/flowers/yellow-gerbera.png",
  "Crossandra|orange": "/static/images/flowers/orange-crossandra.png",
  "Crossandra|yellow": "/static/images/flowers/yellow-crossandra.png",
  "Orchid|purple": "/static/images/flowers/purple-orchid.png",
  "Orchid|white": "/static/images/flowers/white-orchid.png",
  "Tulip|red": "/static/images/flowers/red-tulip.png",
  "Tulip|yellow": "/static/images/flowers/yellow-tulip.png",
  "Tuberose (Rajnigandha)|white": "/static/images/flowers/white-tuberose.png",
  "Hibiscus (Dasavala)|red": "/static/images/flowers/red-hibiscus.png",
  "Carnation|pink": "/static/images/flowers/pink-carnation.png",
};

const CATEGORY_FALLBACK_IMG = {
  "Rose": "/static/images/flowers/red-rose.png",
  "Jasmine (Mallige)": "/static/images/flowers/white-jasmine.png",
  "Marigold (Chendu Hoovu)": "/static/images/flowers/orange-marigold.png",
  "Chrysanthemum (Chamanthi)": "/static/images/flowers/yellow-chrysanthemum.png",
  "Lotus": "/static/images/flowers/pink-lotus.png",
  "Lily": "/static/images/flowers/pink-lily.png",
  "Sunflower": "/static/images/flowers/yellow-sunflower.png",
  "Kanakambara": "/static/images/flowers/orange-kanakambara.png",
  "Gerbera": "/static/images/flowers/pink-gerbera.png",
  "Crossandra": "/static/images/flowers/orange-crossandra.png",
  "Orchid": "/static/images/flowers/purple-orchid.png",
  "Tulip": "/static/images/flowers/red-tulip.png",
  "Tuberose (Rajnigandha)": "/static/images/flowers/white-tuberose.png",
  "Hibiscus (Dasavala)": "/static/images/flowers/red-hibiscus.png",
  "Carnation": "/static/images/flowers/pink-carnation.png",
};

function updateFlowerPreview() {
  const nameEl = document.getElementById("flName");
  const catEl = document.getElementById("flCategory");
  const colEl = document.getElementById("flColor");
  const imgEl = document.getElementById("previewFlowerImg");
  if (!catEl || !imgEl) return;

  const cat = catEl.value;
  const col = (colEl?.value || "Red").toLowerCase();
  const name = nameEl?.value.trim() || `${colEl?.value || ""} ${cat}`;
  document.getElementById("previewFlowerName").textContent = name;
  document.getElementById("previewFlowerMeta").textContent = `${cat} • ${colEl?.value || ""}`;

  const fileInput = document.getElementById("flImage");
  if (!fileInput || !fileInput.files || !fileInput.files.length) {
    imgEl.src = PREVIEW_PHOTO_MAP[`${cat}|${col}`] || CATEGORY_FALLBACK_IMG[cat] || "/static/images/flowers/red-rose.png";
  }

  const price = Number(document.getElementById("flPrice")?.value || 0);
  const unit = document.getElementById("flUnit")?.value || "kg";
  const minBulk = Number(document.getElementById("flMinBulk")?.value || 10);
  const disc = Number(document.getElementById("flBulkDisc")?.value || 0);
  const bulkOk = document.getElementById("flBulkOk")?.checked;
  const bulkEl = document.getElementById("previewBulkInfo");
  if (bulkEl) {
    if (bulkOk && price > 0 && disc > 0) {
      const bulkPrice = (price * (1 - disc / 100)).toFixed(1);
      bulkEl.textContent = `Bulk Offer: ₹${bulkPrice}/${unit} for ${minBulk}+ ${unit} (-${disc}%)`;
    } else {
      bulkEl.textContent = price > 0 ? `Direct Price: ₹${price}/${unit}` : "";
    }
  }
}

function previewUploadedImage(input) {
  if (input.files && input.files[0]) {
    const reader = new FileReader();
    reader.onload = (e) => {
      document.getElementById("previewFlowerImg").src = e.target.result;
    };
    reader.readAsDataURL(input.files[0]);
  } else {
    updateFlowerPreview();
  }
}

function resetFlowerForm() {
  document.getElementById("editFlowerId").value = "";
  document.getElementById("formTitle").textContent = "Add New Flower for Sale";
  document.getElementById("saveFlowerBtn").textContent = "Publish Flower";
  document.getElementById("flowerForm").reset();
  document.getElementById("flBulkOk").checked = true;
  document.getElementById("flHarvestDate").value = new Date().toISOString().slice(0, 10);
  updateFlowerPreview();
}

function editFlower(id) {
  const f = sellerFlowersCache.find((x) => x._id === id);
  if (!f) return;
  document.getElementById("editFlowerId").value = f._id;
  document.getElementById("formTitle").textContent = "Edit Flower: " + f.name;
  document.getElementById("saveFlowerBtn").textContent = "Update Flower";
  document.getElementById("flName").value = f.name;
  document.getElementById("flCategory").value = f.category;
  document.getElementById("flColor").value = f.color || "Red";
  document.getElementById("flVariety").value = f.variety || "";
  document.getElementById("flPrice").value = f.price;
  document.getElementById("flUnit").value = f.unit;
  document.getElementById("flStock").value = f.stock_qty;
  document.getElementById("flFreshness").value = f.freshness_grade || "Grade A Morning Harvest";
  document.getElementById("flHarvestDate").value = (f.harvest_date || "").slice(0, 10);
  document.getElementById("flShelfLife").value = f.shelf_life_days || 4;
  document.getElementById("flSeason").value = f.seasonal_availability || "Year-round";
  document.getElementById("flMinBulk").value = f.min_bulk_qty || 10;
  document.getElementById("flBulkDisc").value = f.bulk_discount_pct || 15;
  document.getElementById("flBulkOk").checked = Boolean(f.bulk_available);
  document.getElementById("flDesc").value = f.description || "";
  document.getElementById("previewFlowerImg").src = f.image_url;
  updateFlowerPreview();
  window.scrollTo({ top: 100, behavior: "smooth" });
}

async function deleteFlower(id) {
  if (!confirm("Delete this flower listing permanently?")) return;
  try {
    const res = await apiFetch(`/api/flowers/${id}`, { method: "DELETE" });
    showToast(res.message);
    loadSellerInventory();
  } catch (err) { showToast(err.message, true); }
}

async function quickPatchFlower(id, payload, msg) {
  try {
    await apiFetch(`/api/flowers/${id}/quick-update`, { method: "PATCH", body: payload });
    if (msg) showToast(msg);
    loadSellerInventory();
  } catch (err) { showToast(err.message, true); }
}

function renderSellerInventory() {
  const tbody = document.getElementById("sellerFlowersBody");
  if (!tbody) return;
  const q = (document.getElementById("invSearch")?.value || "").toLowerCase();
  const filter = document.getElementById("invFilter")?.value || "all";

  let items = sellerFlowersCache;
  if (q) {
    items = items.filter((f) =>
      `${f.name} ${f.category} ${f.color}`.toLowerCase().includes(q)
    );
  }
  if (filter === "active") items = items.filter((f) => f.active);
  else if (filter === "paused") items = items.filter((f) => !f.active);
  else if (filter === "low") items = items.filter((f) => f.stock_qty < 15);

  if (!items.length) {
    tbody.innerHTML = '<tr><td colspan="5">No matching flower listings found.</td></tr>';
    return;
  }

  tbody.innerHTML = items.map((f) => `
    <tr style="${f.active ? "" : "opacity:0.65;background:#fafafa;"}">
      <td>
        <div style="display:flex;align-items:center;gap:10px;">
          <img src="${escapeHtml(f.image_url)}" style="width:46px;height:46px;border-radius:8px;object-fit:cover;" />
          <div>
            <strong>${escapeHtml(f.name)}</strong>
            <div style="font-size:0.78rem;color:var(--muted);">${escapeHtml(f.category)} • ${escapeHtml(f.color || "")}</div>
          </div>
        </div>
      </td>
      <td>
        <strong>&#8377;${f.price}</strong>/${escapeHtml(f.unit)}
        <div style="font-size:0.74rem;color:var(--muted);">${f.bulk_available ? `Bulk -${f.bulk_discount_pct}%` : "Retail"}</div>
      </td>
      <td>
        <div style="display:flex;align-items:center;gap:6px;">
          <button class="btn btn-outline btn-sm" style="padding:2px 8px;" type="button" onclick="quickPatchFlower('${f._id}', {stock_delta: -5})">-5</button>
          <span style="min-width:52px;text-align:center;font-weight:700;">${f.stock_qty} ${escapeHtml(f.unit)}</span>
          <button class="btn btn-outline-seller btn-sm" style="padding:2px 8px;" type="button" onclick="quickPatchFlower('${f._id}', {stock_delta: 10})">+10</button>
        </div>
        ${f.stock_qty < 15 ? '<span class="badge badge-red" style="margin-top:4px;">Low Stock</span>' : ""}
      </td>
      <td>
        <button class="badge ${f.active ? "badge-seller" : "badge-amber"}" style="border:none;cursor:pointer;" type="button"
          onclick="quickPatchFlower('${f._id}', {active: ${!f.active}}, '${f.active ? "Listing paused" : "Listing activated"}')">
          ${f.active ? "Active (Pause)" : "Paused (Resume)"}
        </button>
      </td>
      <td style="white-space:nowrap;">
        <button class="btn btn-outline btn-sm" type="button" onclick="editFlower('${f._id}')">Edit</button>
        <button class="btn btn-danger btn-sm" type="button" onclick="deleteFlower('${f._id}')">Delete</button>
      </td>
    </tr>
  `).join("");
}

async function loadSellerInventory() {
  try {
    const flData = await apiFetch(`/api/flowers?seller_id=${SELLER_ID}&include_all=1`);
    sellerFlowersCache = flData.flowers || [];
    renderSellerInventory();
  } catch (err) { showToast(err.message, true); }
}

document.getElementById("flowerForm")?.addEventListener("submit", async (e) => {
  e.preventDefault();
  const editId = document.getElementById("editFlowerId").value;
  const fd = new FormData();
  fd.append("name", document.getElementById("flName").value);
  fd.append("category", document.getElementById("flCategory").value);
  fd.append("color", document.getElementById("flColor").value);
  fd.append("variety", document.getElementById("flVariety").value);
  fd.append("price", document.getElementById("flPrice").value);
  fd.append("unit", document.getElementById("flUnit").value);
  fd.append("stock_qty", document.getElementById("flStock").value);
  fd.append("freshness_grade", document.getElementById("flFreshness").value);
  fd.append("harvest_date", document.getElementById("flHarvestDate").value);
  fd.append("shelf_life_days", document.getElementById("flShelfLife").value);
  fd.append("seasonal_availability", document.getElementById("flSeason").value);
  fd.append("min_bulk_qty", document.getElementById("flMinBulk").value);
  fd.append("bulk_discount_pct", document.getElementById("flBulkDisc").value);
  fd.append("description", document.getElementById("flDesc").value);
  fd.append("bulk_available", document.getElementById("flBulkOk").checked ? "true" : "false");
  const imgFile = document.getElementById("flImage").files[0];
  if (imgFile) fd.append("image", imgFile);

  try {
    const url = editId ? `/api/flowers/${editId}` : "/api/flowers";
    const method = editId ? "PUT" : "POST";
    const res = await apiFetch(url, { method, body: fd });
    showToast(res.message);
    resetFlowerForm();
    loadSellerInventory();
  } catch (err) { showToast(err.message, true); }
});

document.addEventListener("DOMContentLoaded", () => {
  const hd = document.getElementById("flHarvestDate");
  if (hd) hd.value = new Date().toISOString().slice(0, 10);
  updateFlowerPreview();
  loadSellerInventory();
});
