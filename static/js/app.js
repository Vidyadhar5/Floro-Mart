const COLOR_HEX = {
  Red: "#d92d48",
  Pink: "#f06292",
  Yellow: "#f6c927",
  White: "#ffffff",
  Orange: "#f57c20",
  Purple: "#8e44ad",
  Peach: "#f7a379",
};

function colorSwatchHtml(colorName) {
  if (!colorName) return "";
  const hex = COLOR_HEX[colorName] || "#e05a87";
  return `<span class="badge badge-color"><span class="color-dot" style="background:${hex};"></span>${escapeHtml(colorName)}</span>`;
}

function showToast(message, isError = false) {
  const box = document.getElementById("toastContainer");
  if (!box) return;
  const el = document.createElement("div");
  el.className = "toast" + (isError ? " error" : "");
  el.textContent = message;
  box.appendChild(el);
  setTimeout(() => el.remove(), 3400);
}

async function apiFetch(url, options = {}) {
  const opts = { ...options };
  if (!(opts.body instanceof FormData) && opts.body && typeof opts.body !== "string") {
    opts.headers = { "Content-Type": "application/json", ...(opts.headers || {}) };
    opts.body = JSON.stringify(opts.body);
  }
  const res = await fetch(url, opts);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error || "Request failed");
  }
  return data;
}

function updateCartBadge(count) {
  const pill = document.getElementById("navCartCount");
  if (pill) {
    pill.textContent = String(count);
    pill.classList.remove("cart-pop");
    void pill.offsetWidth;
    pill.classList.add("cart-pop");
  }
}

function updateWishlistBadge(count) {
  const pill = document.getElementById("navWishCount");
  if (pill) {
    pill.textContent = String(count);
    pill.classList.remove("cart-pop");
    void pill.offsetWidth;
    pill.classList.add("cart-pop");
  }
}

async function toggleWishlist(flowerId, btnEl = null) {
  try {
    const res = await apiFetch("/api/wishlist/toggle", {
      method: "POST",
      body: { flower_id: flowerId },
    });
    window.USER_WISHLIST_IDS = res.wishlist_ids || [];
    updateWishlistBadge(res.count || 0);
    document.querySelectorAll(`[data-wish-id="${flowerId}"]`).forEach((el) => {
      el.classList.toggle("active", Boolean(res.saved));
      if (el.tagName === "BUTTON" && !el.classList.contains("wish-heart-btn")) {
        el.innerHTML = res.saved ? "&#9829; Saved in Wishlist" : "&#9829; Save to Wishlist";
      }
    });
    if (btnEl) {
      btnEl.classList.toggle("active", Boolean(res.saved));
    }
    showToast(res.message);
  } catch (err) {
    if (err.message.toLowerCase().includes("authentication")) {
      showToast("Please sign in as a Buyer to save favorites", true);
      setTimeout(() => (window.location.href = "/buyer/login"), 900);
      return;
    }
    showToast(err.message, true);
  }
}

function flyFlowerToCart(sourceBtn) {
  const cartPill = document.getElementById("navCartCount");
  if (!sourceBtn || !cartPill || typeof sourceBtn.closest !== "function") return;
  const card = sourceBtn.closest(".card");
  const img = card ? card.querySelector("img") : null;
  if (!img) return;

  const startRect = img.getBoundingClientRect();
  const endRect = cartPill.getBoundingClientRect();
  const thumb = document.createElement("img");
  thumb.src = img.src;
  thumb.className = "flying-flower-thumb";
  thumb.style.left = `${startRect.left + startRect.width * 0.35}px`;
  thumb.style.top = `${startRect.top + startRect.height * 0.35}px`;
  document.body.appendChild(thumb);

  requestAnimationFrame(() => {
    thumb.style.transform = `translate(${endRect.left - (startRect.left + startRect.width * 0.35)}px, ${endRect.top - (startRect.top + startRect.height * 0.35)}px) scale(0.24) rotate(24deg)`;
    thumb.style.opacity = "0.15";
  });
  setTimeout(() => thumb.remove(), 680);
}

async function addToCart(flowerId, quantity = 1, sourceBtn = null) {
  try {
    const res = await apiFetch("/api/cart", {
      method: "POST",
      body: { flower_id: flowerId, quantity: Number(quantity) || 1 },
    });
    flyFlowerToCart(sourceBtn);
    updateCartBadge(res.item_count);
    showToast(res.message || "Added to cart!");
  } catch (err) {
    if (err.message.toLowerCase().includes("authentication")) {
      showToast("Please sign in as a Buyer to add flowers to cart", true);
      setTimeout(() => (window.location.href = "/buyer/login"), 900);
      return;
    }
    showToast(err.message, true);
  }
}

