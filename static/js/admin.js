function switchAdminTab(name, btn) {
  document.querySelectorAll(".adm-tab").forEach((el) => (el.style.display = "none"));
  document.getElementById("admTab_" + name).style.display = "block";
  document.querySelectorAll(".tabs .tab-btn").forEach((b) => b.classList.remove("active"));
  btn.classList.add("active");
}

async function loadAdminDashboard() {
  try {
    const [ov, usersRes, catsRes, ordRes, compRes] = await Promise.all([
      apiFetch("/api/admin/overview"),
      apiFetch("/api/admin/users"),
      apiFetch("/api/categories?all=1"),
      apiFetch("/api/admin/orders"),
      apiFetch("/api/admin/complaints"),
    ]);

    const s = ov.stats;
    document.getElementById("admRevenue").innerHTML = `&#8377;${s.total_revenue}`;
    document.getElementById("admSellers").textContent = `${s.total_sellers} (${s.pending_sellers} pending)`;
    document.getElementById("admOrders").textContent = `${s.total_orders} / ${s.total_buyers}`;
    document.getElementById("admComplaints").textContent = String(s.open_complaints);

    document.getElementById("admUsersBody").innerHTML = (usersRes.users || [])
      .map(
        (u) => `
      <tr>
        <td><strong>${escapeHtml(u.name)}</strong>${u.farm_name ? `<div style="font-size:0.78rem;color:var(--muted);">${escapeHtml(u.farm_name)}</div>` : ""}</td>
        <td>${escapeHtml(u.email)}<div style="font-size:0.78rem;color:var(--muted);">${escapeHtml(u.city || "")}</div></td>
        <td><span class="badge badge-pink">${escapeHtml(u.role)}</span></td>
        <td>${u.verified ? '<span class="badge badge-green">Verified</span>' : '<span class="badge badge-amber">Pending</span>'}</td>
        <td>${u.active ? '<span class="badge badge-green">Active</span>' : '<span class="badge badge-red">Suspended</span>'}</td>
        <td style="white-space:nowrap;">
          ${u.role === "seller" ? `<button class="btn btn-outline btn-sm" type="button" onclick="toggleVerify('${u._id}', ${!u.verified})">${u.verified ? "Revoke" : "Verify Seller"}</button>` : ""}
          ${u.role !== "admin" ? `<button class="btn btn-danger btn-sm" type="button" onclick="toggleActive('${u._id}', ${!u.active})">${u.active ? "Suspend" : "Activate"}</button>` : ""}
        </td>
      </tr>`
      )
      .join("");

    document.getElementById("admCatsBody").innerHTML = (catsRes.categories || [])
      .map(
        (c) => `
      <tr>
        <td><strong>${escapeHtml(c.name)}</strong></td>
        <td>${escapeHtml(c.local_name || "")}</td>
        <td>${escapeHtml(c.season || "")}</td>
        <td>${c.active ? '<span class="badge badge-green">Active</span>' : '<span class="badge badge-red">Hidden</span>'}</td>
        <td><button class="btn btn-outline btn-sm" type="button" onclick="toggleCategory('${c._id}', ${!c.active})">${c.active ? "Disable" : "Enable"}</button></td>
      </tr>`
      )
      .join("");

    document.getElementById("admOrdersBody").innerHTML = (ordRes.orders || [])
      .map(
        (o) => `
      <tr>
        <td><strong>${escapeHtml(o.order_number)}</strong></td>
        <td>${escapeHtml(o.buyer_name)}</td>
        <td>${escapeHtml(o.farm_name)}</td>
        <td><strong>&#8377;${o.total}</strong></td>
        <td><span class="badge badge-pink">${escapeHtml(o.status)}</span></td>
        <td>${escapeHtml(o.payment_method)} • <strong>${escapeHtml(o.payment_status)}</strong></td>
        <td>${o.payment_status !== "paid" ? `<button class="btn btn-primary btn-sm" type="button" onclick="markOrderPaid('${o._id}')">Mark Paid</button>` : "-"}</td>
      </tr>`
      )
      .join("");

    const compBox = document.getElementById("admComplaintsList");
    const comps = compRes.complaints || [];
    if (!comps.length) {
      compBox.innerHTML = '<div class="card"><div class="card-body">No complaints or support tickets.</div></div>';
    } else {
      compBox.innerHTML = comps
        .map(
          (cp) => `
        <div class="card" style="margin-bottom:12px;">
          <div class="card-body">
            <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;margin-bottom:6px;">
              <strong>${escapeHtml(cp.subject)}</strong>
              <span class="badge ${cp.status === "Resolved" ? "badge-green" : "badge-pink"}">${escapeHtml(cp.status)}</span>
            </div>
            <div style="font-size:0.82rem;color:var(--muted);margin-bottom:6px;">
              From: ${escapeHtml(cp.user_name)} (${escapeHtml(cp.user_email)}) ${cp.order_number ? "• Order: " + escapeHtml(cp.order_number) : ""}
            </div>
            <p style="margin-bottom:10px;">${escapeHtml(cp.message)}</p>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <input type="text" id="reply_${cp._id}" value="${escapeHtml(cp.admin_reply || "")}" placeholder="Write admin resolution..." style="flex:1;min-width:220px;" />
              <button class="btn btn-primary btn-sm" type="button" onclick="resolveComplaint('${cp._id}', 'Resolved')">Resolve &amp; Notify</button>
            </div>
          </div>
        </div>`
        )
        .join("");
    }
  } catch (err) {
    showToast(err.message, true);
  }
}

