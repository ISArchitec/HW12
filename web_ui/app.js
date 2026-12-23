/**
 * @typedef {{name: string, password: string}} CredentialsRequest
 * @typedef {{message: string}} RegistrationResponse
 * @typedef {{name: string}} SessionResponse
 * @typedef {{error: string}} ErrorResponse
 */

const api = new URL(document.querySelector('meta[name="api-url"]').content);
if (["localhost", "127.0.0.1"].includes(location.hostname)) {
  api.hostname = location.hostname;
}

const form = document.querySelector("#register");
const username = document.querySelector("#name");
const password = document.querySelector("#password");
const reveal = document.querySelector("#reveal");
const submit = form.querySelector('button[type="submit"]');
const connection = document.querySelector("#connection");
const message = document.querySelector("#message");
const session = document.querySelector("#session");
const heading = document.querySelector("h1");
const switchMode = document.querySelector("#switch-mode");

let login = false;
let online = true;
let sessionCheck;

function setPasswordVisible(visible) {
  password.type = visible ? "text" : "password";
  reveal.setAttribute("aria-label", visible ? "Скрыть пароль" : "Показать пароль");
}

reveal.addEventListener("click", () => setPasswordVisible(password.type === "password"));

function setHeading(text) {
  heading.textContent = text;
  document.title = text + " · Переплёт";
}

function setMode(signIn) {
  login = signIn;
  setHeading(login ? "Вход" : "Регистрация");
  document.querySelector("#action").textContent = login ? "Войти" : "Создать аккаунт";
  document.querySelector("#prompt").textContent = login ? "Нет аккаунта?" : "Уже есть аккаунт?";
  switchMode.textContent = login ? "Зарегистрироваться" : "Войти";
  password.autocomplete = login ? "current-password" : "new-password";
  password.value = "";
  setPasswordVisible(false);
  message.textContent = "";
}

switchMode.addEventListener("click", () => {
  setMode(!login);
  (username.value.trim() ? password : username).focus();
});

function showSession(name) {
  if (!form.hidden) {
    form.reset();
    form.hidden = true;
    message.textContent = "";
    setHeading("Добро пожаловать!");
  }
  session.textContent = "Вы вошли как " + name;
}

function updateConnection(available) {
  if (online === available) return;
  online = available;
  connection.classList.toggle("error", !online);
  connection.textContent = online
    ? "Связь с сервером восстановлена."
    : "Сервер недоступен. Проверьте подключение или запустите сервер.";
}

async function checkConnection() {
  if (submit.disabled) return;
  const signal = AbortSignal.timeout(3000);
  sessionCheck = signal;
  try {
    const response = await fetch(new URL("/session", api), {
      signal, cache: "no-store", credentials: "include",
    });
    /** @type {SessionResponse | ErrorResponse} */
    const data = await response.json();
    if (sessionCheck !== signal) return;
    if (response.ok && typeof data.name === "string") {
      showSession(data.name);
    } else if (response.status === 401) {
      if (form.hidden) {
        form.hidden = false;
        session.textContent = "";
        setMode(true);
        message.classList.add("error");
        message.textContent = "Сеанс завершён. Войдите снова.";
      }
    } else {
      updateConnection(false);
      return;
    }
    updateConnection(true);
  } catch {
    if (sessionCheck === signal) updateConnection(false);
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (submit.disabled || form.hidden) return;

  const name = username.value.trim();
  message.classList.add("error");
  if (!name || !password.value.trim()) {
    message.textContent = name ? "Введите пароль." : "Введите имя пользователя.";
    (name ? password : username).focus();
    return;
  }

  submit.disabled = true;
  switchMode.disabled = true;
  sessionCheck = null;
  message.textContent = "";
  if (online) connection.textContent = "";
  try {
    /** @type {CredentialsRequest} */
    const request = { name, password: password.value };
    const response = await fetch(new URL(login ? "/login" : "/register", api), {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
      signal: AbortSignal.timeout(10000),
    });
    /** @type {RegistrationResponse | SessionResponse | ErrorResponse} */
    const result = await response.json();
    updateConnection(true);
    if (login && response.status === 200 && typeof result.name === "string") {
      showSession(result.name);
    } else if (!login && response.status === 201 && "message" in result) {
      message.classList.remove("error");
      message.textContent = result.message || "Аккаунт создан.";
      form.reset();
      setPasswordVisible(false);
    } else {
      message.textContent = result.error || "Не удалось выполнить запрос.";
    }
  } catch {
    updateConnection(false);
  } finally {
    submit.disabled = false;
    switchMode.disabled = false;
  }
});

checkConnection();
setInterval(checkConnection, 5000);