async function logoutUser() {
  try {
    await apiFetch("/api/auth/logout", { method: "POST" });
    window.location.href = "/login";
  } catch (err) {
    showToast(err.message, true);
  }
}

async function loadNotifications() {
  const drop = document.getElementById("notifDropdown");
  if (!drop) return;
  try {
    const data = await apiFetch("/api/notifications");
    const list = document.getElementById("notifList");
    const pill = document.getElementById("navNotifCount");
    if (pill) pill.textContent = String(data.unread_count || 0);
    if (!data.notifications.length) {
      list.innerHTML = '<p style="color:var(--muted);font-size:0.85rem;">No notifications yet.</p>';
      return;
    }
    list.innerHTML = data.notifications
      .map(
        (n) => `
        <div class="notif-item ${n.read ? "" : "unread"}">
          <strong>${escapeHtml(n.title)}</strong>
          <div style="color:var(--muted);margin-top:2px;">${escapeHtml(n.message)}</div>
        </div>`
      )
      .join("");
  } catch {
    // ignore
  }
}

async function markAllNotificationsRead() {
  try {
    await apiFetch("/api/notifications/read", { method: "POST" });
    await loadNotifications();
  } catch (err) {
    showToast(err.message, true);
  }
}

function escapeHtml(str) {
  return String(str || "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function initRealFlowerCanvas() {
  const canvas = document.getElementById("flowerAnimationCanvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  // Real-world colorful Rose cutouts & real Rose petals (Red, Yellow, Pink, Orange, White, Purple, Peach)
  const roseSpecs = [
    { src: "/static/images/flowers/cutouts/rose-red.png", glow: "rgba(217, 45, 72, 0.22)" },
    { src: "/static/images/flowers/cutouts/rose-yellow.png", glow: "rgba(246, 201, 39, 0.22)" },
    { src: "/static/images/flowers/cutouts/rose-pink.png", glow: "rgba(240, 98, 146, 0.22)" },
    { src: "/static/images/flowers/cutouts/rose-orange.png", glow: "rgba(245, 124, 32, 0.22)" },
    { src: "/static/images/flowers/cutouts/rose-white.png", glow: "rgba(255, 240, 245, 0.28)" },
    { src: "/static/images/flowers/cutouts/rose-purple.png", glow: "rgba(142, 68, 173, 0.22)" },
    { src: "/static/images/flowers/cutouts/rose-peach.png", glow: "rgba(247, 163, 121, 0.24)" },
  ];
  const petalUrls = [
    "/static/images/flowers/cutouts/petal-red.png",
    "/static/images/flowers/cutouts/petal-yellow.png",
    "/static/images/flowers/cutouts/petal-pink.png",
    "/static/images/flowers/cutouts/petal-orange.png",
    "/static/images/flowers/cutouts/petal-white.png",
    "/static/images/flowers/cutouts/petal-purple.png",
    "/static/images/flowers/cutouts/petal-peach.png",
  ];

  const dewDrops = Array.from({ length: 34 }, (_, idx) => ({
    xRatio: (idx * 0.113) % 1,
    yRatio: (idx * 0.197) % 1,
    r: 1.6 + (idx % 3) * 1.1,
    twinklePhase: idx * 0.7,
    twinkleSpeed: 0.03 + (idx % 4) * 0.01,
    driftY: -0.18 - (idx % 3) * 0.08,
    driftX: (idx % 2 === 0 ? 1 : -1) * 0.12,
    tint: idx % 2 === 0 ? "rgba(255, 232, 242," : "rgba(255, 235, 185,",
  }));

  const loadedRoses = [];
  const loadedPetals = [];
  let width = 0;
  let height = 0;
  const mouse = { x: -9999, y: -9999, lastTrailX: -9999, lastTrailY: -9999 };
  const burstParticles = [];

  function resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    width = window.innerWidth;
    height = window.innerHeight;
    canvas.width = Math.floor(width * dpr);
    canvas.height = Math.floor(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  resize();
  window.addEventListener("resize", resize);

  function spawnTrailPetal(x, y, vx, vy, sizeMin, sizeMax, life) {
    if (burstParticles.length > 65) return;
    burstParticles.push({
      imgIdx: Math.floor(Math.random() * petalUrls.length),
      x,
      y,
      vx,
      vy,
      size: sizeMin + Math.random() * (sizeMax - sizeMin),
      rot: Math.random() * Math.PI * 2,
      rotSpeed: (Math.random() - 0.5) * 0.12,
      tilt: Math.random() * Math.PI * 2,
      tiltSpeed: 0.06 + Math.random() * 0.07,
      life,
      maxLife: life,
    });
  }

  window.addEventListener("mousemove", (e) => {
    mouse.x = e.clientX;
    mouse.y = e.clientY;
    const moved = Math.hypot(e.clientX - mouse.lastTrailX, e.clientY - mouse.lastTrailY);
    if (moved > 32) {
      mouse.lastTrailX = e.clientX;
      mouse.lastTrailY = e.clientY;
      spawnTrailPetal(
        e.clientX + (Math.random() - 0.5) * 14,
        e.clientY + (Math.random() - 0.5) * 14,
        (Math.random() - 0.5) * 1.4,
        0.7 + Math.random() * 1.1,
        15,
        24,
        54
      );
    }
  });

  window.addEventListener("click", (e) => {
    for (let i = 0; i < 8; i++) {
      const ang = (Math.PI * 2 * i) / 8 + Math.random() * 0.4;
      const spd = 1.4 + Math.random() * 2.2;
      spawnTrailPetal(
        e.clientX,
        e.clientY,
        Math.cos(ang) * spd,
        Math.sin(ang) * spd - 0.8,
        16,
        26,
        62
      );
    }
  });

  // Layer 1: Blooming & swaying colorful whole Roses arranged organically
  const roses = Array.from({ length: 18 }, (_, idx) => {
    const edgeBias = idx % 3 === 0 ? 0.05 + (idx % 4) * 0.04 : idx % 3 === 1 ? 0.83 + (idx % 3) * 0.05 : 0.18 + ((idx * 0.13) % 0.64);
    const baseSize = idx % 3 === 2 ? 54 : idx % 2 === 0 ? 86 : 70;
    return {
      imgIdx: idx % roseSpecs.length,
      anchorXRatio: edgeBias,
      anchorYRatio: 0.07 + ((idx * 0.17) % 0.86),
      baseSize,
      bloomPhase: idx * 0.85,
      bloomSpeed: 0.02 + (idx % 4) * 0.004,
      swayPhaseX: idx * 1.1,
      swayPhaseY: idx * 0.7,
      swayRadiusX: 20 + (idx % 4) * 9,
      swayRadiusY: 16 + (idx % 3) * 8,
      baseAngle: (idx * 0.4) % (Math.PI * 2),
      rotAmp: 0.24 + (idx % 3) * 0.08,
      maxAlpha: idx % 3 === 2 ? 0.26 : 0.58,
      nudgeX: 0,
      nudgeY: 0,
    };
  });

  // Layer 2: Floating & 3D-fluttering real Rose petals across the viewport
  const petals = Array.from({ length: 26 }, (_, idx) => ({
    imgIdx: idx % petalUrls.length,
    xRatio: (idx * 0.079) % 1,
    yRatio: (idx * 0.137) % 1,
    x: 0,
    y: 0,
    initialized: false,
    size: 18 + (idx % 5) * 4,
    vy: 0.45 + (idx % 4) * 0.22,
    vxDrift: (idx % 2 === 0 ? 1 : -1) * (0.18 + (idx % 3) * 0.1),
    swayPhase: idx * 0.9,
    tiltPhase: idx * 1.3,
    tiltSpeed: 0.032 + (idx % 4) * 0.011,
    rot: (idx * 0.7) % (Math.PI * 2),
    rotSpeed: ((idx % 2 === 0 ? 1 : -1) * (0.012 + (idx % 3) * 0.006)),
    alpha: 0.42 + (idx % 3) * 0.12,
  }));

  let started = false;
  function maybeStart() {
    if (started) return;
    if (loadedRoses.some((im) => im.complete && im.naturalWidth > 0)) {
      started = true;
      requestAnimationFrame(tick);
    }
  }

  roseSpecs.forEach((spec) => {
    const img = new Image();
    img.onload = maybeStart;
    img.src = spec.src;
    loadedRoses.push(img);
  });
  petalUrls.forEach((src) => {
    const img = new Image();
    img.src = src;
    loadedPetals.push(img);
  });

  let lastTime = performance.now();
  function tick(now) {
    const dt = Math.min(32, now - lastTime) / 16.67;
    lastTime = now;
    ctx.clearRect(0, 0, width, height);

    const readyRoses = loadedRoses.filter((im) => im.complete && im.naturalWidth > 0);
    const readyPetals = loadedPetals.filter((im) => im.complete && im.naturalWidth > 0);

    // 1. Draw blooming whole real Roses with soft ambient halo
    if (readyRoses.length) {
      for (const r of roses) {
        const spec = roseSpecs[r.imgIdx % roseSpecs.length];
        const img = readyRoses[r.imgIdx % readyRoses.length];
        r.bloomPhase += r.bloomSpeed * dt;
        r.swayPhaseX += 0.012 * dt;
        r.swayPhaseY += 0.01 * dt;

        const cx = r.anchorXRatio * width + Math.sin(r.swayPhaseX) * r.swayRadiusX;
        const cy = r.anchorYRatio * height + Math.cos(r.swayPhaseY) * r.swayRadiusY;

        const dx = cx + r.nudgeX - mouse.x;
        const dy = cy + r.nudgeY - mouse.y;
        const dist = Math.hypot(dx, dy);
        if (dist > 1 && dist < 165) {
          const push = ((165 - dist) / 165) * 2.1 * dt;
          r.nudgeX += (dx / dist) * push;
          r.nudgeY += (dy / dist) * push;
        }
        r.nudgeX *= 0.95;
        r.nudgeY *= 0.95;

        const bloomWave = 0.5 + 0.5 * Math.sin(r.bloomPhase);
        const scale = 0.74 + bloomWave * 0.34;
        const alpha = r.maxAlpha * (0.5 + bloomWave * 0.5);
        const angle = r.baseAngle + Math.sin(r.swayPhaseX * 0.85) * r.rotAmp;
        const drawSize = r.baseSize * scale;
        const px = cx + r.nudgeX;
        const py = cy + r.nudgeY;

        ctx.save();
        ctx.translate(px, py);
        // Subtle ambient bloom halo
        const grad = ctx.createRadialGradient(0, 0, drawSize * 0.1, 0, 0, drawSize * 0.72);
        grad.addColorStop(0, spec.glow);
        grad.addColorStop(1, "rgba(0,0,0,0)");
        ctx.fillStyle = grad;
        ctx.beginPath();
        ctx.arc(0, 0, drawSize * 0.72, 0, Math.PI * 2);
        ctx.fill();

        ctx.globalAlpha = alpha;
        ctx.rotate(angle);
        ctx.drawImage(img, -drawSize / 2, -drawSize / 2, drawSize, drawSize);
        ctx.restore();
      }
    }

    // 2. Draw 3D-fluttering real Rose petals drifting on warm breeze
    if (readyPetals.length) {
      for (const p of petals) {
        if (!p.initialized) {
          p.x = p.xRatio * width;
          p.y = p.yRatio * height;
          p.initialized = true;
        }
        p.swayPhase += 0.025 * dt;
        p.tiltPhase += p.tiltSpeed * dt;
        p.rot += p.rotSpeed * dt;
        p.x += (p.vxDrift + Math.sin(p.swayPhase) * 0.55) * dt;
        p.y += p.vy * dt;

        // Subtle wind deflection near cursor
        const dx = p.x - mouse.x;
        const dy = p.y - mouse.y;
        const dist = Math.hypot(dx, dy);
        if (dist > 1 && dist < 110) {
          p.x += (dx / dist) * 1.4 * dt;
          p.y += (dy / dist) * 1.0 * dt;
        }

        if (p.y > height + 30) {
          p.y = -28;
          p.x = Math.random() * width;
        }
        if (p.x < -30) p.x = width + 24;
        if (p.x > width + 30) p.x = -24;

        const img = readyPetals[p.imgIdx % readyPetals.length];
        const scaleY = 0.35 + 0.65 * Math.abs(Math.cos(p.tiltPhase));

        ctx.save();
        ctx.globalAlpha = p.alpha;
        ctx.translate(p.x, p.y);
        ctx.rotate(p.rot);
        ctx.scale(1, scaleY);
        ctx.drawImage(img, -p.size / 2, -p.size / 2, p.size, p.size);
        ctx.restore();
      }

      // 3. Draw cursor-trail & click-burst real Rose petals
      for (let i = burstParticles.length - 1; i >= 0; i--) {
        const b = burstParticles[i];
        b.life -= dt;
        if (b.life <= 0) {
          burstParticles.splice(i, 1);
          continue;
        }
        b.x += b.vx * dt;
        b.y += b.vy * dt;
        b.vy += 0.03 * dt;
        b.vx *= 0.985;
        b.rot += b.rotSpeed * dt;
        b.tilt += b.tiltSpeed * dt;

        const img = readyPetals[b.imgIdx % readyPetals.length];
        const fade = Math.max(0, b.life / b.maxLife);
        const scaleY = 0.4 + 0.6 * Math.abs(Math.cos(b.tilt));

        ctx.save();
        ctx.globalAlpha = fade * 0.78;
        ctx.translate(b.x, b.y);
        ctx.rotate(b.rot);
        ctx.scale(1, scaleY);
        ctx.drawImage(img, -b.size / 2, -b.size / 2, b.size, b.size);
        ctx.restore();
      }
    }

    // 4. Shimmering morning dewdrop sparkles
    for (const d of dewDrops) {
      d.twinklePhase += d.twinkleSpeed * dt;
      d.yRatio += (d.driftY * dt) / Math.max(height, 600);
      d.xRatio += (d.driftX * dt) / Math.max(width, 600);
      if (d.yRatio < -0.02) d.yRatio = 1.02;
      if (d.xRatio < -0.02) d.xRatio = 1.02;
      if (d.xRatio > 1.02) d.xRatio = -0.02;

      const x = d.xRatio * width;
      const y = d.yRatio * height;
      const a = 0.16 + 0.36 * (0.5 + 0.5 * Math.sin(d.twinklePhase));
      const g = ctx.createRadialGradient(x, y, 0, x, y, d.r * 3.2);
      g.addColorStop(0, `${d.tint} ${a.toFixed(2)})`);
      g.addColorStop(1, "rgba(255,255,255,0)");
      ctx.fillStyle = g;
      ctx.beginPath();
      ctx.arc(x, y, d.r * 3.2, 0, Math.PI * 2);
      ctx.fill();
    }

    requestAnimationFrame(tick);
  }
}

function initScrollReveal() {
  const targets = document.querySelectorAll(
    ".card, .section-header, .metric-chip, .stat-card, .compare-box, .hero-grid > div"
  );
  if (!targets.length) return;

  if (!("IntersectionObserver" in window)) {
    targets.forEach((el) => el.classList.add("revealed"));
    return;
  }

  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add("revealed");
          observer.unobserve(entry.target);
        }
      });
    },
    { threshold: 0.08, rootMargin: "0px 0px -24px 0px" }
  );

  targets.forEach((el, idx) => {
    el.classList.add("reveal-item");
    el.style.transitionDelay = `${Math.min((idx % 6) * 55, 280)}ms`;
    observer.observe(el);
  });
}

