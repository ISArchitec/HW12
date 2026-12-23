/**
 * @typedef {{name: string, password: string}} RegistrationRequest
 * @typedef {{message: string}} RegistrationResponse
 * @typedef {{error: string}} ErrorResponse
 * @typedef {{status: string}} HealthResponse
 */

const api = document.querySelector('meta[name="api-url"]').content;
const form = document.querySelector("#register");
const username = document.querySelector("#name");
const password = document.querySelector("#password");
const reveal = document.querySelector("#reveal");
const submit = form.querySelector('button[type="submit"]');
const connection = document.querySelector("#connection");
const message = document.querySelector("#message");

reveal.addEventListener("click", () => {
  const hidden = password.type === "password";
  password.type = hidden ? "text" : "password";
  reveal.setAttribute("aria-label", hidden ? "Скрыть пароль" : "Показать пароль");
});

let online = true;

function updateConnection(available) {
  if (online === available) return;
  online = available;
  connection.classList.toggle("error", !online);
  connection.textContent = online
    ? "Связь с сервером восстановлена."
    : "Сервер недоступен. Проверьте подключение или запустите сервер.";
}

let healthCheck;

async function checkConnection() {
  if (submit.disabled) return;
  const signal = AbortSignal.timeout(3000);
  healthCheck = signal;
  try {
    const response = await fetch(api + "/health", { signal, cache: "no-store" });
    /** @type {HealthResponse} */
    const data = await response.json();
    if (healthCheck === signal) updateConnection(response.ok && data.status === "ok");
  } catch {
    if (healthCheck === signal) updateConnection(false);
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (submit.disabled) return;

  const name = username.value.trim();
  message.classList.add("error");
  if (!name || !password.value.trim()) {
    message.textContent = name ? "Введите пароль." : "Введите имя пользователя.";
    (name ? password : username).focus();
    return;
  }

  submit.disabled = true;
  healthCheck = null;
  message.textContent = "";
  if (online) connection.textContent = "";
  try {
    /** @type {RegistrationRequest} */
    const request = { name, password: password.value };
    const response = await fetch(api + "/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
      signal: AbortSignal.timeout(10000),
    });
    /** @type {RegistrationResponse | ErrorResponse} */
    const result = await response.json();
    updateConnection(true);
    if (response.status === 201 && "message" in result) {
      message.classList.remove("error");
      message.textContent = result.message || "Аккаунт создан.";
      form.reset();
      password.type = "password";
      reveal.setAttribute("aria-label", "Показать пароль");
    } else {
      message.textContent = "error" in result ? result.error : "Не удалось создать аккаунт.";
    }
  } catch {
    updateConnection(false);
  } finally {
    submit.disabled = false;
  }
});

checkConnection();
setInterval(checkConnection, 5000);
