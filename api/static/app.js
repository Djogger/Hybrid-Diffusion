// Базовая функция для всех запросов к API
async function api(path, options = {}) {
  const token = localStorage.getItem("token");
  const headers = { ...(options.headers || {}) };

  if (token) headers["Authorization"] = `Bearer ${token}`;
  if (options.body) headers["Content-Type"] = "application/json";

  const res = await fetch(path, { ...options, headers });

  if (res.status === 401 && path !== "/token") {
    showAuth("Сессия истекла (401). Войдите заново.");
    throw new Error("Требуется авторизация");
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg = Array.isArray(data.detail)
      ? data.detail.map((e) => e.msg).join(", ")
      : data.detail || `Ошибка ${res.status}`;
    throw new Error(msg);
  }
  return data;
}

// Переключение между экраном входа и рабочей панелью
function showAuth(message = "") {
  localStorage.removeItem("token");
  document.getElementById("workspace-screen").classList.add("hidden");
  document.getElementById("auth-screen").classList.remove("hidden");
  document.getElementById("login-status").textContent = message;
}

function showWorkspace(username) {
  document.getElementById("role-badge").textContent = username;
  document.getElementById("admin-section").classList.toggle("hidden", username !== "admin");
  document.getElementById("auth-screen").classList.add("hidden");
  document.getElementById("workspace-screen").classList.remove("hidden");
}

// Вход (POST /token) -> проверка профиля (GET /me)
document.getElementById("login-form").onsubmit = async (e) => {
  e.preventDefault();
  const status = document.getElementById("login-status");
  status.textContent = "";

  try {
    const data = await api("/token", {
      method: "POST",
      body: JSON.stringify({
        username: document.getElementById("username").value.trim(),
        password: document.getElementById("password").value.trim(),
      }),
    });
    localStorage.setItem("token", data.access_token);
    await initSession();
  } catch (err) {
    status.textContent = err.message;
  }
};

async function initSession() {
  if (!localStorage.getItem("token")) return;
  try {
    const user = await api("/me");
    showWorkspace(user.username);
  } catch {}
}

document.getElementById("logout-btn").onclick = () => showAuth();

// Кнопки проверки /health и /info
const serviceOutput = document.getElementById("service-output");

document.getElementById("btn-health").onclick = async () => {
  serviceOutput.classList.remove("hidden");
  serviceOutput.textContent = "Запрос /health...";
  try {
    const data = await api("/health");
    serviceOutput.textContent = JSON.stringify(data, null, 2);
  } catch (err) {
    serviceOutput.textContent = err.message;
  }
};

document.getElementById("btn-info").onclick = async () => {
  serviceOutput.classList.remove("hidden");
  serviceOutput.textContent = "Запрос /info...";
  try {
    const data = await api("/info");
    serviceOutput.textContent = JSON.stringify(data, null, 2);
  } catch (err) {
    serviceOutput.textContent = err.message;
  }
};

// Генерация числа (POST /forward)
document.getElementById("forward-form").onsubmit = async (e) => {
  e.preventDefault();
  const status = document.getElementById("forward-status");
  const previewBox = document.getElementById("forward-result");
  const img = document.getElementById("digit-preview");

  status.className = "status";
  status.textContent = "Генерация...";

  try {
    const digit = Number(document.getElementById("digit-input").value);
    const data = await api("/forward", {
      method: "POST",
      body: JSON.stringify({ digit }),
    });

    img.src = data.image_base64.startsWith("data:")
      ? data.image_base64
      : `data:image/png;base64,${data.image_base64}`;
    previewBox.classList.remove("hidden");
    status.textContent = "";
  } catch (err) {
    status.className = "status err";
    status.textContent = err.message;
  }
};

// Вывести историю запросов (GET /history)
async function loadHistory() {
  const container = document.getElementById("history-list");
  const progressWrap = document.getElementById("history-progress-wrap");
  const progressBar = document.getElementById("history-progress-bar");

  container.innerHTML = "";
  progressWrap.classList.remove("hidden");
  progressBar.style.width = "10%";

  let percent = 10;
  const timer = setInterval(() => {
    percent += (90 - percent) * 0.15;
    progressBar.style.width = `${percent.toFixed(1)}%`;
  }, 120);

  try {
    const items = await api("/history");

    clearInterval(timer);
    progressBar.style.width = "100%";

    setTimeout(() => {
      progressWrap.classList.add("hidden");
      progressBar.style.width = "0%";
    }, 300);

    if (items.length === 0) {
      container.textContent = "История пока пуста.";
      return;
    }

    items.forEach((item) => {
      const card = document.createElement("div");
      card.className = "history-card";
      card.innerHTML = `
        <div><b>${item.username}</b> · Цифра <b>${item.prompt_description}</b></div>
        <img src="data:image/png;base64,${item.generation}" width="96" height="96" />
        <small style="color: #6b7280; font-size: 11px;">${new Date(item.created_at).toLocaleString()}</small>
      `;
      container.appendChild(card);
    });
  } catch (err) {
    clearInterval(timer);
    progressWrap.classList.add("hidden");
    container.textContent = err.message;
  }
}

// Очистка истории для admin (DELETE /history)
document.getElementById("btn-clear-history").onclick = async () => {
  const status = document.getElementById("history-status");
  status.className = "status";

  try {
    const data = await api("/history", { method: "DELETE" });
    status.className = "status ok";
    status.textContent = `Удалено записей: ${data.deleted}`;
    document.getElementById("history-list").innerHTML = "История очищена.";
  } catch (err) {
    status.className = "status err";
    status.textContent = err.message;
  }
};

document.getElementById("load-history-btn").onclick = loadHistory;

initSession();