function initCardTiltEffect() {
  const cards = document.querySelectorAll(".product-card-3d, .cat-card");
  if (!cards.length) return;
  cards.forEach((card) => {
    if (card.dataset.tiltBound === "true") return;
    card.dataset.tiltBound = "true";
    card.addEventListener("mousemove", (e) => {
      const rect = card.getBoundingClientRect();
      const x = (e.clientX - rect.left) / rect.width - 0.5;
      const y = (e.clientY - rect.top) / rect.height - 0.5;
      card.style.transform = `perspective(800px) rotateX(${(-y * 6).toFixed(2)}deg) rotateY(${(x * 7).toFixed(2)}deg) translateY(-4px)`;
      card.style.setProperty("--mx", `${((x + 0.5) * 100).toFixed(1)}%`);
      card.style.setProperty("--my", `${((y + 0.5) * 100).toFixed(1)}%`);
    });
    card.addEventListener("mouseleave", () => {
      card.style.transform = "";
    });
  });
}

function initScrollTopButton() {
  const btn = document.getElementById("scrollTopBtn");
  if (!btn) return;
  const toggleBtn = () => {
    btn.classList.toggle("visible", window.scrollY > 360);
  };
  window.addEventListener("scroll", toggleBtn, { passive: true });
  btn.addEventListener("click", () => {
    window.scrollTo({ top: 0, behavior: "smooth" });
  });
  toggleBtn();
}

