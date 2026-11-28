document.addEventListener("DOMContentLoaded", () => {
  function markImageUnavailable(image) {
    image.classList.add("image-unavailable");
    image.parentElement?.classList.add("image-missing");
  }

  function setImageSource(image, source) {
    image.classList.remove("image-unavailable");
    image.parentElement?.classList.remove("image-missing");
    image.addEventListener("error", () => markImageUnavailable(image), { once: true });
    image.src = source;
    if (image.complete && !image.naturalWidth) markImageUnavailable(image);
  }

  document.querySelectorAll("img[src]").forEach((image) => {
    if (!image.getAttribute("src")) return;
    image.addEventListener("error", () => markImageUnavailable(image), { once: true });
    if (image.complete && !image.naturalWidth) markImageUnavailable(image);
  });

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

  const compatibilityForm = document.getElementById("compatibility-form");
  if (compatibilityForm) {
    const compatibilityInput = document.getElementById("compatibility-input");
    const compatibilityButton = document.getElementById("compatibility-submit");
    const compatibilityResult = document.getElementById("compatibility-result");

    compatibilityForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      compatibilityButton.disabled = true;
      compatibilityButton.textContent = "Готуємо рекомендацію…";
      compatibilityResult.classList.remove("hidden", "error", "needs-review");
      compatibilityResult.replaceChildren();
      const progress = document.createElement("p");
      progress.textContent = "Перевіряємо опис і формуємо попередню оцінку.";
      compatibilityResult.appendChild(progress);

      try {
        const response = await fetch("/api/v1/prototype/evaluate", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ input_summary: compatibilityInput.value.trim() }),
        });
        const body = await response.json();
        compatibilityResult.replaceChildren();
        if (!response.ok) {
          compatibilityResult.classList.add("error");
          const errorMessage = document.createElement("p");
          errorMessage.textContent = body.error?.message || "Не вдалося отримати рекомендацію. Спробуйте пізніше.";
          compatibilityResult.appendChild(errorMessage);
          if (body.error?.request_id) {
            const requestId = document.createElement("small");
            requestId.textContent = `Номер запиту: ${body.error.request_id}`;
            compatibilityResult.appendChild(requestId);
          }
          return;
        }

        const evaluation = body.evaluation;
        const heading = document.createElement("strong");
        heading.textContent = evaluation.data_sufficient
          ? `Попередня оцінка: ${evaluation.compatibility_verdict}`
          : "Потрібно трохи більше інформації";
        const summary = document.createElement("p");
        summary.textContent = evaluation.summary;
        compatibilityResult.append(heading, summary);

        if (evaluation.recommended_pet_species) {
          const recommendation = document.createElement("p");
          recommendation.textContent = `Можна розглянути: ${evaluation.recommended_pet_species}`;
          compatibilityResult.appendChild(recommendation);
        }
        const details = [...(evaluation.risk_flags || []), ...(evaluation.missing_information || [])];
        if (details.length) {
          const list = document.createElement("ul");
          details.forEach((detail) => {
            const item = document.createElement("li");
            item.textContent = detail;
            list.appendChild(item);
          });
          compatibilityResult.appendChild(list);
          compatibilityResult.classList.add("needs-review");
        }
        const disclaimer = document.createElement("small");
        disclaimer.textContent = "Це лише попередня рекомендація, а не рішення про адопцію.";
        compatibilityResult.appendChild(disclaimer);
      } catch (error) {
        compatibilityResult.replaceChildren();
        compatibilityResult.classList.add("error");
        const errorMessage = document.createElement("p");
        errorMessage.textContent = "Не вдалося з’єднатися із сервісом оцінювання. Спробуйте пізніше.";
        compatibilityResult.appendChild(errorMessage);
        console.error("Не вдалося виконати оцінювання сумісності.", error);
      } finally {
        compatibilityButton.disabled = false;
        compatibilityButton.innerHTML = 'Отримати рекомендацію <span aria-hidden="true">→</span>';
      }
    });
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
      const petImage = document.getElementById("modal-pet-img");
      setImageSource(petImage, btn.dataset.photo);
      petImage.alt = btn.dataset.name;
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

  const catalogGrid = document.getElementById("catalog-grid");
  if (catalogGrid) {
    const cards = [...catalogGrid.querySelectorAll(".catalog-pet-card")];
    const searchInput = document.getElementById("pet-search");
    const count = document.getElementById("pet-count");
    const emptyState = document.getElementById("catalog-empty");
    let activeSpecies = "all";

    function speciesKind(value) {
      const species = value.toLocaleLowerCase("uk");
      if (species.includes("соб") || species.includes("пес")) return "dog";
      if (species.includes("кіт") || species.includes("кіш") || species.includes("кот")) return "cat";
      return "other";
    }

    function filterCatalog() {
      const query = searchInput.value.trim().toLocaleLowerCase("uk");
      let visibleCount = 0;
      cards.forEach((card) => {
        const matchesSpecies = activeSpecies === "all" || speciesKind(card.dataset.species) === activeSpecies;
        const matchesQuery = !query || card.innerText.toLocaleLowerCase("uk").includes(query);
        const visible = matchesSpecies && matchesQuery;
        card.classList.toggle("hidden", !visible);
        if (visible) visibleCount += 1;
      });
      count.textContent = visibleCount;
      emptyState.classList.toggle("hidden", visibleCount > 0);
    }

    document.querySelectorAll("[data-species-filter]").forEach((button) => {
      button.addEventListener("click", () => {
        activeSpecies = button.dataset.speciesFilter;
        document.querySelectorAll("[data-species-filter]").forEach((tab) => {
          const active = tab === button;
          tab.classList.toggle("active", active);
          tab.setAttribute("aria-pressed", String(active));
        });
        filterCatalog();
      });
    });
    searchInput.addEventListener("input", filterCatalog);
    document.getElementById("clear-pet-search").addEventListener("click", () => {
      searchInput.value = "";
      activeSpecies = "all";
      document.querySelectorAll("[data-species-filter]").forEach((tab) => {
        const active = tab.dataset.speciesFilter === "all";
        tab.classList.toggle("active", active);
        tab.setAttribute("aria-pressed", String(active));
      });
      filterCatalog();
      searchInput.focus();
    });
  }

  // Кошик (localStorage)
  let cart;
  try {
    const storedCart = JSON.parse(localStorage.getItem("warm_trail_cart") || "[]");
    cart = Array.isArray(storedCart)
      ? storedCart.filter((item) => item && typeof item.title === "string" && Number.isFinite(Number(item.price)) && Number(item.price) >= 0)
      : [];
  } catch (error) {
    console.warn("Не вдалося прочитати локальний кошик; його буде очищено.", error);
    cart = [];
  }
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
        cart.forEach((item) => {
          const price = Number(item.price);
          total += price;
          const row = document.createElement("div");
          row.className = "cart-row";
          const title = document.createElement("span");
          title.textContent = item.title;
          const itemPrice = document.createElement("strong");
          itemPrice.textContent = `${price} грн`;
          row.append(title, itemPrice);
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