async function toggleVerify(id, verified) {
  await apiFetch(`/api/admin/users/${id}`, { method: "PUT", body: { verified } });
  showToast("Seller verification updated");
  loadAdminDashboard();
}

async function toggleActive(id, active) {
  await apiFetch(`/api/admin/users/${id}`, { method: "PUT", body: { active } });
  showToast("User status updated");
  loadAdminDashboard();
}

async function addAdminCategory() {
  try {
    const res = await apiFetch("/api/admin/categories", {
      method: "POST",
      body: {
        name: document.getElementById("newCatName").value,
        local_name: document.getElementById("newCatLocal").value,
        season: document.getElementById("newCatSeason").value,
      },
    });
    showToast(res.message);
    document.getElementById("newCatName").value = "";
    loadAdminDashboard();
  } catch (err) {
    showToast(err.message, true);
  }
}

async function toggleCategory(id, active) {
  await apiFetch(`/api/admin/categories/${id}`, { method: "PUT", body: { active } });
  showToast("Category updated");
  loadAdminDashboard();
}

async function markOrderPaid(id) {
  await apiFetch(`/api/admin/orders/${id}`, { method: "PUT", body: { payment_status: "paid" } });
  showToast("Payment marked as paid");
  loadAdminDashboard();
}

async function resolveComplaint(id, status) {
  const reply = document.getElementById("reply_" + id).value;
  await apiFetch(`/api/admin/complaints/${id}`, { method: "PUT", body: { status, admin_reply: reply } });
  showToast("Complaint resolved & user notified");
  loadAdminDashboard();
}

async function saveMarketRate() {
  try {
    const res = await apiFetch("/api/admin/market-prices", {
      method: "POST",
      body: {
        category: document.getElementById("admMpCat").value,
        market_name: document.getElementById("admMpMarket").value,
        unit: document.getElementById("admMpUnit").value,
        min_price: document.getElementById("admMpMin").value,
        modal_price: document.getElementById("admMpModal").value,
        max_price: document.getElementById("admMpMax").value,
      },
    });
    showToast(res.message);
  } catch (err) {
    showToast(err.message, true);
  }
}

document.addEventListener("DOMContentLoaded", loadAdminDashboard);
