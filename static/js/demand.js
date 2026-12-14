async function loadDemandPredictions() {
  const occasion = document.getElementById("predOccasion").value;
  const month = document.getElementById("predMonth").value;
  const cards = document.getElementById("demandCards");
  const banner = document.getElementById("occasionBanner");
  const badge = document.getElementById("modelBadge");

  try {
    const data = await apiFetch("/api/demand-prediction?" + new URLSearchParams({ occasion, month }));
    badge.textContent = "RandomForest AI Ready";
    banner.innerHTML = `<strong>${escapeHtml(data.occasion_label)}</strong> — ${escapeHtml(data.occasion_note)}<br/><span style="font-size:0.82rem;color:var(--muted);">${escapeHtml(data.model_info)}</span>`;

    const preds = data.predictions || [];
    const maxUnits = Math.max(...preds.map((p) => p.predicted_units), 1);

    cards.innerHTML = preds
      .map((p) => {
        const barPct = Math.max(12, Math.round((p.predicted_units / maxUnits) * 100));
        const lvlBadge =
          p.demand_level === "High Surge"
            ? "badge-pink"
            : p.demand_level === "Elevated"
            ? "badge-green"
            : "badge-amber";
        return `
        <div class="card">
          <div class="card-body">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
              <h3 style="font-size:1.08rem;">${escapeHtml(p.category)}</h3>
              <span class="badge ${lvlBadge}">${p.surge_pct >= 0 ? "+" : ""}${p.surge_pct}% • ${escapeHtml(p.demand_level)}</span>
            </div>
            <div style="display:flex;justify-content:space-between;font-size:0.84rem;color:var(--muted);margin-bottom:6px;">
              <span>Baseline Avg: <strong>${p.baseline_units} units</strong></span>
              <span>Predicted Demand: <strong style="color:var(--green-700);">${p.predicted_units} units</strong></span>
            </div>
            <div class="bar-track" style="margin-bottom:10px;">
              <div class="bar-fill" style="width:${barPct}%;"></div>
            </div>
            <div style="font-size:0.82rem;color:var(--text);">
              &#127793; <strong>Farmer Action:</strong> ${escapeHtml(p.stock_tip)}<br/>
              &#128200; <strong>Price Outlook:</strong> ${escapeHtml(p.price_tip)}
            </div>
          </div>
        </div>`;
      })
      .join("");
  } catch (err) {
    showToast(err.message, true);
  }
}

document.addEventListener("DOMContentLoaded", () => {
  const curMonth = String(new Date().getMonth() + 1);
  const sel = document.getElementById("predMonth");
  if (sel) sel.value = curMonth;
  loadDemandPredictions();
});