function initAnimatedCounters() {
  const els = document.querySelectorAll("[data-count-to]");
  if (!els.length) return;
  const runCounter = (el) => {
    const target = Number(el.dataset.countTo || 0);
    const suffix = el.dataset.countSuffix || "";
    const duration = 900;
    const start = performance.now();
    function step(now) {
      const p = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - p, 3);
      el.textContent = `${Math.round(target * eased)}${suffix}`;
      if (p < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  };

  if (!("IntersectionObserver" in window)) {
    els.forEach(runCounter);
    return;
  }
  const obs = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          runCounter(entry.target);
          obs.unobserve(entry.target);
        }
      });
    },
    { threshold: 0.25 }
  );
  els.forEach((el) => obs.observe(el));
}

function initOccasionMoods() {
  const pills = document.querySelectorAll(".vibe-pill");
  const cards = document.querySelectorAll("#featuredFlowersGrid .product-card-3d");
  if (!pills.length || !cards.length) return;

  pills.forEach((pill) => {
    pill.addEventListener("click", () => {
      pills.forEach((p) => p.classList.remove("active"));
      pill.classList.add("active");
      const cats = (pill.dataset.categories || "all").split(",");
      cards.forEach((card) => {
        const cardCat = card.dataset.category || "";
        const match = cats.includes("all") || cats.some((c) => cardCat.includes(c));
        card.style.display = match ? "" : "none";
        if (match) {
          card.classList.add("revealed");
        }
      });
    });
  });
}

