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
  const temporary = fs.mkdtempSync(path.join(os.tmpdir(), 'hw12-support-ui-'));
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
    async function activate(selector) {
      await evaluate(`document.querySelector(${JSON.stringify(selector)}).click()`);
    }

    await until(() => evaluate('document.readyState === "complete" && !document.querySelector("#register").hidden'), 'registration form');
    await evaluate('document.querySelector("#name").value="Лея"; document.querySelector("#password").value="old"; document.querySelector("#register").requestSubmit()');
    await until(() => evaluate('document.querySelector("#message").textContent.includes("создана")'), 'registration');
    await activate('#switch-mode');
    await evaluate('document.querySelector("#name").value="Лея"; document.querySelector("#password").value="old"; document.querySelector("#register").requestSubmit()');
    await until(() => evaluate('location.pathname === "/profile"'), 'profile');

    console.log('Кейс 1: профиль открывает пустой список обращений; пробельный текст не уходит на сервер.');
    await activate('#my-support-requests');
    await until(() => evaluate('document.querySelector("#support-request-items").textContent.includes("пока нет обращений")'), 'empty support history');
    assert.equal(await evaluate('location.hash'), '#support-requests');
    await evaluate(`window.__fetchOriginal = window.fetch; window.__supportPostCount = 0; window.fetch = (input, options) => {
      if (new URL(input, location.href).pathname === '/profile/support-requests' && options?.method === 'POST') window.__supportPostCount++;
      return window.__fetchOriginal(input, options);
    }`);
    await evaluate('document.querySelector("#support-request-text").value="  "; document.querySelector("#create-support-request").requestSubmit()');
    await until(() => evaluate('document.querySelector("#message").textContent.includes("Введите текст обращения")'), 'blank text warning');
    assert.equal(await evaluate('window.__supportPostCount'), 0);
    await evaluate('window.fetch = window.__fetchOriginal; delete window.__fetchOriginal; delete window.__supportPostCount');

    console.log('Кейс 2: Unicode-обращение сохраняется, сразу видно без ответа, а успешная отправка очищает форму.');
    const question = 'Ёжик\nнужна помощь';
    await evaluate(`document.querySelector('#support-request-text').value=${JSON.stringify('  ' + question + '  ')}; document.querySelector('#create-support-request').requestSubmit()`);
    await until(() => evaluate('document.querySelector("#support-request-items .review p")?.textContent.includes("Ёжик")'), 'created support request');
    assert.equal(await evaluate('document.querySelector("#support-request-items .review p").textContent'), question);
    assert.equal(await evaluate('document.querySelector("#support-request-items .support-answer").textContent'), 'Ответ пока не получен.');
    assert.equal(await evaluate('document.querySelector("#support-request-text").value'), '');
    assert.equal(await evaluate('getComputedStyle(document.querySelector("#support-request-items .review p")).whiteSpace'), 'pre-wrap');

    console.log('Кейс 3: полученный ответ отображается безопасным текстом; после возврата и повторного открытия видны сохранённые данные.');
    const answered = { support_requests: [{ id: 1, text: question, answer: 'Приедет завтра, Ёжик! <script>' }] };
    await evaluate(`window.__fetchOriginal = window.fetch; window.fetch = (input, options) => {
      if (new URL(input, location.href).pathname === '/profile/support-requests' && options?.method === 'GET')
        return Promise.resolve(new Response(${JSON.stringify(JSON.stringify(answered))}, {status: 200, headers: {'Content-Type': 'application/json'}}));
      return window.__fetchOriginal(input, options);
    }`);
    await activate('#support-requests-to-profile');
    await until(() => evaluate('!document.querySelector("#profile-actions").hidden'), 'profile actions');
    await activate('#my-support-requests');
    await until(() => evaluate('document.querySelector("#support-request-items .support-answer")?.textContent.includes("Приедет завтра")'), 'answered request');
    assert.equal(await evaluate('document.querySelector("#support-request-items .support-answer").textContent'), 'Ответ поддержки: Приедет завтра, Ёжик! <script>');
    assert.equal(await evaluate('document.querySelector("#support-request-items script")'), null);
    await evaluate('window.fetch = window.__fetchOriginal; delete window.__fetchOriginal');
    await evaluate('window.dispatchEvent(new KeyboardEvent("keydown", {key: "Escape"}))');
    await until(() => evaluate('!document.querySelector("#profile-actions").hidden'), 'profile after Escape');
    await activate('#my-support-requests');
    await until(() => evaluate('document.querySelector("#support-request-items .review p")?.textContent.includes("Ёжик")'), 'persisted support request');
    assert.equal(await evaluate('document.querySelector("#support-request-items .support-answer").textContent'), 'Ответ пока не получен.');

    console.log('Кейс 4: ошибка сервера и потеря связи сохраняют черновик и показывают причину пользователю.');
    await evaluate(`window.__fetchOriginal = window.fetch; window.fetch = (input, options) => {
      if (new URL(input, location.href).pathname === '/profile/support-requests' && options?.method === 'POST')
        return Promise.resolve(new Response('{"error":"Сервис временно недоступен"}', {status: 503, headers: {'Content-Type': 'application/json'}}));
      return window.__fetchOriginal(input, options);
    }`);
    await evaluate('document.querySelector("#support-request-text").value="Черновик"; document.querySelector("#create-support-request").requestSubmit()');
    await until(() => evaluate('document.querySelector("#message").textContent.includes("временно недоступен")'), 'server error');
    assert.equal(await evaluate('document.querySelector("#support-request-text").value'), 'Черновик');
    await evaluate(`window.fetch = (input, options) => {
      if (new URL(input, location.href).pathname === '/profile/support-requests' && options?.method === 'POST')
        return Promise.reject(new TypeError('network offline'));
      return window.__fetchOriginal(input, options);
    }`);
    await evaluate('document.querySelector("#create-support-request").requestSubmit()');
    await until(() => evaluate('document.querySelector("#connection").textContent.includes("Сервер недоступен")'), 'offline indicator');
    assert.equal(await evaluate('document.querySelector("#support-request-text").value'), 'Черновик');
    await evaluate('window.fetch = window.__fetchOriginal; delete window.__fetchOriginal');

    console.log('Кейс 5: поздний ответ старого GET не стирает список после новой отправки.');
    await activate('#support-requests-to-profile');
    await until(() => evaluate('!document.querySelector("#profile-actions").hidden'), 'profile before race');
    await evaluate(`window.__fetchOriginal = window.fetch; window.__holdGet = true; window.fetch = (input, options) => {
      if (new URL(input, location.href).pathname === '/profile/support-requests' && options?.method === 'GET' && window.__holdGet) {
        window.__holdGet = false;
        return new Promise(resolve => {
          window.__releaseGet = () => resolve(new Response('{"support_requests":[]}', {status: 200, headers: {'Content-Type': 'application/json'}}));
        });
      }
      return window.__fetchOriginal(input, options);
    }`);
    await activate('#my-support-requests');
    await until(() => evaluate('typeof window.__releaseGet === "function"'), 'held old GET');
    await evaluate('document.querySelector("#support-request-text").value="Новый вопрос"; document.querySelector("#create-support-request").requestSubmit()');
    await until(() => evaluate('document.querySelector("#support-request-items").textContent.includes("Новый вопрос")'), 'fresh list');
    await evaluate('window.__releaseGet()');
    await delay(200);
    assert.equal(await evaluate('document.querySelector("#support-request-items").textContent.includes("Новый вопрос")'), true);
    assert.equal(await evaluate('document.querySelector("#message").classList.contains("error")'), false);
    await evaluate('window.fetch = window.__fetchOriginal; delete window.__fetchOriginal; delete window.__releaseGet; delete window.__holdGet');
    console.log('PASS: все пять браузерных кейсов выполнены.');
  } finally {
    socket?.close();
    await stop(browser);
    await stop(launcher);
    fs.rmSync(temporary, { recursive: true, force: true, maxRetries: 20, retryDelay: 100 });
  }
}

run().catch(error => { console.error(error); process.exitCode = 1; });
