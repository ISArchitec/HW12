const assert = require('node:assert/strict');
const fs = require('node:fs');
const net = require('node:net');
const os = require('node:os');
const path = require('node:path');
const { spawn } = require('node:child_process');
const WebSocket = require('ws');

const project = path.resolve(__dirname, '../..');
const browserPath = '/opt/yandex/browser/yandex_browser';
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));

async function freePort() {
  const server = net.createServer();
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const port = server.address().port;
  await new Promise(resolve => server.close(resolve));
  return port;
}

async function until(check, label) {
  for (let attempt = 0; attempt < 100; attempt++) {
    try {
      const value = await check();
      if (value) return value;
    } catch {}
    await delay(150);
  }
  throw new Error(`Timed out waiting for ${label}`);
}

async function stop(process) {
  if (!process || process.exitCode !== null) return;
  const exited = new Promise(resolve => process.once('exit', resolve));
  process.kill('SIGTERM');
  await Promise.race([exited, delay(3000)]);
  if (process.exitCode === null) {
    process.kill('SIGKILL');
    await exited;
  }
}

async function run() {
  const temporary = fs.mkdtempSync(path.join(os.tmpdir(), 'hw12-own-reviews-ui-'));
  const uiPort = await freePort();
  let apiPort = await freePort();
  while (apiPort === uiPort) apiPort = await freePort();
  const ui = `http://127.0.0.1:${uiPort}/`;
  const api = `http://127.0.0.1:${apiPort}`;
  const env = { ...process.env, UI_PORT: String(uiPort), API_PORT: String(apiPort), DB_PATH: path.join(temporary, 'test.sqlite3') };
  const launcher = spawn('./scripts/start.sh', [], { cwd: project, env, stdio: 'ignore' });
  let browser;
  let socket;
  try {
    await until(async () => (await fetch(ui)).ok, 'WebUI');
    await until(async () => (await fetch(api + '/health')).ok, 'WebService');
    const profile = path.join(temporary, 'browser');
    browser = spawn(browserPath, [
      '--headless=new', '--disable-gpu', '--no-first-run', '--disable-background-networking',
      '--no-default-browser-check', '--remote-debugging-port=0', '--user-data-dir=' + profile, ui,
    ], { stdio: 'ignore' });
    const port = await until(() => fs.readFileSync(path.join(profile, 'DevToolsActivePort'), 'utf8').split('\n')[0], 'browser debugger');
    const page = await until(async () => (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find(item => item.url === ui), 'WebUI tab');
    socket = new WebSocket(page.webSocketDebuggerUrl);
    await new Promise(resolve => socket.once('open', resolve));
    let nextId = 0;
    function call(method, params) {
      return new Promise(resolve => {
        const id = ++nextId;
        function receive(raw) {
          const response = JSON.parse(raw);
          if (response.id !== id) return;
          socket.off('message', receive);
          resolve(response);
        }
        socket.on('message', receive);
        socket.send(JSON.stringify({ id, method, params }));
      });
    }
    async function evaluate(expression) {
      const response = await call('Runtime.evaluate', { expression, returnByValue: true });
      if (response.result.exceptionDetails) throw new Error(response.result.exceptionDetails.text);
      return response.result.result.value;
    }
    async function click(selector) {
      await evaluate(`document.querySelector(${JSON.stringify(selector)}).click()`);
    }
    async function request(method, route, body, cookie) {
      const response = await fetch(api + route, {
        method, headers: { 'Content-Type': 'application/json', ...(cookie ? { Cookie: cookie } : {}) },
        body: JSON.stringify(body),
      });
      return response;
    }
    async function reopenBook() {
      await click('#back-to-results');
      await until(() => evaluate('document.querySelector("#reader").hidden && !document.querySelector("#book-search").hidden'), 'search results');
      await click('#book-options .book-card');
      await until(() => evaluate('!document.querySelector("#book-details").hidden && location.hash === "#book/1"'), 'book card');
    }

    await until(() => evaluate('document.readyState === "complete" && document.querySelector("#register")?.hidden === false'), 'visible registration form');
    console.log('Кейс 1: личный список нового пользователя пуст; чужой неопубликованный отзыв в нём не появляется.');
    await evaluate('document.querySelector("#name").value="Лея"; document.querySelector("#password").value="old"; document.querySelector("#register").requestSubmit()');
    await until(() => evaluate('document.body.innerText.includes("создана")'), 'registration');
    await click('#switch-mode');
    await evaluate('document.querySelector("#name").value="Лея"; document.querySelector("#password").value="old"; document.querySelector("#register").requestSubmit()');
    await until(() => evaluate('location.pathname === "/profile"'), 'profile');
    assert.equal((await request('POST', '/register', { name: 'Хан', password: 'old' })).status, 201);
    const login = await request('POST', '/login', { name: 'Хан', password: 'old' });
    assert.equal(login.status, 200);
    const cookie = login.headers.get('set-cookie').split(';', 1)[0];
    assert.equal((await request('POST', '/books/reviews', { id: 1, text: 'Чужой секрет', rating: 1 }, cookie)).status, 201);
    await click('#my-reviews');
    await until(() => evaluate('document.querySelector("#my-review-list").innerText.includes("У вас пока нет отзывов")'), 'empty personal list');
    assert.equal(await evaluate('document.querySelector("#my-review-list").innerText.includes("Чужой секрет")'), false);
    await click('#reviews-to-profile');
    await until(() => evaluate('!document.querySelector("#profile-actions").hidden'), 'profile actions');
    await click('#find-book');
    await evaluate('document.querySelector("#book-query").value="Война и мир"; document.querySelector("#book-search").requestSubmit()');
    await until(() => evaluate('document.querySelector("#book-options .book-card")?.getAttribute("href") === "#book/1"'), 'book result');
    await click('#book-options .book-card[href="#book/1"]');
    await until(() => evaluate('document.querySelector("#book-own-reviews").innerText.includes("Здесь пока нет неопубликованных отзывов")'), 'empty own book reviews');
    assert.equal(await evaluate('document.querySelector("#book-own-reviews").innerText.includes("Чужой секрет")'), false);

    console.log('Кейс 2: отклонённый отзыв виден в карточке, опубликованный не дублируется в личном блоке.');
    const mocked = { reviews: [
      { id: 9101, text: 'Отклонённый текст', rating: 2, moderation_status: 'Declined', book_description_id: 1 },
      { id: 9102, text: 'Опубликованный текст', rating: 5, moderation_status: 'Accepted', book_description_id: 1 },
    ] };
    await evaluate(`window.__originalFetch = window.fetch; window.fetch = (input, options) => {
      const url = new URL(input, location.href);
      if (url.pathname === '/profile/reviews' && url.searchParams.get('book_id') === '1') {
        return Promise.resolve(new Response(${JSON.stringify(JSON.stringify(mocked))}, {status: 200, headers: {'Content-Type': 'application/json'}}));
      }
      return window.__originalFetch(input, options);
    }`);
    await reopenBook();
    await until(() => evaluate('document.querySelector("#book-own-reviews").innerText.includes("Отклонённый текст")'), 'declined review');
    assert.equal(await evaluate('document.querySelector("#book-own-reviews").innerText.includes("Опубликованный текст")'), false);
    assert.equal(await evaluate('document.querySelectorAll("#book-own-reviews .delete-review").length'), 1);
    await evaluate('window.fetch = window.__originalFetch; delete window.__originalFetch');
    await reopenBook();
    await until(() => evaluate('document.querySelector("#book-own-reviews").innerText.includes("Здесь пока нет неопубликованных отзывов")'), 'live own reviews');

    console.log('Кейс 3: отправленный отзыв New появляется в карточке без перезагрузки страницы.');
    await evaluate('window.__profileTestMarker = true; document.querySelector("#review-text-input").value="Личный черновик"; document.querySelector("#review-rating-input").value="5"; document.querySelector("#review-form").requestSubmit()');
    await until(() => evaluate('document.querySelector("#book-own-reviews").innerText.includes("Личный черновик")'), 'new own review');
    assert.equal(await evaluate('document.querySelector("#book-own-reviews").innerText.includes("На модерации")'), true);
    assert.equal(await evaluate('window.__profileTestMarker === true'), true);

    console.log('Кейс 4: в профиле отзыв содержит ссылку на книгу; из карточки можно вернуться к личному списку.');
    await click('#back-to-results');
    await until(() => evaluate('document.querySelector("#reader").hidden && !document.querySelector("#book-search").hidden'), 'search results');
    await click('#back-to-profile');
    await until(() => evaluate('!document.querySelector("#profile-actions").hidden'), 'profile actions');
    await click('#my-reviews');
    await until(() => evaluate('document.querySelector("#my-review-list").innerText.includes("Личный черновик")'), 'profile review');
    assert.equal(await evaluate('document.querySelector("#my-review-list .review a")?.getAttribute("href") === "#book/1"'), true);
    await click('#my-review-list .review a[href="#book/1"]');
    await until(() => evaluate('location.hash === "#book/1" && !document.querySelector("#book-details").hidden'), 'book linked from profile');
    await click('#back-to-results');
    await until(() => evaluate('location.hash === "#my-reviews" && !document.querySelector("#personal-reviews").hidden'), 'return to personal reviews');
    assert.equal(await evaluate('document.querySelector("#my-review-list").innerText.includes("Личный черновик")'), true);

    console.log('Кейс 5: удаление из карточки убирает отзыв и обновляет список в профиле; чужой отзыв не показывается.');
    await click('#my-review-list .review a[href="#book/1"]');
    await until(() => evaluate('document.querySelector("#book-own-reviews").innerText.includes("Личный черновик")'), 'own review on book card');
    await click('#book-own-reviews .delete-review');
    await until(() => evaluate('document.querySelector("#book-own-reviews").innerText.includes("Здесь пока нет неопубликованных отзывов")'), 'deleted own review');
    assert.equal(await evaluate('document.querySelector("#book-own-reviews").innerText.includes("Чужой секрет")'), false);
    await click('#back-to-results');
    await until(() => evaluate('location.hash === "#my-reviews" && document.querySelector("#my-review-list").innerText.includes("У вас пока нет отзывов")'), 'refreshed personal list');
    assert.equal(await evaluate('document.querySelector("#my-review-list").innerText.includes("Личный черновик")'), false);
    console.log('PASS: все пять браузерных кейсов выполнены.');
  } finally {
    socket?.close();
    await stop(browser);
    await stop(launcher);
    fs.rmSync(temporary, { recursive: true, force: true, maxRetries: 20, retryDelay: 100 });
  }
}

run().catch(error => { console.error(error); process.exitCode = 1; });