function initBouquetBuilder() {
  const studio = document.getElementById("roseBouquetStudio");
  if (!studio) return;

  const counts = {};
  const controls = studio.querySelectorAll("[data-rose-id]");
  const preview = document.getElementById("bouquetBloomPreview");
  const totalBundlesEl = document.getElementById("bouquetTotalBundles");
  const totalPriceEl = document.getElementById("bouquetTotalPrice");
  const addBtn = document.getElementById("addCustomBouquetBtn");

  controls.forEach((row) => {
    counts[row.dataset.roseId] = 0;
  });

  // Start with a colorful 3-rose sample mix (1 Red, 1 Yellow, 1 Pink) if available
  const presetRows = Array.from(controls).slice(0, 3);
  presetRows.forEach((row) => {
    counts[row.dataset.roseId] = 1;
  });

  function renderStudio() {
    let totalBundles = 0;
    let totalPrice = 0;
    const visualRoses = [];

    controls.forEach((row) => {
      const id = row.dataset.roseId;
      const qty = counts[id] || 0;
      const price = Number(row.dataset.rosePrice || 0);
      const cutout = row.dataset.roseCutout;
      const label = row.dataset.roseName;
      row.querySelector(".stem-qty-val").textContent = String(qty);
      totalBundles += qty;
      totalPrice += qty * price;
      for (let i = 0; i < Math.min(qty, 3); i++) {
        visualRoses.push({ cutout, label });
      }
    });

    if (totalBundlesEl) totalBundlesEl.textContent = String(totalBundles);
    if (totalPriceEl) totalPriceEl.textContent = String(Math.round(totalPrice));
    if (preview) {
      if (!visualRoses.length) {
        preview.innerHTML = '<div style="color:var(--muted);font-size:0.9rem;">Select Rose colors on the right to compose your live multi-color bouquet</div>';
      } else {
        preview.innerHTML = visualRoses
          .map(
            (r, i) => `
          <img class="bouquet-bloom-item" src="${escapeHtml(r.cutout)}" alt="${escapeHtml(r.label)}" style="animation-delay:${(i * 0.12).toFixed(2)}s;" />`
          )
          .join("");
      }
    }
  }

  studio.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-stem-delta]");
    if (!btn) return;
    const row = btn.closest("[data-rose-id]");
    if (!row) return;
    const id = row.dataset.roseId;
    const delta = Number(btn.dataset.stemDelta || 0);
    counts[id] = Math.max(0, Math.min(10, (counts[id] || 0) + delta));
    renderStudio();
  });

  if (addBtn) {
    addBtn.addEventListener("click", async () => {
      const entries = Object.entries(counts).filter(([, q]) => q > 0);
      if (!entries.length) {
        showToast("Please pick at least 1 Rose bundle for your bouquet", true);
        return;
      }
      addBtn.disabled = true;
      try {
        let lastCount = 0;
        for (const [id, q] of entries) {
          const res = await apiFetch("/api/cart", {
            method: "POST",
            body: { flower_id: id, quantity: q },
          });
          lastCount = res.item_count;
        }
        updateCartBadge(lastCount);
        showToast("Custom multi-color Rose bouquet added to cart!");
      } catch (err) {
        showToast(err.message, true);
      } finally {
        addBtn.disabled = false;
      }
    });
  }

  renderStudio();
}

