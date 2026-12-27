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
  const temporary = fs.mkdtempSync(path.join(os.tmpdir(), 'hw12-cart-ui-'));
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

    await until(() => evaluate('document.readyState === "complete" && !document.querySelector("#register").hidden'), 'registration form');
    console.log('Кейс 1: после регистрации и входа полная карточка книги показывает подписанное количество, активную кнопку и адаптивные размеры.');
    await evaluate('document.querySelector("#name").value="Лея"; document.querySelector("#password").value="old"; document.querySelector("#register").requestSubmit()');
    await until(() => evaluate('document.querySelector("#message").textContent.includes("создана")'), 'registration');
    await evaluate('document.querySelector("#switch-mode").dispatchEvent(new Event("click", {bubbles:true})); document.querySelector("#name").value="Лея"; document.querySelector("#password").value="old"; document.querySelector("#register").requestSubmit()');
    await until(() => evaluate('location.pathname === "/profile"'), 'profile');
    await evaluate('location.hash="#book/1"');
    await until(() => evaluate('!document.querySelector("#book-details").hidden && !document.querySelector("#add-book-to-cart").disabled'), 'available book card');
    assert.equal(await evaluate('JSON.stringify({label:document.querySelector("label[for=cart-quantity]").textContent, value:document.querySelector("#cart-quantity").value, status:document.querySelector("#book-cart-feedback").getAttribute("role"), reading:document.body.classList.contains("reading")})'), JSON.stringify({ label: 'Количество', value: '1', status: 'status', reading: true }));
    let sizing = await evaluate('JSON.stringify({form:document.querySelector("#add-to-cart").getBoundingClientRect().width, button:document.querySelector("#add-book-to-cart").getBoundingClientRect().width, input:document.querySelector("#cart-quantity").getBoundingClientRect().width})');
    sizing = JSON.parse(sizing);
    assert.ok(sizing.form <= 520 && sizing.button <= sizing.form && sizing.input <= 160);
    await call('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
    sizing = JSON.parse(await evaluate('JSON.stringify({form:document.querySelector("#add-to-cart").getBoundingClientRect().width, button:document.querySelector("#add-book-to-cart").getBoundingClientRect().width, viewport:document.documentElement.clientWidth})'));
    assert.ok(sizing.form <= sizing.viewport && sizing.button <= sizing.form);
    await call('Emulation.clearDeviceMetricsOverride');

    console.log('Кейс 2: некорректное количество не отправляется, а книга без предложения отключает форму.');
    await evaluate(`window.__fetchOriginal = window.fetch; window.__cartPosts = 0; window.fetch = (input, options) => {
      if (new URL(input, location.href).pathname === '/profile/cart/items' && options?.method === 'POST') window.__cartPosts++;
      return window.__fetchOriginal(input, options);
    }`);
    await evaluate('document.querySelector("#cart-quantity").value="9007199254740992"; document.querySelector("#add-to-cart").requestSubmit()');
    await until(() => evaluate('document.querySelector("#book-cart-feedback").textContent.includes("целое положительное")'), 'invalid quantity feedback');
    assert.equal(await evaluate('window.__cartPosts'), 0);
    await evaluate('location.hash="#book/2"');
    await until(() => evaluate('!document.querySelector("#book-details").hidden && document.querySelector("#book-id").textContent === "2"'), 'book without offer');
    assert.equal(await evaluate('document.querySelector("#add-book-to-cart").disabled && document.querySelector("#cart-quantity").disabled && document.querySelector("#cart-quantity").value === "1"'), true);
    await evaluate('window.fetch = window.__fetchOriginal; delete window.__fetchOriginal; delete window.__cartPosts');

    console.log('Кейс 3: форма отправляет только ID книги и количество с cookie; успешный ответ появляется рядом с кнопкой.');
    await evaluate('location.hash="#book/1"');
    await until(() => evaluate('!document.querySelector("#add-book-to-cart").disabled'), 'book offer');
    await evaluate(`window.__fetchOriginal = window.fetch; window.__cartRequest = null; window.fetch = (input, options) => {
      if (new URL(input, location.href).pathname === '/profile/cart/items' && options?.method === 'POST')
        window.__cartRequest = {body:JSON.parse(options.body), credentials:options.credentials};
      return window.__fetchOriginal(input, options);
    }`);
    await evaluate('document.querySelector("#cart-quantity").value="2"; document.querySelector("#add-to-cart").requestSubmit()');
    await until(() => evaluate('document.querySelector("#book-cart-feedback").textContent.includes("добавлена")'), 'cart success');
    assert.equal(await evaluate('JSON.stringify(window.__cartRequest)'), JSON.stringify({body:{book_id:1,quantity:2},credentials:'include'}));
    assert.equal(await evaluate('!document.querySelector("#add-book-to-cart").disabled && document.querySelector("#cart-quantity").value === "2"'), true);
    await evaluate('window.fetch = window.__fetchOriginal; delete window.__fetchOriginal; delete window.__cartRequest');

    console.log('Кейс 4: превышение остатка показывает ответ сервера рядом с формой и сохраняет введённое количество.');
    await evaluate('document.querySelector("#cart-quantity").value="4"; document.querySelector("#add-to-cart").requestSubmit()');
    await until(() => evaluate('document.querySelector("#book-cart-feedback").textContent.includes("недоступны")'), 'stock conflict');
    assert.equal(await evaluate('document.querySelector("#cart-quantity").value'), '4');

    console.log('Кейс 5: потеря связи с бэком сообщает об этом, оставляет количество и позволяет повторить запрос.');
    await evaluate(`window.__fetchOriginal = window.fetch; window.fetch = (input, options) => {
      if (new URL(input, location.href).pathname === '/profile/cart/items' && options?.method === 'POST')
        return Promise.reject(new TypeError('network offline'));
      return window.__fetchOriginal(input, options);
    }`);
    await evaluate('document.querySelector("#cart-quantity").value="1"; document.querySelector("#add-to-cart").requestSubmit()');
    await until(() => evaluate('document.querySelector("#connection").textContent.includes("Сервер недоступен")'), 'offline indicator');
    assert.equal(await evaluate('document.querySelector("#cart-quantity").value === "1" && !document.querySelector("#add-book-to-cart").disabled'), true);
    await evaluate('window.fetch = window.__fetchOriginal; delete window.__fetchOriginal');

    console.log('Кейс 6: поздний ответ старой карточки не меняет карточку следующей книги.');
    await evaluate(`window.__fetchOriginal = window.fetch; window.fetch = (input, options) => {
      if (new URL(input, location.href).pathname === '/profile/cart/items' && options?.method === 'POST')
        return new Promise(resolve => { window.__releaseCart = () => resolve(new Response('{"message":"Старый ответ"}', {status:200, headers:{'Content-Type':'application/json'}})); });
      return window.__fetchOriginal(input, options);
    }`);
    await evaluate('document.querySelector("#add-to-cart").requestSubmit()');
    await until(() => evaluate('typeof window.__releaseCart === "function"'), 'held cart response');
    await evaluate('location.hash="#book/2"');
    await until(() => evaluate('!document.querySelector("#book-details").hidden && document.querySelector("#book-id").textContent === "2"'), 'next book card');
    await evaluate('window.__releaseCart()');
    await delay(200);
    assert.equal(await evaluate('document.querySelector("#book-cart-feedback").textContent === "" && document.querySelector("#add-book-to-cart").disabled'), true);
    await evaluate('window.fetch = window.__fetchOriginal; delete window.__fetchOriginal; delete window.__releaseCart');
    console.log('PASS: все шесть браузерных кейсов выполнены.');
  } finally {
    socket?.close();
    await stop(browser);
    await stop(launcher);
    fs.rmSync(temporary, { recursive: true, force: true, maxRetries: 20, retryDelay: 100 });
  }
}

run().catch(error => { console.error(error); process.exitCode = 1; });
