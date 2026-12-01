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
    invalid_registration: ["Перевірте ім'я, електронну пошту, телефон і довжину пароля.", true],
    login_required: ["Увійдіть або зареєструйтеся, щоб відкрити особистий кабінет.", true],
    review_added: ["Дякуємо! Ваш відгук пройшов AI-перевірку та опублікований.", false],
    review_pending_manual: ["Ваш відгук надіслано на перевірку адміністратору. Деталі дивіться в AI-чаті.", false],
    review_rejected: ["Відгук не опубліковано через порушення правил. Деталі дивіться в AI-чаті.", true],
    review_invalid: ["Перевірте оцінку та довжину коментаря.", true],
    review_approved: ["Менеджер підтвердив публікацію відгуку.", false],
    review_removed: ["Відгук залишено прихованим після ручного перегляду.", false],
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
          if (body.error?.retryable) {
            const retry = document.createElement("button");
            retry.type = "button";
            retry.className = "btn-outline btn-sm";
            retry.textContent = "Повторити";
            retry.addEventListener("click", () => compatibilityForm.requestSubmit());
            compatibilityResult.appendChild(retry);
            const retryAfter = Number(body.error.retry_after_s);
            if (retryAfter > 0) {
              retry.disabled = true;
              window.setTimeout(() => { retry.disabled = false; }, Math.min(retryAfter, 3600) * 1000);
            }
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
  const authTabButtons = [...document.querySelectorAll(".auth-tabs .tab-btn")];
  const reviewModal = document.getElementById("review-modal");
  const assistantModal = document.getElementById("assistant-modal");
  const assistantHistory = document.getElementById("assistant-history");
  const assistantError = document.getElementById("assistant-error");
  const assistantForm = document.getElementById("assistant-form");
  const assistantInput = document.getElementById("assistant-input");
  const assistantSubmit = document.getElementById("assistant-submit");
  let lastModalTrigger = null;
  let pendingChatRequest = null;
  let chatMode = "shelter";
  let selectedPetId = null;

  function createIdempotencyKey() {
    if (window.crypto && typeof window.crypto.randomUUID === "function") {
      return window.crypto.randomUUID();
    }
    return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (character) => {
      const random = Math.random() * 16 | 0;
      return (character === "x" ? random : (random & 0x3 | 0x8)).toString(16);
    });
  }

  function setAuthTab(tab) {
    const isLogin = tab === "login";
    authTabButtons.forEach((button) => {
      const active = button.dataset.tab === tab;
      button.classList.toggle("active", active);
      button.setAttribute("aria-selected", String(active));
    });
    loginForm.classList.toggle("hidden", !isLogin);
    registerForm.classList.toggle("hidden", isLogin);
  }

  function showModal(modal, trigger) {
    if (!modal) return;
    lastModalTrigger = trigger || document.activeElement;
    modal.classList.remove("hidden");
    document.body.classList.add("modal-open");
    modal.querySelector("input, select, textarea, button")?.focus();
  }

  function hideModal(modal) {
    if (!modal) return;
    modal.classList.add("hidden");
    if (!document.querySelector(".modal:not(.hidden)")) {
      document.body.classList.remove("modal-open");
    }
    lastModalTrigger?.focus?.();
  }

  function showAuthModal(tab = "login", trigger) {
    setAuthTab(tab);
    showModal(authModal, trigger);
  }

  if (openAuthBtn) openAuthBtn.addEventListener("click", (event) => showAuthModal("login", event.currentTarget));
  if (heroAuthBtn) heroAuthBtn.addEventListener("click", (event) => showAuthModal("login", event.currentTarget));
  if (closeAuthBtn) closeAuthBtn.addEventListener("click", () => hideModal(authModal));

  if (params.get("auth_error")) {
    const tab = ["email_exists", "invalid_registration"].includes(params.get("auth_error")) ? "register" : "login";
    showAuthModal(tab);
  }

  authTabButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      setAuthTab(btn.dataset.tab);
    });
  });

  if (authModal) {
    authModal.addEventListener("click", (event) => {
      if (event.target === authModal) hideModal(authModal);
    });
  }

  document.querySelectorAll(".review-auth-btn").forEach((button) => {
    button.addEventListener("click", (event) => showAuthModal("register", event.currentTarget));
  });
  document.querySelectorAll(".review-open-btn").forEach((button) => {
    button.addEventListener("click", (event) => showModal(reviewModal, event.currentTarget));
  });
  const closeReviewBtn = document.getElementById("close-review");
  if (closeReviewBtn) closeReviewBtn.addEventListener("click", () => hideModal(reviewModal));
  if (reviewModal) {
    reviewModal.addEventListener("click", (event) => {
      if (event.target === reviewModal) hideModal(reviewModal);
    });
  }

  const openChatBtn = document.getElementById("open-chat-btn");
  document.querySelectorAll(".chat-mode-btn").forEach((button) => {
    button.addEventListener("click", () => {
      chatMode = button.dataset.chatMode;
      document.querySelectorAll(".chat-mode-btn").forEach((item) => item.classList.toggle("active", item === button));
      assistantInput.placeholder = chatMode === "matching"
        ? "Опишіть дім, графік, досвід і побажання щодо тварини…"
        : "Запитайте про притулок, процедури, заявки або товари…";
    });
  });

  if (openChatBtn) {
    openChatBtn.addEventListener("click", async (event) => {
      showModal(assistantModal, event.currentTarget);
      await loadChatHistory();
    });
  }
  document.querySelectorAll(".assistant-open-btn").forEach((button) => {
    button.addEventListener("click", async (event) => {
      showModal(assistantModal, event.currentTarget);
      await loadChatHistory();
    });
  });
  document.querySelectorAll(".chat-auth-btn").forEach((button) => {
    button.addEventListener("click", (event) => showAuthModal("login", event.currentTarget));
  });
  const closeAssistantBtn = document.getElementById("close-assistant");
  if (closeAssistantBtn) closeAssistantBtn.addEventListener("click", () => hideModal(assistantModal));
  if (assistantModal) {
    assistantModal.addEventListener("click", (event) => {
      if (event.target === assistantModal) hideModal(assistantModal);
    });
  }
  if (assistantInput && assistantForm) {
    assistantInput.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
        event.preventDefault();
        assistantForm.requestSubmit();
      }
    });
  }
  if (assistantForm) {
    assistantForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const message = assistantInput.value.trim();
      if (!message || assistantSubmit.disabled) return;
      pendingChatRequest = {
        message,
        mode: chatMode,
        selectedPetId,
        idempotencyKey: createIdempotencyKey(),
      };
      await sendChatMessage();
    });
  }

  document.querySelectorAll("[data-idempotent-form]").forEach((form) => {
    form.addEventListener("submit", () => {
      const button = form.querySelector('button[type="submit"]');
      if (button) button.disabled = true;
    });
  });

  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    const activeModal = document.querySelector(".modal:not(.hidden)");
    if (activeModal) hideModal(activeModal);
  });

  fetch("/api/ui-config")
    .then((response) => response.ok ? response.json() : null)
    .then((contract) => {
      if (!contract) return;
      const compatibilityInput = document.getElementById("compatibility-input");
      const reviewText = document.querySelector('.review-form textarea[name="text"]');
      if (compatibilityInput) compatibilityInput.maxLength = contract.prototype_input_max_length;
      if (assistantInput) assistantInput.maxLength = contract.chat_message_max_length;
      if (reviewText) reviewText.maxLength = contract.review_text_max_length;
    })
    .catch((error) => console.error("Не вдалося завантажити обмеження форм.", error));

  async function loadChatHistory() {
    if (!assistantHistory) return;
    assistantError.classList.add("hidden");
    const loading = document.createElement("p");
    loading.className = "assistant-progress";
    loading.setAttribute("role", "status");
    loading.textContent = "Завантажуємо історію чату…";
    assistantHistory.replaceChildren(loading);
    try {
      const response = await fetch("/api/v1/chat");
      const body = await response.json();
      if (!response.ok) {
        loading.remove();
        showChatError(body.error || {}, null);
        return;
      }
      assistantHistory.replaceChildren();
      if (!body.messages.length) {
        const empty = document.createElement("p");
        empty.className = "assistant-empty";
        empty.textContent = "Почніть із запитання або розкажіть про житло, графік і досвід догляду.";
        assistantHistory.appendChild(empty);
      } else {
        body.messages.forEach((message) => renderChatMessage(message));
      }
      assistantHistory.scrollTop = assistantHistory.scrollHeight;
    } catch (error) {
      loading.remove();
      showChatError(
        { kind: "network", message: "Не вдалося з’єднатися з чатом. Перевірте інтернет і спробуйте ще раз." },
        null,
      );
      console.error("Не вдалося завантажити історію AI-чату.", error);
    }
  }

  async function sendChatMessage() {
    if (!pendingChatRequest) return;
    assistantSubmit.disabled = true;
    assistantError.classList.add("hidden");
    const progress = document.createElement("p");
    progress.className = "assistant-progress";
    progress.setAttribute("role", "status");
    progress.textContent = "Асистент готує відповідь…";
    assistantHistory.appendChild(progress);
    assistantHistory.scrollTop = assistantHistory.scrollHeight;
    try {
      const response = await fetch("/api/v1/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: pendingChatRequest.message,
          mode: pendingChatRequest.mode,
          selected_pet_id: pendingChatRequest.selectedPetId,
          idempotency_key: pendingChatRequest.idempotencyKey,
        }),
      });
      const body = await response.json();
      progress.remove();
      if (!response.ok) {
        showChatError(body.error || {}, pendingChatRequest);
        return;
      }
      assistantHistory.querySelector(".assistant-empty")?.remove();
      renderChatMessage({
        id: `local-user-${body.request_id}`,
        role: "user",
        content: pendingChatRequest.message,
        metadata: {},
      });
      renderChatMessage(body.message);
      pendingChatRequest = null;
      assistantInput.value = "";
      assistantHistory.scrollTop = assistantHistory.scrollHeight;
    } catch (error) {
      progress.remove();
      showChatError(
        { kind: "network", message: "Не вдалося з’єднатися з AI-асистентом. Перевірте інтернет і повторіть запит." },
        pendingChatRequest,
      );
      console.error("Не вдалося надіслати повідомлення до AI-чату.", error);
    } finally {
      assistantSubmit.disabled = false;
    }
  }

  function renderChatMessage(message) {
    if (!message || !assistantHistory) return;
    const item = document.createElement("article");
    item.className = `assistant-message assistant-message-${message.role}`;
    if (message.role === "notice") item.setAttribute("role", "status");
    const text = document.createElement("p");
    text.textContent = message.content;
    item.appendChild(text);

    const metadata = message.metadata || {};
    if (message.role === "assistant" && metadata.provider) {
      const source = document.createElement("small");
      source.className = "assistant-source";
      if (metadata.execution_mode === "mock") {
        source.textContent = "Демонстраційна відповідь · mock";
      } else if (metadata.execution_mode === "recorded" && metadata.record_mode === "replay") {
        source.textContent = `Збережений replay · ${metadata.model}`;
      } else if (metadata.execution_mode === "recorded") {
        source.textContent = `Запис відповіді · ${metadata.provider} · ${metadata.model}`;
      } else if (metadata.execution_mode === "openai_compat" && metadata.free_tier_only) {
        source.textContent = "Gemini Free · відповідь AI";
      } else {
        source.textContent = `AI · ${metadata.provider} · ${metadata.model}`;
      }
      item.appendChild(source);
      if (metadata.confidence) {
        const confidence = document.createElement("small");
        confidence.className = "assistant-confidence";
        confidence.textContent = `Впевненість: ${metadata.confidence}`;
        item.appendChild(confidence);
      }
    }
    (metadata.recommendations || []).forEach((pet) => {
      const card = document.createElement("button");
      card.type = "button";
      card.className = "assistant-pet-recommendation";
      const name = document.createElement("strong");
      name.textContent = `${pet.name} · ${pet.species} · ${pet.age}`;
      const description = document.createElement("span");
      description.textContent = pet.short_description;
      card.append(name, description);
      card.addEventListener("click", () => {
        selectedPetId = pet.id;
        const petChooseBtn = document.getElementById("choose-pet-for-chat");
        if (petChooseBtn) petChooseBtn.disabled = false;
        const petImage = document.getElementById("modal-pet-img");
        setImageSource(petImage, pet.photo);
        petImage.alt = pet.name;
        document.getElementById("modal-pet-name").textContent = pet.name;
        document.getElementById("modal-pet-meta").textContent = `${pet.species} · ${pet.breed || "Метис"} · ${pet.age} · ${pet.gender || "Не вказано"}`;
        document.getElementById("modal-pet-desc").textContent = pet.detailed_description || pet.short_description;
        const statusEl = document.getElementById("modal-pet-status");
        statusEl.textContent = pet.status || "Шукає дім";
        statusEl.className = "status-badge inline-badge";
        if (pet.status === "Знайшов дім") statusEl.classList.add("status-adopted");
        else if (pet.status === "Під питанням") statusEl.classList.add("status-pending");
        else statusEl.classList.add("status-searching");
        const tagsContainer = document.getElementById("modal-pet-tags");
        tagsContainer.replaceChildren();
        (pet.tags || "").split(",").filter(Boolean).forEach((tag) => {
          const span = document.createElement("span");
          span.className = "tag";
          span.textContent = tag.trim();
          tagsContainer.appendChild(span);
        });
        hideModal(assistantModal);
        showModal(petModal, card);
      });
      item.appendChild(card);
    });
    (metadata.product_recommendations || []).forEach((product) => {
      const card = document.createElement("a");
      card.className = "assistant-pet-recommendation";
      card.href = "/#shop-section";
      const name = document.createElement("strong");
      name.textContent = `${product.title} · ${product.price} грн · ${product.in_stock ? "В наявності" : "Немає в наявності"}`;
      const description = document.createElement("span");
      description.textContent = product.description;
      card.append(name, description);
      item.appendChild(card);
    });
    assistantHistory.appendChild(item);
  }

  function showChatError(error, retryRequest) {
    if (!assistantError) return;
    assistantError.replaceChildren();
    assistantError.classList.remove("hidden");
    const message = document.createElement("p");
    if (error.kind === "rate_limit") {
      message.textContent = error.message || "Ліміт AI-запитів тимчасово вичерпано. Спробуйте пізніше.";
    } else {
      message.textContent = error.message || "Не вдалося отримати відповідь. Спробуйте пізніше.";
    }
    assistantError.appendChild(message);
    if (error.request_id) {
      const requestId = document.createElement("small");
      requestId.textContent = `Номер запиту: ${error.request_id}`;
      assistantError.appendChild(requestId);
    }
    if (error.kind === "login_required") {
      const login = document.createElement("button");
      login.type = "button";
      login.className = "btn-outline btn-sm";
      login.textContent = "Увійти або зареєструватися";
      login.addEventListener("click", () => {
        hideModal(assistantModal);
        showAuthModal("login");
      });
      assistantError.appendChild(login);
    }
    if (retryRequest && (error.retryable || error.kind === "network")) {
      const retry = document.createElement("button");
      retry.type = "button";
      retry.className = "btn-outline btn-sm";
      retry.textContent = "Повторити";
      retry.addEventListener("click", () => {
        pendingChatRequest = retryRequest;
        assistantInput.value = retryRequest.message;
        sendChatMessage();
      });
      assistantError.appendChild(retry);
      const retryAfter = Number(error.retry_after_s);
      if (retryAfter > 0) {
        retry.disabled = true;
        window.setTimeout(() => { retry.disabled = false; }, Math.min(retryAfter, 3600) * 1000);
      }
    }
  }

  // Горизонтальні слайдери (каруселі)
  document.querySelectorAll(".carousel-chevron, .arrow-btn").forEach((btn) => {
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
  if (closePetModal) closePetModal.addEventListener("click", () => hideModal(petModal));
  const choosePetBtn = document.getElementById("choose-pet-for-chat");
  if (choosePetBtn) {
    choosePetBtn.addEventListener("click", async () => {
      if (!selectedPetId) return;
      chatMode = "matching";
      document.querySelectorAll(".chat-mode-btn").forEach((item) => item.classList.toggle("active", item.dataset.chatMode === "matching"));
      pendingChatRequest = {
        message: `Обираю тваринку з ID ${selectedPetId}. Почніть опитування щодо умов утримання саме її.`,
        mode: "matching",
        selectedPetId,
        idempotencyKey: createIdempotencyKey(),
      };
      hideModal(petModal);
      showModal(assistantModal, choosePetBtn);
      await sendChatMessage();
    });
  }
  if (petModal) {
    petModal.addEventListener("click", (event) => {
      if (event.target === petModal) hideModal(petModal);
    });
  }

  const adoptionModal = document.getElementById("adoption-modal");
  const adoptionBtn = document.getElementById("adoption-request-btn");
  const closeAdoptionBtn = document.getElementById("close-adoption-modal");
  if (closeAdoptionBtn) closeAdoptionBtn.addEventListener("click", () => hideModal(adoptionModal));
  if (adoptionModal) {
    adoptionModal.addEventListener("click", (event) => {
      if (event.target === adoptionModal) hideModal(adoptionModal);
    });
  }
  if (adoptionBtn) {
    adoptionBtn.addEventListener("click", () => {
      if (!selectedPetId) return;
      document.getElementById("adoption-pet-id").value = String(selectedPetId);
      document.getElementById("adoption-pet-name").value = document.getElementById("modal-pet-name").textContent;
      document.getElementById("adoption-pet-species").value = document.getElementById("modal-pet-meta").textContent.split(" · ")[0] || "";
      document.getElementById("adoption-health").value = document.getElementById("modal-pet-desc").textContent;
      document.getElementById("adoption-pet-photo").value = document.getElementById("modal-pet-img").src;
      const metaParts = document.getElementById("modal-pet-meta").textContent.split(" · ");
      document.getElementById("adoption-pet-breed").value = metaParts[1] || "";
      document.getElementById("adoption-pet-age").value = metaParts[2] || "";
      document.getElementById("adoption-pet-gender").value = metaParts[3] || "Не вказано";
      hideModal(petModal);
      showModal(adoptionModal, adoptionBtn);
    });
  }

  document.querySelectorAll(".open-pet-detail").forEach((btn) => {
    btn.addEventListener("click", () => {
      selectedPetId = btn.dataset.status === "Шукає дім" ? Number(btn.dataset.id) : null;
      const petChooseBtn = document.getElementById("choose-pet-for-chat");
      if (petChooseBtn) petChooseBtn.disabled = !selectedPetId;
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
      showModal(petModal, btn);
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
      ? storedCart
          .filter((item) => item && typeof item.title === "string" && Number.isFinite(Number(item.price)) && Number(item.price) >= 0)
          .map((item) => ({ ...item, id: String(item.id || item.title), quantity: Math.max(1, Number(item.quantity) || 1) }))
      : [];
  } catch (error) {
    console.warn("Не вдалося прочитати локальний кошик; його буде очищено.", error);
    cart = [];
  }
  const cartCount = document.getElementById("cart-count");
  const cartModal = document.getElementById("cart-modal");
  const openCartBtn = document.getElementById("open-cart-btn");
  const closeCartBtn = document.getElementById("close-cart");
  const cartList = document.getElementById("cart-items-list");
  const cartTotal = document.getElementById("cart-total-price");
  const checkoutBtn = document.getElementById("checkout-btn");

  function syncCartUI() {
    if (cartCount) cartCount.textContent = cart.reduce((sum, item) => sum + item.quantity, 0);
    localStorage.setItem("warm_trail_cart", JSON.stringify(cart));
  }

  function renderCart() {
    if (!cartList || !cartTotal) return;
    cartList.replaceChildren();
    let total = 0;

    if (!cart.length) {
      const empty = document.createElement("div");
      empty.className = "cart-empty";
      empty.innerHTML = '<span aria-hidden="true">🛒</span><strong>Кошик порожній</strong><p>Додайте корм, іграшку чи інший потрібний товар.</p>';
      cartList.appendChild(empty);
    } else {
      cart.forEach((item) => {
        const price = Number(item.price);
        total += price * item.quantity;
        const row = document.createElement("div");
        row.className = "cart-row";

        const info = document.createElement("div");
        info.className = "cart-item-info";
        const title = document.createElement("strong");
        title.textContent = item.title;
        const unitPrice = document.createElement("span");
        unitPrice.textContent = `${price} грн за од.`;
        info.append(title, unitPrice);

        const controls = document.createElement("div");
        controls.className = "cart-item-controls";
        const minus = document.createElement("button");
        minus.type = "button";
        minus.textContent = "−";
        minus.setAttribute("aria-label", `Зменшити кількість ${item.title}`);
        minus.addEventListener("click", () => {
          if (item.quantity > 1) item.quantity -= 1;
          else cart = cart.filter((entry) => entry.id !== item.id);
          syncCartUI();
          renderCart();
        });
        const quantity = document.createElement("span");
        quantity.textContent = item.quantity;
        quantity.setAttribute("aria-label", `Кількість: ${item.quantity}`);
        const plus = document.createElement("button");
        plus.type = "button";
        plus.textContent = "+";
        plus.setAttribute("aria-label", `Збільшити кількість ${item.title}`);
        plus.addEventListener("click", () => {
          item.quantity += 1;
          syncCartUI();
          renderCart();
        });
        const remove = document.createElement("button");
        remove.type = "button";
        remove.className = "cart-remove";
        remove.textContent = "Видалити";
        remove.setAttribute("aria-label", `Видалити ${item.title} з кошика`);
        remove.addEventListener("click", () => {
          cart = cart.filter((entry) => entry.id !== item.id);
          syncCartUI();
          renderCart();
        });
        controls.append(minus, quantity, plus, remove);
        row.append(info, controls);
        cartList.appendChild(row);
      });
    }

    cartTotal.textContent = `${total} грн`;
    if (checkoutBtn) checkoutBtn.disabled = cart.length === 0;
  }

  syncCartUI();
  renderCart();

  document.querySelectorAll(".add-to-cart").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = String(btn.dataset.id);
      const existing = cart.find((item) => item.id === id);
      if (existing) existing.quantity += 1;
      else cart.push({ id, title: btn.dataset.title, price: Number(btn.dataset.price), quantity: 1 });
      syncCartUI();
      renderCart();
      btn.textContent = "Додано ✓";
      setTimeout(() => (btn.textContent = "У кошик"), 900);
    });
  });

  if (openCartBtn) {
    openCartBtn.addEventListener("click", () => {
      renderCart();
      showModal(cartModal, openCartBtn);
    });
  }

  if (closeCartBtn) closeCartBtn.addEventListener("click", () => hideModal(cartModal));
  if (cartModal) {
    cartModal.addEventListener("click", (event) => {
      if (event.target === cartModal) hideModal(cartModal);
    });
  }

  if (checkoutBtn) {
    checkoutBtn.addEventListener("click", () => {
      if (!cart.length) return;
      cart = [];
      syncCartUI();
      renderCart();
      hideModal(cartModal);
      if (toast) {
        toast.textContent = "Дякуємо! Замовлення прийнято в обробку.";
        toast.classList.remove("error", "hidden");
      }
    });
  }
});