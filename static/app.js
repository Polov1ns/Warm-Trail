document.addEventListener("DOMContentLoaded", () => {
  // Повідомлення з URL-параметрів
  const params = new URLSearchParams(window.location.search);
  const toast = document.getElementById("toast-banner");
  const messages = {
    email_exists: ["Користувач із такою поштою вже існує.", true],
    invalid_credentials: ["Невірна електронна пошта або пароль.", true],
    login_required: ["Увійдіть або зареєструйтеся, щоб відкрити особистий кабінет.", true],
    profile_updated: ["Дані профілю оновлено.", false],
    request_sent: ["Заявку успішно надіслано на розгляд адміністратору.", false],
    request_approved: ["Заявку схвалено, тварину додано до каталогу.", false],
    request_rejected: ["Заявку відхилено.", false],
    pet_added: ["Нову картку тварини додано.", false],
    pet_updated: ["Статус тварини оновлено.", false],
    pet_deleted: ["Запис про тварину видалено.", false],
    product_added: ["Товар додано до каталогу.", false],
    product_deleted: ["Товар видалено.", false],
  };

  const key = params.get("auth_error") || params.get("msg");
  if (key && messages[key] && toast) {
    const [text, isError] = messages[key];
    toast.textContent = text;
    if (isError) toast.classList.add("error");
    toast.classList.remove("hidden");
    if (params.get("auth_error")) {
      const authModal = document.getElementById("auth-modal");
      if (authModal) authModal.classList.remove("hidden");
    }
  }

  // Модальне вікно входу / реєстрації
  const authModal = document.getElementById("auth-modal");
  const openAuthBtn = document.getElementById("open-auth-btn");
  const heroAuthBtn = document.getElementById("hero-auth-btn");
  const closeAuthBtn = document.getElementById("close-auth");
  const loginForm = document.getElementById("login-form");
  const registerForm = document.getElementById("register-form");

  if (openAuthBtn) openAuthBtn.addEventListener("click", () => authModal.classList.remove("hidden"));
  if (heroAuthBtn) heroAuthBtn.addEventListener("click", () => authModal.classList.remove("hidden"));
  if (closeAuthBtn) closeAuthBtn.addEventListener("click", () => authModal.classList.add("hidden"));

  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((t) => t.classList.remove("active"));
      btn.classList.add("active");
      const isLogin = btn.dataset.tab === "login";
      loginForm.classList.toggle("hidden", !isLogin);
      registerForm.classList.toggle("hidden", isLogin);
    });
  });

  // Горизонтальні слайдери (каруселі)
  document.querySelectorAll(".arrow-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const viewport = document.getElementById(btn.dataset.carousel);
      if (!viewport) return;
      const card = viewport.querySelector(".card");
      const step = card ? card.offsetWidth + 22 : 340;
      viewport.scrollBy({ left: Number(btn.dataset.dir) * step, behavior: "smooth" });
    });
  });

  // Детальна картка тварини
  const petModal = document.getElementById("pet-detail-modal");
  const closePetModal = document.getElementById("close-pet-modal");
  if (closePetModal) closePetModal.addEventListener("click", () => petModal.classList.add("hidden"));

  document.querySelectorAll(".open-pet-detail").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById("modal-pet-img").src = btn.dataset.photo;
      document.getElementById("modal-pet-name").textContent = btn.dataset.name;
      document.getElementById("modal-pet-meta").textContent = `${btn.dataset.species} · ${btn.dataset.breed} · ${btn.dataset.age} · ${btn.dataset.gender}`;
      document.getElementById("modal-pet-desc").textContent = btn.dataset.desc;

      const statusEl = document.getElementById("modal-pet-status");
      statusEl.textContent = btn.dataset.status;
      statusEl.className = "status-badge inline-badge";
      if (btn.dataset.status === "Шукає дім") statusEl.classList.add("status-searching");
      else if (btn.dataset.status === "Знайшов дім") statusEl.classList.add("status-adopted");
      else statusEl.classList.add("status-pending");

      const tagsContainer = document.getElementById("modal-pet-tags");
      tagsContainer.innerHTML = "";
      if (btn.dataset.tags) {
        btn.dataset.tags.split(",").forEach((t) => {
          const span = document.createElement("span");
          span.className = "tag";
          span.textContent = t.trim();
          tagsContainer.appendChild(span);
        });
      }
      petModal.classList.remove("hidden");
    });
  });

  // Кошик (localStorage)
  let cart = JSON.parse(localStorage.getItem("warm_trail_cart") || "[]");
  const cartCount = document.getElementById("cart-count");
  const cartModal = document.getElementById("cart-modal");
  const openCartBtn = document.getElementById("open-cart-btn");
  const closeCartBtn = document.getElementById("close-cart");

  function syncCartUI() {
    if (cartCount) cartCount.textContent = cart.length;
    localStorage.setItem("warm_trail_cart", JSON.stringify(cart));
  }
  syncCartUI();

  document.querySelectorAll(".add-to-cart").forEach((btn) => {
    btn.addEventListener("click", () => {
      cart.push({ title: btn.dataset.title, price: Number(btn.dataset.price) });
      syncCartUI();
      btn.textContent = "Додано ✓";
      setTimeout(() => (btn.textContent = "У кошик"), 900);
    });
  });

  if (openCartBtn) {
    openCartBtn.addEventListener("click", () => {
      const list = document.getElementById("cart-items-list");
      const totalEl = document.getElementById("cart-total-price");
      list.innerHTML = "";
      let total = 0;

      if (!cart.length) {
        list.innerHTML = '<p class="meta-text">Кошик порожній.</p>';
      } else {
        cart.forEach((item, idx) => {
          total += item.price;
          const row = document.createElement("div");
          row.className = "cart-row";
          row.innerHTML = `<span>${item.title}</span><strong>${item.price} грн</strong>`;
          list.appendChild(row);
        });
      }
      totalEl.textContent = `${total} грн`;
      cartModal.classList.remove("hidden");
    });
  }

  if (closeCartBtn) closeCartBtn.addEventListener("click", () => cartModal.classList.add("hidden"));

  const checkoutBtn = document.getElementById("checkout-btn");
  if (checkoutBtn) {
    checkoutBtn.addEventListener("click", () => {
      if (!cart.length) return;
      cart = [];
      syncCartUI();
      cartModal.classList.add("hidden");
      if (toast) {
        toast.textContent = "Дякуємо! Замовлення прийнято в обробку.";
        toast.classList.remove("error", "hidden");
      }
    });
  }
});