function initHeroRoseShowcase() {
  const stage = document.getElementById("heroRoseStage");
  if (!stage) return;
  const slides = stage.querySelectorAll(".rose-slide");
  const dots = stage.querySelectorAll(".rose-dot-btn");
  if (!slides.length) return;
  let idx = 0;

  function showSlide(next) {
    slides[idx].classList.remove("active");
    if (dots[idx]) dots[idx].classList.remove("active");
    idx = (next + slides.length) % slides.length;
    slides[idx].classList.add("active");
    if (dots[idx]) dots[idx].classList.add("active");
  }

  dots.forEach((btn, i) => btn.addEventListener("click", () => showSlide(i)));
  setInterval(() => showSlide(idx + 1), 3000);
}

function togglePasswordVisibility(btn) {
  const wrap = btn?.closest(".pw-input-wrap");
  const input = wrap ? wrap.querySelector("input") : null;
  if (!input) return;
  const isPw = input.type === "password";
  input.type = isPw ? "text" : "password";
  btn.textContent = isPw ? "Hide" : "Show";
}

function init3DTiltElements() {
  const els = document.querySelectorAll(".portal-card-3d, .seller-kpi-card, .buyer-strip-item, .showcase-3d-stage");
  if (!els.length) return;
  els.forEach((el) => {
    if (el.dataset.tilt3dBound === "true") return;
    el.dataset.tilt3dBound = "true";
    const strength = el.classList.contains("showcase-3d-stage") ? 14 : 9;
    el.addEventListener("mousemove", (e) => {
      const rect = el.getBoundingClientRect();
      const nx = (e.clientX - rect.left) / rect.width - 0.5;
      const ny = (e.clientY - rect.top) / rect.height - 0.5;
      el.style.transform = `perspective(1100px) rotateX(${(-ny * strength).toFixed(2)}deg) rotateY(${(nx * strength).toFixed(2)}deg) translateY(-4px)`;
      el.style.setProperty("--mx", `${((nx + 0.5) * 100).toFixed(1)}%`);
      el.style.setProperty("--my", `${((ny + 0.5) * 100).toFixed(1)}%`);
    });
    el.addEventListener("mouseleave", () => {
      el.style.transform = "";
    });
  });
}

