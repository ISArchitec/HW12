/**
 * @typedef {{name: string, password: string}} CredentialsRequest
 * @typedef {{current_password: string, new_name: string}} RenameRequest
 * @typedef {{current_password: string, new_password: string}} PasswordRequest
 * @typedef {{message: string}} RegistrationResponse
 * @typedef {{name: string}} SessionResponse
 * @typedef {{id: number, title: string|null, author: string|null, category: string|null, cover_file_name: string|null, rating: number|null}} Book
 * @typedef {{books: Book[]}} SearchResponse
 * @typedef {{id: number, title: string|null, author: string|null, category: string|null, cover_file_name: string|null}} WishListBook
 * @typedef {{name: string, books: WishListBook[]}} WishList
 * @typedef {{wish_lists: WishList[]}} WishListsResponse
 * @typedef {{id: number, text: string, answer: string|null}} SupportRequest
 * @typedef {{support_requests: SupportRequest[]}} SupportRequestsResponse
 * @typedef {{id: number, text: string, rating: number}} Review
 * @typedef {Review & {moderation_status: string, book_description_id: number|null}} PersonalReview
 * @typedef {Book & {price: string|null, has_offer: boolean, reviews: Review[]}} BookDetails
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

const myReviews = document.querySelector("#my-reviews");
const personalReviews = document.querySelector("#personal-reviews");
const myReviewList = document.querySelector("#my-review-list");
const reviewsToProfile = document.querySelector("#reviews-to-profile");
const myWishLists = document.querySelector("#my-wish-lists");
const wishLists = document.querySelector("#wish-lists");
const wishListsToProfile = document.querySelector("#wish-lists-to-profile");
const createWishList = document.querySelector("#create-wish-list");
const wishListName = document.querySelector("#wish-list-name");
const saveWishList = document.querySelector("#save-wish-list");
const wishListItems = document.querySelector("#wish-list-items");
const mySupportRequests = document.querySelector("#my-support-requests");
const supportRequests = document.querySelector("#support-requests");
const supportRequestsToProfile = document.querySelector("#support-requests-to-profile");
const createSupportRequest = document.querySelector("#create-support-request");
const supportRequestText = document.querySelector("#support-request-text");
const sendSupportRequest = document.querySelector("#send-support-request");
const supportRequestItems = document.querySelector("#support-request-items");

const findBook = document.querySelector("#find-book");
const searchForm = document.querySelector("#book-search");
const query = document.querySelector("#book-query");
const searchBooks = document.querySelector("#search-books");
const backToProfile = document.querySelector("#back-to-profile");
const results = document.querySelector("#book-results");
const options = document.querySelector("#book-options");
const bookOption = document.querySelector("#book-option");

const reader = document.querySelector("#reader");
const reviewDetails = document.querySelector("#review-details");
const backToBook = document.querySelector("#back-to-book");
const backToResults = document.querySelector("#back-to-results");
const bookDetails = document.querySelector("#book-details");
const bookTitle = document.querySelector("#book-title");
const bookOwnReviews = document.querySelector("#book-own-reviews");
const addToCartForm = document.querySelector("#add-to-cart");
const cartQuantity = document.querySelector("#cart-quantity");
const addBookToCart = document.querySelector("#add-book-to-cart");
const bookCartFeedback = document.querySelector("#book-cart-feedback");
const bookWishList = document.querySelector("#book-wish-list");
const addBookToWishList = document.querySelector("#add-book-to-wish-list");
const bookWishListFeedback = document.querySelector("#book-wish-list-feedback");

let routeRequest;
let ownBookReviewsRequest;
let openedBook;
let reviewDraftBookId;
let addToCartPending = false;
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
  history.replaceState(null, "", location.pathname);
  setHeading(open ? "Найти книгу" : "Мой профиль");
  profileActions.hidden = open;
  searchForm.hidden = !open;
  searchForm.reset();
  clearResults();
  (open ? query : findBook).focus();
}

function clearResults() {
  results.hidden = true;
  delete results.dataset.query;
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
    option.querySelector("a").href = "#book/" + book.id;
    showCover(option.querySelector(".cover"), book);
    option.querySelector(".rating").textContent = ratingText(book.rating);
    option.querySelector("strong").textContent = book.title || "Без названия";
    option.querySelector("small").textContent = [book.author, book.category, "№ " + book.id]
      .filter(Boolean).join(" · ");
    options.append(option);
  }
  results.dataset.query = name;
  results.hidden = false;
});

const coverRequests = new Map();
const coverObserver = typeof IntersectionObserver === "undefined" ? null : new IntersectionObserver(entries => {
  for (const entry of entries) {
    if (!entry.isIntersecting) continue;
    coverObserver.unobserve(entry.target);
    loadCover(entry.target, entry.target.dataset.file);
  }
});

function loadCover(image, file) {
  if (!coverRequests.has(file)) {
    const request = fetch(new URL("/images/" + encodeURIComponent(file), api), { credentials: "include" })
      .then(response => response.ok ? response.json() : null)
      .then(data => data && /^image\/(svg\+xml|png|jpeg|webp)$/.test(data.media_type)
        ? "data:" + data.media_type + ";base64," + data.content_base64 : null)
      .catch(() => null);
    coverRequests.set(file, request);
  }
  coverRequests.get(file).then(source => {
    if (source) image.src = source;
    else {
      coverRequests.delete(file);
      image.remove();
    }
  });
}

function showCover(container, book) {
  container.textContent = book.title || "Переплёт";
  const file = book.cover_file_name;
  if (!file || /[/\\]/.test(file) || file === "." || file === "..") return;
  const image = new Image();
  image.alt = "";
  image.loading = "lazy";
  image.onerror = () => image.remove();
  container.append(image);
  image.dataset.file = file;
  if (coverObserver) coverObserver.observe(image);
  else loadCover(image, file);
}

function ratingText(rating) {
  return rating == null ? "Нет оценок" : "★ " + rating.toLocaleString("ru", { maximumFractionDigits: 1 }) + " из 5";
}

function showBook(book) {
  if (reviewDraftBookId !== book.id) {
    document.querySelector("#review-form").reset();
    document.querySelector("#review-feedback").textContent = "";
    reviewDraftBookId = book.id;
  }
  showCover(bookDetails.querySelector(".cover"), book);
  bookTitle.textContent = book.title || "Без названия";
  document.querySelector("#book-author").textContent = book.author || "Автор не указан";
  document.querySelector("#book-category").textContent = book.category || "Категория не указана";
  document.querySelector("#book-id").textContent = book.id;
  document.querySelector("#book-price").textContent = book.has_offer
    ? book.price.replace(".", ",") + " ₽" : "Нет в продаже";
  addToCartForm.reset();
  cartQuantity.disabled = addBookToCart.disabled = !book.has_offer || addToCartPending;
  bookCartFeedback.textContent = "";
  bookWishList.replaceChildren();
  bookWishList.disabled = addBookToWishList.disabled = true;
  bookWishListFeedback.textContent = "Загружаем списки желаний…";

  const reviews = document.querySelector("#reviews");
  const average = book.reviews.length
    ? book.reviews.reduce((sum, review) => sum + review.rating, 0) / book.reviews.length
    : null;
  document.querySelector("#book-rating").textContent = ratingText(book.rating ?? average);
  reviews.textContent = book.reviews.length ? "" : "Пока нет отзывов.";
  for (const review of book.reviews) {
    const item = document.querySelector("#review-option").content.cloneNode(true);
    item.querySelector(".rating").textContent = ratingText(review.rating);
    item.querySelector("p").textContent = review.text.length > 200
      ? review.text.slice(0, 200).trimEnd() + "…" : review.text;
    item.querySelector("a").href = "#book/" + book.id + "/review/" + review.id;
    reviews.append(item);
  }
  bookDetails.hidden = false;
  bookTitle.focus({ preventScroll: true });
}

addToCartForm.addEventListener("submit", async event => {
  event.preventDefault();
  if (addToCartPending || addBookToCart.disabled || bookDetails.hidden) return;
  const bookId = Number(reader.dataset.book);
  if (!Number.isSafeInteger(bookId) || bookId < 1) {
    bookCartFeedback.textContent = "Браузер не может точно передать номер издания.";
    return showError(bookCartFeedback.textContent);
  }
  const quantity = Number(cartQuantity.value);
  if (!Number.isSafeInteger(quantity) || quantity < 1) {
    bookCartFeedback.textContent = "Введите целое положительное количество.";
    return showError(bookCartFeedback.textContent, cartQuantity);
  }
  const signal = routeRequest?.signal;
  addToCartPending = true;
  cartQuantity.disabled = addBookToCart.disabled = true;
  bookCartFeedback.textContent = "";
  try {
    const result = await post("/profile/cart/items", { book_id: bookId, quantity }, [], signal);
    if (signal?.aborted || bookDetails.hidden || Number(reader.dataset.book) !== bookId) return;
    bookCartFeedback.textContent = result?.message || message.textContent || "Не удалось добавить книгу.";
  } finally {
    addToCartPending = false;
    const available = !bookDetails.hidden && openedBook?.id === Number(reader.dataset.book) && openedBook.has_offer;
    cartQuantity.disabled = addBookToCart.disabled = !available;
  }
});

const reviewForm = document.querySelector("#review-form");
reviewForm.addEventListener("submit", async event => {
  event.preventDefault();
  const reviewText = document.querySelector("#review-text-input");
  const reviewRating = document.querySelector("#review-rating-input");
  const feedback = document.querySelector("#review-feedback");
  if (!reviewText.value.trim() || !reviewRating.value) {
    feedback.textContent = "Напишите отзыв и выберите оценку.";
    return;
  }
  const bookId = Number(reader.dataset.book);
  const result = await post("/books/reviews", {
    id: bookId, text: reviewText.value.trim(), rating: Number(reviewRating.value),
  }, [reviewText, reviewRating, document.querySelector("#send-review")]);
  if (reviewDraftBookId !== bookId) return;
  if (result) reviewForm.reset();
  if (Number(reader.dataset.book) !== bookId || bookDetails.hidden) return;
  if (!result) {
    feedback.textContent = message.textContent || "Не удалось отправить отзыв.";
    return;
  }
  feedback.textContent = result.message;
  await showOwnBookReviews(bookId);
});

function showReview(book, reviewId) {
  const review = book.reviews.find(item => item.id === reviewId);
  if (!review) return showError("Отзыв не найден.");
  const title = document.querySelector("#review-title");
  title.textContent = book.title || "Без названия";
  document.querySelector("#review-rating").textContent = ratingText(review.rating);
  document.querySelector("#review-text").textContent = review.text;
  reviewDetails.hidden = false;
  title.focus({ preventScroll: true });
}

myWishLists.addEventListener("click", () => {
  history.pushState({ from: location.hash }, "", "#wish-lists");
  renderRoute();
});

document.querySelector("#manage-wish-lists").addEventListener("click", event => {
  event.preventDefault();
  history.pushState({ from: location.hash }, "", "#wish-lists");
  renderRoute();
});

myReviews.addEventListener("click", () => {
  history.pushState({ from: location.hash }, "", "#my-reviews");
  renderRoute();
});

mySupportRequests.addEventListener("click", () => {
  history.pushState({ from: location.hash }, "", "#support-requests");
  renderRoute();
});

async function showPersonalReviews() {
  setHeading("Мои отзывы");
  profileActions.hidden = editForm.hidden = searchForm.hidden = reader.hidden = wishLists.hidden = supportRequests.hidden = true;
  profile.hidden = false;
  document.body.classList.remove("reading");
  personalReviews.hidden = false;
  reviewsToProfile.focus();
  myReviewList.textContent = "Загружаем отзывы…";
  routeRequest = new AbortController();
  const { signal } = routeRequest;
  const result = await sendRequest("/profile/reviews", { method: "GET", cache: "no-store" }, [], signal);
  if (signal.aborted) return;
  myReviewList.textContent = "";
  if (!result) return;

  const emptyList = "У вас пока нет отзывов.";
  if (!result.reviews.length) myReviewList.textContent = emptyList;
  for (const review of result.reviews) {
    appendPersonalReview(myReviewList, review, signal, emptyList, true);
  }
}

function appendPersonalReview(list, review, signal, emptyList, linkToBook) {
  const statuses = { New: "На модерации", Accepted: "Опубликован", Declined: "Отклонён" };
  const item = document.querySelector("#my-review-option").content.cloneNode(true);
  const card = item.querySelector(".review");
  item.querySelector(".rating").textContent = ratingText(review.rating);
  item.querySelector(".moderation-status").textContent = statuses[review.moderation_status] || "Статус неизвестен";
  item.querySelector("p").textContent = review.text;
  if (linkToBook && Number.isSafeInteger(review.book_description_id) && review.book_description_id > 0) {
    const link = document.createElement("a");
    link.href = "#book/" + review.book_description_id;
    link.textContent = "К книге № " + review.book_description_id;
    card.append(link);
  }
  if (review.moderation_status === "New" || review.moderation_status === "Declined") {
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "delete-review";
    remove.textContent = "Удалить";
    remove.addEventListener("click", async () => {
      if (!Number.isSafeInteger(review.id)) return showError("Браузер не может точно передать номер отзыва.");
      const buttons = list.querySelectorAll(".delete-review");
      const response = await sendRequest("/profile/reviews/" + review.id, { method: "DELETE" }, buttons, signal);
      if (!response || signal.aborted) return;
      card.remove();
      if (!list.childElementCount) list.textContent = emptyList;
      message.textContent = response.message;
    });
    card.append(remove);
  }
  list.append(item);
}

async function showOwnBookReviews(bookId) {
  ownBookReviewsRequest?.abort();
  ownBookReviewsRequest = new AbortController();
  const { signal } = ownBookReviewsRequest;
  bookOwnReviews.textContent = "Загружаем ваши отзывы…";
  const result = await sendRequest("/profile/reviews?book_id=" + bookId, {
    method: "GET", cache: "no-store",
  }, [], signal, false);
  if (signal.aborted || bookDetails.hidden || Number(reader.dataset.book) !== bookId) return;
  if (!result) {
    bookOwnReviews.textContent = "Не удалось загрузить ваши отзывы.";
    return;
  }
  const unpublished = result.reviews.filter(review =>
    review.moderation_status === "New" || review.moderation_status === "Declined");
  const emptyList = "Здесь пока нет неопубликованных отзывов.";
  bookOwnReviews.textContent = unpublished.length ? "" : emptyList;
  for (const review of unpublished) {
    appendPersonalReview(bookOwnReviews, review, signal, emptyList, false);
  }
}

async function loadWishLists(signal) {
  wishListItems.textContent = "Загружаем списки желаний…";
  const result = await sendRequest("/profile/wish-lists", { method: "GET", cache: "no-store" }, [], signal, false);
  if (signal.aborted) return false;
  wishListItems.replaceChildren();
  if (!result) {
    wishListItems.textContent = "Не удалось загрузить списки желаний.";
    return false;
  }
  if (!result.wish_lists.length) wishListItems.textContent = "У вас пока нет списков желаний.";
  for (const wishList of result.wish_lists) {
    const card = document.createElement("article");
    card.className = "review";
    const title = document.createElement("h3");
    title.textContent = wishList.name;
    card.append(title);
    if (!wishList.books.length) {
      const empty = document.createElement("p");
      empty.textContent = "В этом списке пока нет книг.";
      card.append(empty);
    }
    for (const book of wishList.books) {
      const row = document.createElement("div");
      const option = bookOption.content.cloneNode(true);
      option.querySelector("a").href = "#book/" + book.id;
      showCover(option.querySelector(".cover"), book);
      option.querySelector("strong").textContent = book.title || "Без названия";
      option.querySelector("small").textContent = [book.author, book.category, "№ " + book.id]
        .filter(Boolean).join(" · ");
      option.querySelector(".rating").remove();
      row.append(option);
      const remove = document.createElement("button");
      remove.type = "button";
      remove.textContent = "Убрать из списка";
      remove.setAttribute("aria-label", "Убрать книгу № " + book.id + " из списка «" + wishList.name + "»");
      remove.addEventListener("click", () => changeWishList(
        { action: "remove_book", name: wishList.name, book_id: book.id }, signal));
      row.append(remove);
      card.append(row);
    }
    const remove = document.createElement("button");
    remove.type = "button";
    remove.textContent = "Удалить список";
    remove.setAttribute("aria-label", "Удалить список «" + wishList.name + "»");
    remove.addEventListener("click", () => changeWishList({ action: "delete", name: wishList.name }, signal));
    card.append(remove);
    wishListItems.append(card);
  }
  return true;
}

let wishListChangePending = false;
async function changeWishList(request, signal) {
  if (wishListChangePending) return false;
  wishListChangePending = true;
  const controls = wishLists.querySelectorAll("button, input");
  for (const control of controls) control.disabled = true;
  try {
    const result = await post("/profile/wish-lists", request, [], signal);
    if (!result || signal.aborted) return false;
    if (!await loadWishLists(signal)) return false;
    message.textContent = result.message;
    return true;
  } finally {
    for (const control of controls) control.disabled = false;
    wishListChangePending = false;
  }
}

async function showWishLists() {
  setHeading("Мои списки желаний");
  profile.hidden = false;
  profileActions.hidden = editForm.hidden = searchForm.hidden = reader.hidden = personalReviews.hidden = supportRequests.hidden = true;
  myReviewList.replaceChildren();
  wishLists.hidden = false;
  document.body.classList.remove("reading");
  message.textContent = "";
  wishListsToProfile.focus();
  routeRequest = new AbortController();
  await loadWishLists(routeRequest.signal);
}

createWishList.addEventListener("submit", async event => {
  event.preventDefault();
  if (saveWishList.disabled || wishLists.hidden) return;
  const name = wishListName.value;
  if (!name.trim()) return showError("Введите название списка.", wishListName);
  if (await changeWishList({ action: "create", name }, routeRequest.signal)) createWishList.reset();
});

let supportRequestLoad;
async function loadSupportRequests(signal) {
  supportRequestLoad?.abort();
  supportRequestLoad = new AbortController();
  const loadSignal = AbortSignal.any([signal, supportRequestLoad.signal]);
  supportRequestItems.textContent = "Загружаем обращения…";
  const result = await sendRequest("/profile/support-requests", { method: "GET", cache: "no-store" }, [], loadSignal, false);
  if (loadSignal.aborted) return false;
  supportRequestItems.replaceChildren();
  if (!result) {
    supportRequestItems.textContent = "Не удалось загрузить обращения.";
    return false;
  }
  if (!result.support_requests.length) supportRequestItems.textContent = "У вас пока нет обращений.";
  for (const request of result.support_requests) {
    const card = document.createElement("article");
    card.className = "review";
    const title = document.createElement("h3");
    title.textContent = "Обращение № " + request.id;
    const text = document.createElement("p");
    text.textContent = request.text;
    const answer = document.createElement("p");
    answer.className = "support-answer";
    answer.textContent = request.answer === null ? "Ответ пока не получен." : "Ответ поддержки: " + request.answer;
    card.append(title, text, answer);
    supportRequestItems.append(card);
  }
  return true;
}

async function showSupportRequests() {
  setHeading("Мои обращения");
  profile.hidden = false;
  profileActions.hidden = editForm.hidden = searchForm.hidden = reader.hidden = personalReviews.hidden = wishLists.hidden = true;
  supportRequests.hidden = false;
  document.body.classList.remove("reading");
  message.textContent = "";
  supportRequestsToProfile.focus();
  routeRequest = new AbortController();
  await loadSupportRequests(routeRequest.signal);
}

let supportRequestPending = false;
createSupportRequest.addEventListener("submit", async event => {
  event.preventDefault();
  if (supportRequestPending || supportRequests.hidden) return;
  const text = supportRequestText.value;
  if (!text.trim()) return showError("Введите текст обращения.", supportRequestText);
  supportRequestPending = true;
  try {
    const result = await post("/profile/support-requests", { text }, [sendSupportRequest], routeRequest.signal);
    if (!result || routeRequest.signal.aborted) return;
    createSupportRequest.reset();
    if (await loadSupportRequests(routeRequest.signal)) message.textContent = result.message;
  } finally {
    supportRequestPending = false;
  }
});

async function loadBookWishLists(bookId, signal) {
  bookWishList.disabled = addBookToWishList.disabled = true;
  const result = await sendRequest("/profile/wish-lists", { method: "GET", cache: "no-store" }, [], signal, false);
  if (signal.aborted || reader.hidden || Number(reader.dataset.book) !== bookId) return false;
  if (!result) {
    bookWishListFeedback.textContent = "Не удалось загрузить списки желаний.";
    return false;
  }
  bookWishList.replaceChildren();
  let available = false;
  for (const wishList of result.wish_lists) {
    const option = document.createElement("option");
    option.value = wishList.name;
    option.textContent = wishList.name;
    option.disabled = wishList.books.some(book => book.id === bookId);
    available ||= !option.disabled;
    bookWishList.append(option);
  }
  if (available) {
    bookWishList.selectedIndex = [...bookWishList.options].findIndex(option => !option.disabled);
    bookWishList.disabled = addBookToWishList.disabled = false;
    bookWishListFeedback.textContent = "";
  } else {
    bookWishList.disabled = addBookToWishList.disabled = true;
    bookWishListFeedback.textContent = result.wish_lists.length
      ? "Книга уже есть во всех ваших списках." : "Сначала создайте список желаний.";
  }
  return true;
}

document.querySelector("#add-to-wish-list").addEventListener("submit", async event => {
  event.preventDefault();
  if (addBookToWishList.disabled || bookDetails.hidden) return;
  const bookId = Number(reader.dataset.book);
  if (!Number.isSafeInteger(bookId)) return showError("Браузер не может точно передать номер издания.");
  const name = bookWishList.value;
  const result = await post("/profile/wish-lists", { action: "add", name, book_id: bookId },
    [bookWishList, addBookToWishList], routeRequest.signal);
  if (!result || routeRequest.signal.aborted || Number(reader.dataset.book) !== bookId) return;
  if (await loadBookWishLists(bookId, routeRequest.signal)) bookWishListFeedback.textContent = result.message;
});

async function renderRoute() {
  routeRequest?.abort();
  routeRequest = null;
  ownBookReviewsRequest?.abort();
  ownBookReviewsRequest = null;
  const route = /^#book\/(\d+)(?:\/review\/(\d+))?$/.exec(location.hash);
  if (location.hash === "#my-reviews") return showPersonalReviews();
  if (location.hash === "#wish-lists") return showWishLists();
  if (location.hash === "#support-requests") return showSupportRequests();
  if (!supportRequests.hidden) {
    supportRequests.hidden = true;
    supportRequestItems.replaceChildren();
    message.textContent = "";
    if (!route && !history.state?.query) {
      setHeading("Мой профиль");
      profileActions.hidden = false;
      mySupportRequests.focus();
      return;
    }
  }
  if (!wishLists.hidden) {
    wishLists.hidden = true;
    wishListItems.replaceChildren();
    message.textContent = "";
    if (!route && !history.state?.query) {
      setHeading("Мой профиль");
      profileActions.hidden = false;
      myWishLists.focus();
      return;
    }
  }
  if (!personalReviews.hidden) {
    personalReviews.hidden = true;
    myReviewList.replaceChildren();
    message.textContent = "";
    if (!route && !history.state?.query) {
      setHeading("Мой профиль");
      profileActions.hidden = false;
      myReviews.focus();
      return;
    }
  }
  const previousQuery = history.state?.query;
  if (!route && reader.hidden && !previousQuery) return;
  profile.hidden = false;
  const previous = reader.dataset.book;
  document.body.classList.toggle("reading", Boolean(route));
  reader.hidden = !route;
  bookDetails.hidden = reviewDetails.hidden = true;
  searchForm.hidden = Boolean(route);
  profileActions.hidden = true;
  message.textContent = "";
  if (!route) {
    openedBook = null;
    setHeading("Найти книгу");
    if (previousQuery) query.value = previousQuery;
    if (previousQuery && results.dataset.query !== previousQuery.trim()) {
      searchForm.requestSubmit();
    }
    (options.querySelector('[href="#book/' + previous + '"]') || query).focus();
    return;
  }

  editForm.hidden = true;
  reader.dataset.book = route[1];
  backToBook.hidden = !route[2];
  backToResults.hidden = Boolean(route[2]);
  backToResults.textContent = history.state?.from === "#my-reviews"
    ? "← К моим отзывам" : history.state?.from === "#wish-lists"
      ? "← К спискам желаний" : "← К результатам поиска";
  setHeading(route[2] ? "Отзыв о книге" : "Карточка книги");
  window.scrollTo(0, 0);
  const id = Number(route[1]);
  if (!Number.isSafeInteger(id) || (route[2] && !Number.isSafeInteger(Number(route[2])))) {
    return showError("Браузер не может точно передать номер издания или отзыва.");
  }
  if (openedBook?.id !== id) {
    routeRequest = new AbortController();
    const book = await post("/books/details", { id }, [], routeRequest.signal);
    if (!book) return;
    openedBook = book;
  }
  if (route[2]) showReview(openedBook, Number(route[2]));
  else {
    showBook(openedBook);
    routeRequest ??= new AbortController();
    await Promise.all([showOwnBookReviews(id), loadBookWishLists(id, routeRequest.signal)]);
  }
}

profile.addEventListener("click", event => {
  const link = event.target.closest('a[href^="#book/"]');
  if (!link || event.button || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
  event.preventDefault();
  if (reader.hidden && personalReviews.hidden && wishLists.hidden && supportRequests.hidden) history.replaceState({ query: query.value }, "", location.href);
  history.pushState({ from: location.hash }, "", link.hash);
  renderRoute();
});

function goBack() {
  const target = !supportRequests.hidden ? history.state?.from || ""
    : !wishLists.hidden ? history.state?.from || ""
    : !personalReviews.hidden ? ""
    : !backToBook.hidden ? "#book/" + reader.dataset.book
    : history.state?.from === "#my-reviews" || history.state?.from === "#wish-lists"
      ? history.state.from : "";
  if (history.state?.from === target) return history.back();
  history.replaceState(null, "", location.pathname + target);
  renderRoute();
}

reviewsToProfile.addEventListener("click", goBack);
wishListsToProfile.addEventListener("click", goBack);
supportRequestsToProfile.addEventListener("click", goBack);
backToResults.addEventListener("click", goBack);
backToBook.addEventListener("click", goBack);
if (onProfile) {
  window.addEventListener("hashchange", renderRoute);
  window.addEventListener("keydown", event => {
    if (event.key === "Escape" && (!reader.hidden || !personalReviews.hidden || !wishLists.hidden || !supportRequests.hidden) && !event.repeat) goBack();
  });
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

function post(path, request, buttons, signal) {
  return sendRequest(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  }, buttons, signal);
}

async function sendRequest(path, options, buttons, signal, clearMessage = true) {
  for (const button of buttons) button.disabled = true;
  sessionCheck = null;
  if (clearMessage) message.textContent = "";
  if (online) connection.textContent = "";
  const timeout = AbortSignal.timeout(10000);
  try {
    const response = await fetch(new URL(path, api), {
      ...options,
      credentials: "include",
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    });
    /** @type {RegistrationResponse | SessionResponse | SearchResponse | BookDetails | WishListsResponse | SupportRequestsResponse | {reviews: PersonalReview[]} | ErrorResponse} */
    const result = await response.json();
    if (signal?.aborted) return;
    updateConnection(true);
    if (response.status === 401 && onProfile) {
      location.replace("/?login=expired");
      return;
    }
    if (!response.ok) {
      showError(result.error || "Не удалось выполнить запрос.");
      return;
    }
    if (clearMessage) message.classList.remove("error");
    return result;
  } catch {
    if (!signal?.aborted) updateConnection(false);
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
  renderRoute();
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
