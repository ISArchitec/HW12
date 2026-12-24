/**
 * @typedef {{name: string, password: string}} CredentialsRequest
 * @typedef {{current_password: string, new_name: string}} RenameRequest
 * @typedef {{current_password: string, new_password: string}} PasswordRequest
 * @typedef {{message: string}} RegistrationResponse
 * @typedef {{name: string}} SessionResponse
 * @typedef {{id: number, title: string|null, author: string|null, category: string|null}} Book
 * @typedef {{books: Book[]}} SearchResponse
 * @typedef {Book & {cover_file_name: string|null, price: string|null}} BookDetails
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

const onProfile = location.pathname === "/profile";
const profile = document.querySelector("#profile");
const profileActions = document.querySelector("#profile-actions");
const logout = document.querySelector("#logout");
const editForm = document.querySelector("#edit-profile");
const rename = document.querySelector("#rename");
const resetPassword = document.querySelector("#reset-password");
const removeWarning = document.querySelector("#remove-warning");
const currentPassword = document.querySelector("#current-password");
const newName = document.querySelector("#new-name");
const newPassword = document.querySelector("#new-password");
const confirmation = document.querySelector("#confirm-password");
const save = document.querySelector("#save-profile");
const cancel = document.querySelector("#cancel-edit");

const findBook = document.querySelector("#find-book");
const searchForm = document.querySelector("#book-search");
const query = document.querySelector("#book-query");
const searchBooks = document.querySelector("#search-books");
const backToProfile = document.querySelector("#back-to-profile");
const results = document.querySelector("#book-results");
const options = document.querySelector("#book-options");
const bookOption = document.querySelector("#book-option");

const openBook = document.querySelector("#open-book");
const bookDetails = document.querySelector("#book-details");
const bookTitle = document.querySelector("#book-title");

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
  if (!onProfile) {
    location.replace("/profile");
    return;
  }
  profile.hidden = false;
  session.textContent = "Вы вошли как " + name;
}

function editProfile(field) {
  editForm.reset();
  message.textContent = "";
  profileActions.hidden = Boolean(field);
  editForm.hidden = !field;
  rename.hidden = rename.disabled = field !== "name";
  resetPassword.hidden = resetPassword.disabled = field !== "password";
  removeWarning.hidden = field !== "remove";
  save.textContent = field === "remove" ? "Удалить учётную запись" : "Сохранить";
  if (field) (field === "name" ? newName : currentPassword).focus();
}

document.querySelector("#change-name").addEventListener("click", () => editProfile("name"));
document.querySelector("#change-password").addEventListener("click", () => editProfile("password"));
document.querySelector("#remove-account").addEventListener("click", () => editProfile("remove"));
logout.addEventListener("click", async () => {
  const result = await post("/logout", {}, profileActions.querySelectorAll("button"));
  if (result) location.replace("/?login=logout");
});
cancel.addEventListener("click", () => editProfile(null));

function toggleSearch(open) {
  setHeading(open ? "Найти книгу" : "Мой профиль");
  profileActions.hidden = open;
  searchForm.hidden = !open;
  searchForm.reset();
  clearResults();
  (open ? query : findBook).focus();
}

function clearResults() {
  results.hidden = true;
  openBook.disabled = true;
  options.replaceChildren();
  message.textContent = "";
}

findBook.addEventListener("click", () => toggleSearch(true));
backToProfile.addEventListener("click", () => toggleSearch(false));
query.addEventListener("input", clearResults);

searchForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (searchBooks.disabled || searchForm.hidden || profile.hidden) return;
  clearResults();
  const name = query.value.trim();
  if (!name) return showError("Введите слово для поиска.", query);

  const result = await post("/books/search", { name }, [query, searchBooks, backToProfile]);
  if (!result) return;
  if (!result.books.length) {
    message.textContent = "Книги не найдены. Попробуйте другой запрос.";
    return;
  }
  for (const book of result.books) {
    const option = bookOption.content.cloneNode(true);
    option.querySelector("input").value = book.id;
    option.querySelector("strong").textContent = book.title || "Без названия";
    option.querySelector("small").textContent = [book.author, book.category, "№ " + book.id]
      .filter(Boolean).join(" · ");
    options.append(option);
  }
  results.hidden = false;
});

options.addEventListener("change", () => {
  openBook.disabled = false;
  message.textContent = "";
});

openBook.addEventListener("click", async () => {
  const selected = options.querySelector("input:checked");
  if (!selected || searchBooks.disabled) return;
  const id = Number(selected.value);
  if (!Number.isSafeInteger(id)) return showError("Браузер не может точно передать номер издания.");
  const book = await post("/books/details", { id },
    [query, searchBooks, backToProfile, results]);
  if (!book) return;

  bookTitle.textContent = book.title || "Без названия";
  document.querySelector("#book-author").textContent = book.author || "Автор не указан";
  document.querySelector("#book-category").textContent = book.category || "Категория не указана";
  document.querySelector("#book-id").textContent = book.id;
  document.querySelector("#book-price").textContent = book.price === null
    ? "Цена не указана"
    : book.price.replace(".", ",") + " ₽";
  setHeading("Карточка книги");
  searchForm.hidden = true;
  bookDetails.hidden = false;
  bookTitle.focus();
});

document.querySelector("#back-to-results").addEventListener("click", () => {
  setHeading("Найти книгу");
  bookDetails.hidden = true;
  searchForm.hidden = false;
  options.querySelector("input:checked").focus();
});

function updateConnection(available) {
  if (online === available) return;
  online = available;
  connection.classList.toggle("error", !online);
  connection.textContent = online
    ? "Связь с сервером восстановлена."
    : "Сервер недоступен. Проверьте подключение или запустите сервер.";
}

async function checkConnection() {
  if (submit.disabled || save.disabled || logout.disabled || searchBooks.disabled) return;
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
      if (onProfile) location.replace("/?login=expired");
    } else {
      updateConnection(false);
      return;
    }
    updateConnection(true);
  } catch {
    if (sessionCheck === signal) updateConnection(false);
  }
}

function showError(text, input) {
  message.classList.add("error");
  message.textContent = text;
  input?.focus();
}

async function post(path, request, buttons) {
  for (const button of buttons) button.disabled = true;
  sessionCheck = null;
  message.textContent = "";
  if (online) connection.textContent = "";
  try {
    const response = await fetch(new URL(path, api), {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
      signal: AbortSignal.timeout(10000),
    });
    /** @type {RegistrationResponse | SessionResponse | SearchResponse | BookDetails | ErrorResponse} */
    const result = await response.json();
    updateConnection(true);
    if (response.status === 401 && onProfile) {
      location.replace("/?login=expired");
      return;
    }
    if (!response.ok) {
      showError(result.error || "Не удалось выполнить запрос.");
      return;
    }
    message.classList.remove("error");
    return result;
  } catch {
    updateConnection(false);
  } finally {
    for (const button of buttons) button.disabled = false;
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (submit.disabled || form.hidden) return;
  const name = username.value.trim();
  if (!name) return showError("Введите имя пользователя.", username);
  if (!password.value.trim()) return showError("Введите пароль.", password);

  /** @type {CredentialsRequest} */
  const request = { name, password: password.value };
  const result = await post(login ? "/login" : "/register", request, [submit, switchMode]);
  if (!result) return;
  if (login) {
    showSession(result.name);
  } else {
    message.textContent = result.message;
    form.reset();
    setPasswordVisible(false);
  }
});

editForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (save.disabled || editForm.hidden || profile.hidden) return;
  const changingName = !rename.disabled;
  if (changingName && !newName.value.trim()) return showError("Введите новое имя.", newName);
  if (!currentPassword.value.trim()) return showError("Введите текущий пароль.", currentPassword);
  if (!removeWarning.hidden) {
    const result = await post("/profile/remove", { current_password: currentPassword.value }, [save, cancel]);
    if (result) location.replace("/");
    return;
  }
  if (!changingName) {
    if (!newPassword.value.trim()) return showError("Введите новый пароль.", newPassword);
    if (newPassword.value !== confirmation.value) return showError("Пароли не совпадают.", confirmation);
  }
  /** @type {RenameRequest | PasswordRequest} */
  const request = changingName
    ? { current_password: currentPassword.value, new_name: newName.value.trim() }
    : { current_password: currentPassword.value, new_password: newPassword.value };
  const result = await post(changingName ? "/profile/name" : "/profile/password", request, [save, cancel]);
  if (!result) return;
  showSession(result.name);
  editProfile(null);
  message.textContent = changingName ? "Имя пользователя изменено." : "Пароль изменён.";
});

if (onProfile) {
  setHeading("Мой профиль");
} else {
  form.hidden = false;
  const loginReason = new URLSearchParams(location.search).get("login");
  if (loginReason === "expired" || loginReason === "logout") {
    setMode(true);
    if (loginReason === "expired") showError("Сеанс завершён. Войдите снова.");
    history.replaceState(null, "", "/");
  }
}

checkConnection();
setInterval(checkConnection, 5000);
