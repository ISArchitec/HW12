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
  const temporary = fs.mkdtempSync(path.join(os.tmpdir(), 'hw12-wish-lists-ui-'));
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

    await until(() => evaluate('document.readyState === "complete" && !document.querySelector("#register").hidden'), 'registration form');
    console.log('Кейс 1: новый пользователь видит пустые списки; пробельное имя показывает ошибку и не создаёт список.');
    await evaluate('document.querySelector("#name").value="Лея"; document.querySelector("#password").value="old"; document.querySelector("#register").requestSubmit()');
    await until(() => evaluate('document.querySelector("#message").textContent.includes("создана")'), 'registration');
    await click('#switch-mode');
    await evaluate('document.querySelector("#name").value="Лея"; document.querySelector("#password").value="old"; document.querySelector("#register").requestSubmit()');
    await until(() => evaluate('location.pathname === "/profile"'), 'profile');
    await click('#my-wish-lists');
    await until(() => evaluate('document.querySelector("#wish-list-items").textContent.includes("пока нет списков")'), 'empty wish lists');
    assert.equal(await evaluate('location.hash'), '#wish-lists');
    await evaluate('document.querySelector("#wish-list-name").value="   "; document.querySelector("#create-wish-list").requestSubmit()');
    await until(() => evaluate('document.querySelector("#message").textContent.includes("Введите название")'), 'blank name error');
    assert.equal(await evaluate('document.querySelector("#wish-list-items").textContent.includes("пока нет списков")'), true);

    console.log('Кейс 2: создание сохраняет точное Unicode-имя с пробелами; повторное имя показывает конфликт и не дублирует список.');
    await evaluate('document.querySelector("#wish-list-name").value=" Позже ✨ "; document.querySelector("#create-wish-list").requestSubmit()');
    await until(() => evaluate('document.querySelector("#wish-list-items h3")?.textContent === " Позже ✨ "'), 'created wish list');
    assert.equal(await evaluate('document.querySelector("#wish-list-items .review p")?.textContent'), 'В этом списке пока нет книг.');
    await evaluate('document.querySelector("#wish-list-name").value=" Позже ✨ "; document.querySelector("#create-wish-list").requestSubmit()');
    await until(() => evaluate('document.querySelector("#message").textContent.includes("имя уже занято")'), 'duplicate name error');
    assert.equal(await evaluate('document.querySelectorAll("#wish-list-items .review").length'), 1);

    console.log('Кейс 3: ссылка из карточки ведёт к спискам, возврат открывает ту же карточку; книга добавляется в выбранный список и повторно не предлагается.');
    await click('#wish-lists-to-profile');
    await until(() => evaluate('!document.querySelector("#profile-actions").hidden'), 'profile actions');
    await click('#find-book');
    await evaluate('document.querySelector("#book-query").value="Война и мир"; document.querySelector("#book-search").requestSubmit()');
    await until(() => evaluate('document.querySelector("#book-options .book-card")?.getAttribute("href") === "#book/1"'), 'book result');
    await click('#book-options .book-card[href="#book/1"]');
    await until(() => evaluate('!document.querySelector("#book-wish-list").disabled'), 'available wish list in book card');
    assert.equal(await evaluate('document.querySelector("#book-wish-list").value'), ' Позже ✨ ');
    await click('#manage-wish-lists');
    await until(() => evaluate('location.hash === "#wish-lists" && !document.querySelector("#wish-lists").hidden'), 'lists from book card');
    await click('#wish-lists-to-profile');
    await until(() => evaluate('location.hash === "#book/1" && !document.querySelector("#book-details").hidden'), 'return to book card');
    await until(() => evaluate('!document.querySelector("#add-book-to-wish-list").disabled'), 'add action');
    await evaluate('document.querySelector("#add-to-wish-list").requestSubmit()');
    await until(() => evaluate('document.querySelector("#book-wish-list-feedback").textContent.includes("добавлена")'), 'book added');
    assert.equal(await evaluate('document.querySelector("#book-wish-list").disabled && document.querySelector("#book-wish-list-feedback").textContent.includes("добавлена")'), true);

    console.log('Кейс 4: список показывает книгу с миниобложкой и точной ссылкой; возврат из карточки снова показывает список.');
    await click('#manage-wish-lists');
    await until(() => evaluate('document.querySelector("#wish-list-items .book-card")?.getAttribute("href") === "#book/1"'), 'book link in wish list');
    await evaluate('document.querySelector("#wish-list-items .book-card .cover").scrollIntoView()');
    await until(() => evaluate('document.querySelector("#wish-list-items .book-card .cover img")?.complete && document.querySelector("#wish-list-items .book-card .cover img")?.naturalWidth > 0'), 'loaded miniature cover');
    assert.equal(await evaluate('document.querySelector("#wish-list-items .book-card .cover img").src.startsWith("data:image/")'), true);
    await click('#wish-list-items .book-card');
    await until(() => evaluate('location.hash === "#book/1" && !document.querySelector("#book-details").hidden'), 'book from wish list');
    await click('#back-to-results');
    await until(() => evaluate('location.hash === "#wish-lists" && !document.querySelector("#wish-lists").hidden'), 'return to wish list');
    assert.equal(await evaluate('document.querySelector("#wish-list-items h3")?.textContent'), ' Позже ✨ ');

    console.log('Кейс 5: удаление книги оставляет пустой список; удаление списка возвращает пустое состояние и сохраняется после повторного открытия.');
    await click('#wish-list-items button[aria-label^="Убрать книгу"]');
    await until(() => evaluate('document.querySelector("#wish-list-items .review p")?.textContent === "В этом списке пока нет книг."'), 'book removed');
    assert.equal(await evaluate('document.querySelector("#wish-list-items .book-card")'), null);
    await click('#wish-list-items button[aria-label^="Удалить список"]');
    await until(() => evaluate('document.querySelector("#wish-list-items").textContent.includes("пока нет списков")'), 'list deleted');
    await click('#wish-lists-to-profile');
    await click('#my-wish-lists');
    await until(() => evaluate('document.querySelector("#wish-list-items").textContent.includes("пока нет списков")'), 'empty list after reopen');
    assert.equal(await evaluate('document.querySelectorAll("#wish-list-items .review").length'), 0);

    console.log('Кейс 6: если серверная загрузка после успешного добавления отказывает, интерфейс показывает ошибку и блокирует устаревший выбор списка.');
    await evaluate('document.querySelector("#wish-list-name").value="Вторая попытка"; document.querySelector("#create-wish-list").requestSubmit()');
    await until(() => evaluate('document.querySelector("#wish-list-items h3")?.textContent === "Вторая попытка"'), 'second list');
    await click('#wish-lists-to-profile');
    await click('#find-book');
    await evaluate('document.querySelector("#book-query").value="Война и мир"; document.querySelector("#book-search").requestSubmit()');
    await until(() => evaluate('document.querySelector("#book-options .book-card")?.getAttribute("href") === "#book/1"'), 'book result again');
    await click('#book-options .book-card[href="#book/1"]');
    await until(() => evaluate('!document.querySelector("#add-book-to-wish-list").disabled'), 'second add action');
    await evaluate(`window.__fetchOriginal = window.fetch; window.__failNextListGet = false; window.fetch = async (input, options) => {
      const url = new URL(input, location.href);
      if (url.pathname === '/profile/wish-lists' && options?.method === 'POST') window.__failNextListGet = true;
      else if (url.pathname === '/profile/wish-lists' && options?.method === 'GET' && window.__failNextListGet) {
        window.__failNextListGet = false;
        return new Response('{"error":"Сбой обновления"}', {status: 503, headers: {'Content-Type': 'application/json'}});
      }
      return window.__fetchOriginal(input, options);
    }`);
    await evaluate('document.querySelector("#add-to-wish-list").requestSubmit()');
    await until(() => evaluate('document.querySelector("#book-wish-list-feedback").textContent.includes("Не удалось загрузить")'), 'refresh error');
    assert.equal(await evaluate('document.querySelector("#book-wish-list").disabled && document.querySelector("#add-book-to-wish-list").disabled'), true);
    await evaluate('window.fetch = window.__fetchOriginal; delete window.__fetchOriginal; delete window.__failNextListGet');
    await click('#manage-wish-lists');
    await until(() => evaluate('document.querySelector("#wish-list-items .book-card")?.getAttribute("href") === "#book/1"'), 'persisted book after refresh error');
    assert.equal(await evaluate('document.querySelector("#wish-list-items h3")?.textContent'), 'Вторая попытка');
    console.log('PASS: все шесть браузерных кейсов выполнены.');
  } finally {
    socket?.close();
    await stop(browser);
    await stop(launcher);
    fs.rmSync(temporary, { recursive: true, force: true, maxRetries: 20, retryDelay: 100 });
  }
}

run().catch(error => { console.error(error); process.exitCode = 1; });