function initLogin3DCanvas() {
  const canvas = document.getElementById("login3dCanvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  const theme = canvas.dataset.theme || "portal";
  const allBlooms = [
    "/static/images/flowers/cutouts/rose-red.png",
    "/static/images/flowers/cutouts/rose-pink.png",
    "/static/images/flowers/cutouts/rose-yellow.png",
    "/static/images/flowers/cutouts/rose-orange.png",
    "/static/images/flowers/cutouts/rose-white.png",
    "/static/images/flowers/cutouts/rose-purple.png",
    "/static/images/flowers/cutouts/rose-peach.png",
    "/static/images/flowers/cutouts/sunflower-yellow.png",
  ];
  const themeUrls =
    theme === "seller"
      ? [allBlooms[7], allBlooms[2], allBlooms[3], allBlooms[4], allBlooms[7], allBlooms[2]]
      : theme === "buyer"
      ? [allBlooms[0], allBlooms[1], allBlooms[5], allBlooms[6], allBlooms[4], allBlooms[2]]
      : allBlooms;

  const petalUrls = [
    "/static/images/flowers/cutouts/petal-red.png",
    "/static/images/flowers/cutouts/petal-pink.png",
    "/static/images/flowers/cutouts/petal-yellow.png",
    "/static/images/flowers/cutouts/petal-orange.png",
    "/static/images/flowers/cutouts/petal-white.png",
    "/static/images/flowers/cutouts/petal-purple.png",
    "/static/images/flowers/cutouts/petal-peach.png",
  ];

  const bloomImgs = themeUrls.map((src) => {
    const im = new Image();
    im.src = src;
    return im;
  });
  const petalImgs = petalUrls.map((src) => {
    const im = new Image();
    im.src = src;
    return im;
  });

  let width = 0;
  let height = 0;
  const fov = 420;
  const cam = { x: 0, y: 0, targetX: 0, targetY: 0 };

  function resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    width = window.innerWidth;
    height = window.innerHeight;
    canvas.width = Math.floor(width * dpr);
    canvas.height = Math.floor(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  resize();
  window.addEventListener("resize", resize);

  window.addEventListener("mousemove", (e) => {
    const nx = e.clientX / Math.max(width, 1) - 0.5;
    const ny = e.clientY / Math.max(height, 1) - 0.5;
    cam.targetX = nx * 130;
    cam.targetY = ny * 85;
  });

  // Create 3D depth-layered floating blooms + tumbling 3D petals
  const objects = [];
  for (let i = 0; i < 16; i++) {
    objects.push({
      kind: "bloom",
      imgIdx: i % bloomImgs.length,
      x: (Math.random() - 0.5) * 1800,
      y: (Math.random() - 0.5) * 1100,
      z: 160 + Math.random() * 820,
      vz: -(0.35 + Math.random() * 0.6),
      vy: (Math.random() - 0.5) * 0.28,
      baseSize: 95 + Math.random() * 55,
      rot: Math.random() * Math.PI * 2,
      rotSpeed: (Math.random() - 0.5) * 0.008,
      wobble: Math.random() * Math.PI * 2,
    });
  }
  for (let i = 0; i < 38; i++) {
    objects.push({
      kind: "petal",
      imgIdx: i % petalImgs.length,
      x: (Math.random() - 0.5) * 1900,
      y: (Math.random() - 0.5) * 1200,
      z: 90 + Math.random() * 880,
      vz: -(0.55 + Math.random() * 0.85),
      vy: 0.4 + Math.random() * 0.85,
      vx: (Math.random() - 0.5) * 0.5,
      baseSize: 28 + Math.random() * 20,
      rot: Math.random() * Math.PI * 2,
      rotSpeed: (Math.random() - 0.5) * 0.03,
      tilt: Math.random() * Math.PI * 2,
      tiltSpeed: 0.03 + Math.random() * 0.04,
      wobble: Math.random() * Math.PI * 2,
    });
  }

  let last = performance.now();
  function render3D(now) {
    const dt = Math.min(32, now - last) / 16.67;
    last = now;
    ctx.clearRect(0, 0, width, height);

    cam.x += (cam.targetX - cam.x) * 0.05 * dt;
    cam.y += (cam.targetY - cam.y) * 0.05 * dt;

    for (const o of objects) {
      o.z += o.vz * dt;
      o.wobble += 0.02 * dt;
      o.rot += o.rotSpeed * dt;
      if (o.kind === "petal") {
        o.tilt += o.tiltSpeed * dt;
        o.y += o.vy * dt;
        o.x += (o.vx + Math.sin(o.wobble) * 0.55) * dt;
        if (o.y > 680) o.y = -680;
      } else {
        o.y += Math.sin(o.wobble) * 0.32 * dt;
      }

      if (o.z < 60) {
        o.z = 940;
        o.x = (Math.random() - 0.5) * 1800;
        o.y = (Math.random() - 0.5) * 1100;
      }
    }

    // Painter's algorithm: draw farthest first
    objects.sort((a, b) => b.z - a.z);

    const cx = width * 0.5;
    const cy = height * 0.5;
    for (const o of objects) {
      const im = o.kind === "bloom" ? bloomImgs[o.imgIdx] : petalImgs[o.imgIdx];
      if (!im || !im.complete || im.naturalWidth === 0) continue;

      const scale = fov / (fov + o.z);
      const sx = cx + (o.x - cam.x) * scale;
      const sy = cy + (o.y - cam.y) * scale;
      const size = o.baseSize * scale;

      if (sx < -size || sx > width + size || sy < -size || sy > height + size) continue;

      const depthAlpha = Math.max(0.12, Math.min(0.88, (1000 - o.z) / 860));
      ctx.save();
      ctx.globalAlpha = o.kind === "bloom" ? depthAlpha * 0.58 : depthAlpha * 0.78;
      ctx.translate(sx, sy);
      ctx.rotate(o.rot);
      if (o.kind === "petal") {
        ctx.scale(1, 0.3 + 0.7 * Math.abs(Math.cos(o.tilt)));
      }
      ctx.drawImage(im, -size / 2, -size / 2, size, size);
      ctx.restore();
    }

    requestAnimationFrame(render3D);
  }
  requestAnimationFrame(render3D);
}

document.addEventListener("DOMContentLoaded", () => {
  if (document.body.dataset.loggedIn === "true") {
    initRealFlowerCanvas();
  }
  initLogin3DCanvas();
  initHeroRoseShowcase();
  initScrollReveal();
  initCardTiltEffect();
  init3DTiltElements();
  initAnimatedCounters();
  initOccasionMoods();
  initBouquetBuilder();
  initScrollTopButton();

  const mobileBtn = document.getElementById("mobileNavToggle");
  const navLinks = document.getElementById("mainNavLinks");
  if (mobileBtn && navLinks) {
    mobileBtn.addEventListener("click", () => navLinks.classList.toggle("open"));
  }

  const notifBtn = document.getElementById("notifBtn");
  const notifDrop = document.getElementById("notifDropdown");
  if (notifBtn && notifDrop) {
    notifBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      notifDrop.classList.toggle("open");
      if (notifDrop.classList.contains("open")) {
        loadNotifications();
      }
    });
    document.addEventListener("click", (e) => {
      if (!notifDrop.contains(e.target) && e.target !== notifBtn) {
        notifDrop.classList.remove("open");
      }
    });
  }
});
