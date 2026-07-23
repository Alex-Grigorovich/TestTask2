document.getElementById("year").textContent = new Date().getFullYear();

const API_BASE = window.location.origin;
const form = document.getElementById("contact-form");
const statusBox = document.getElementById("form-status");
const submitBtn = document.getElementById("submit-btn");

function setFieldError(field, message) {
  const input = form.elements[field];
  const errorEl = form.querySelector(`[data-error-for="${field}"]`);
  if (input) input.classList.toggle("invalid", Boolean(message));
  if (errorEl) errorEl.textContent = message || "";
}

function clearFieldErrors() {
  ["name", "phone", "email", "comment"].forEach((field) => setFieldError(field, ""));
}

function showStatus(kind, message) {
  statusBox.className = `form-status visible ${kind}`;
  statusBox.textContent = message;
}

function hideStatus() {
  statusBox.className = "form-status";
  statusBox.textContent = "";
}

function setLoading(isLoading) {
  submitBtn.disabled = isLoading;
  submitBtn.querySelector(".btn-label").textContent = isLoading ? "Отправка..." : "Отправить сообщение";
}

// Best-effort client-side validation - the API remains the source of truth.
function validateClientSide(data) {
  const errors = {};
  if (!data.name || data.name.trim().length < 2) {
    errors.name = "Введите имя (минимум 2 символа).";
  }
  if (!data.phone || data.phone.trim().length < 5) {
    errors.phone = "Введите корректный номер телефона.";
  }
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(data.email || "")) {
    errors.email = "Введите корректный email.";
  }
  if (!data.comment || data.comment.trim().length < 5) {
    errors.comment = "Сообщение должно содержать минимум 5 символов.";
  }
  return errors;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  hideStatus();
  clearFieldErrors();

  const formData = new FormData(form);
  const payload = {
    name: formData.get("name")?.trim(),
    phone: formData.get("phone")?.trim(),
    email: formData.get("email")?.trim(),
    comment: formData.get("comment")?.trim(),
  };

  const clientErrors = validateClientSide(payload);
  if (Object.keys(clientErrors).length > 0) {
    Object.entries(clientErrors).forEach(([field, message]) => setFieldError(field, message));
    showStatus("error", "Пожалуйста, исправьте ошибки в форме.");
    return;
  }

  setLoading(true);
  try {
    const response = await fetch(`${API_BASE}/api/contact`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });

    const body = await response.json().catch(() => null);

    if (response.status === 201 && body?.success) {
      const insights = body.data?.ai_insights;
      const sentimentMap = { positive: "позитивная", neutral: "нейтральная", negative: "негативная" };
      const detail = insights
        ? ` (тональность: ${sentimentMap[insights.sentiment] || insights.sentiment}, категория: ${insights.category})`
        : "";
      showStatus("success", `Спасибо! Ваше сообщение получено${detail}. Мы отправили подтверждение на вашу почту.`);
      form.reset();
      return;
    }

    if (response.status === 422 && body?.error?.details?.errors) {
      body.error.details.errors.forEach((err) => {
        if (err.field) setFieldError(err.field, err.message);
      });
      showStatus("error", "Пожалуйста, проверьте правильность заполнения полей.");
      return;
    }

    if (response.status === 429) {
      showStatus("error", body?.error?.message || "Слишком много запросов. Попробуйте позже.");
      return;
    }

    showStatus("error", body?.error?.message || "Не удалось отправить сообщение. Попробуйте позже.");
  } catch (error) {
    console.error(error);
    showStatus("error", "Не удалось связаться с сервером. Проверьте подключение к интернету.");
  } finally {
    setLoading(false);
  }
});
