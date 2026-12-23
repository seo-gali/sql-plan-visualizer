import { spawn } from "node:child_process";
import { closeSync, existsSync, mkdirSync, openSync, readFileSync } from "node:fs";
import { join, relative, resolve } from "node:path";
import { setTimeout as delay } from "node:timers/promises";
import { fileURLToPath, pathToFileURL } from "node:url";

const widths = [1366, 390];

function expect(condition, message) {
  if (!condition) throw new Error(message);
}

// This function runs inside the opened page with the page's original CSP.
export function inspectPage({ source, dbms, exerciseTabs }) {
  const check = (condition, message) => {
    if (!condition) throw new Error(message);
  };
  const visible = (node) => Boolean(node?.getClientRects().length);
  check(visible(document.querySelector("h1")), "page heading");
  check(document.documentElement.scrollWidth <= innerWidth, "page fits viewport");
  if (source !== undefined) {
    const language = document.querySelector("#language");
    language.value = "en";
    language.dispatchEvent(new Event("change", { bubbles: true }));
    check(document.querySelector("#sql-source")?.textContent === source, "SQL source preserved");
    const cards = [...document.querySelectorAll(".map-card")];
    check(cards.length > 1 && cards.every(visible), "table map shows joined tables");
    const edge = document.querySelector(".map-edge");
    check(visible(edge), "table map shows the JOIN");
    const picked = document.getElementById(edge.dataset.ends.split(" ")[0]);
    picked.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    check(picked.getAttribute("aria-pressed") === "true" && edge.classList.contains("on"), "table selection highlights its JOIN");
    const detail = document.querySelector("#map-panel > :not([hidden])");
    check(detail.textContent.includes("JOIN"), "table details name the JOIN");
    check(document.querySelector("#sql-source .token.picked"), "table selection marks the SQL source");
    document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    check(!document.querySelector(".map.quiet, .token.picked"), "Escape clears the table selection");
    check(visible(document.querySelector("#flow-title")), "SQL Flow visible");
    for (const fold of document.querySelectorAll("details.fold")) fold.open = true;
    check(visible(document.querySelector("#sql-source")), "SQL source opens");
    const operations = [...document.querySelectorAll(".flow-node strong")];
    check(operations.some((node) => node.textContent.trim() === "Join"), "JOIN shown in SQL Flow");
    const plan = document.querySelector("#plan-title");
    if (dbms) {
      const section = plan?.closest("section");
      check(visible(plan), "execution plan visible");
      const badges = [...section.querySelectorAll(".badges span")].map((node) => node.textContent);
      check(badges.includes(dbms) && badges.includes("ESTIMATED"), "expected database and mode");
      check(section.querySelector("details"), "execution plan tree present");
    } else {
      check(!plan, "static report has no plan");
    }
    language.value = "ko";
    language.dispatchEvent(new Event("change", { bubbles: true }));
    check(document.documentElement.lang === "ko", "language changes to Korean");
    return [];
  }
  if (exerciseTabs) {
    const tabs = [...document.querySelectorAll('[role="tab"]')];
    check(tabs.length > 1, "document tabs available");
    const assertTab = (tab) => {
      const id = tab.getAttribute("aria-controls");
      check(tab.getAttribute("aria-selected") === "true", "tab selected");
      check(visible(document.getElementById(id)), "tab panel visible");
    };
    for (const tab of tabs) {
      tab.click();
      assertTab(tab);
      check(location.hash === tab.hash, "tab address updated");
    }
    tabs.at(-1).dispatchEvent(new KeyboardEvent("keydown", { key: "Home", bubbles: true }));
    assertTab(tabs[0]);
    check(document.activeElement === tabs[0], "tab keyboard focus moved");
  }
  const local = [...document.querySelectorAll("a[href]")].map((link) => new URL(link.href));
  for (const link of local) {
    if (link.hash && link.pathname === location.pathname) {
      check(document.getElementById(decodeURIComponent(link.hash.slice(1))), "local anchor exists");
    }
  }
  return [...new Set(local.filter((link) => link.protocol === "file:").map((link) => link.href))];
}

async function until(read, message, timeout = 10000) {
  const end = Date.now() + timeout;
  while (Date.now() < end) {
    const value = await read();
    if (value) return value;
    await delay(50);
  }
  throw new Error(message);
}

async function openBrowser(out, scratch) {
  const names = [
    ["ProgramFiles", "Google/Chrome/Application/chrome.exe"],
    ["ProgramFiles(x86)", "Microsoft/Edge/Application/msedge.exe"],
    ["ProgramFiles", "Microsoft/Edge/Application/msedge.exe"],
  ];
  const exe = names.map(([env, name]) => join(process.env[env] || "C:/Program Files", name)).find(existsSync);
  expect(exe, "Installed Chrome or Edge not found");
  const profile = join(scratch, "chrome");
  mkdirSync(profile);
  const log = openSync(join(out, "chrome.log"), "w");
  const browser = spawn(exe, [
    "--headless", "--disable-gpu", "--disable-software-rasterizer",
    "--disable-background-networking", "--disable-component-update",
    "--disable-breakpad", "--no-first-run", "--no-default-browser-check",
    "--remote-debugging-port=0", "--remote-debugging-address=127.0.0.1",
    "--user-data-dir=" + profile, "about:blank",
  ], { stdio: ["ignore", "ignore", log], windowsHide: true });
  closeSync(log);
  let launchError;
  browser.on("error", (error) => { launchError = error; });
  const endpoint = join(profile, "DevToolsActivePort");
  let socket;
  try {
    const [port, path] = await until(() => {
      if (launchError || browser.exitCode !== null) throw new Error("Browser exited; see chrome.log");
      if (existsSync(endpoint)) {
        const lines = readFileSync(endpoint, "utf8").trim().split(/\r?\n/);
        if (/^\d+$/.test(lines[0]) && lines[1]?.startsWith("/devtools/browser/")) return lines;
      }
    }, "Browser did not start; see chrome.log");
    socket = new WebSocket("ws://127.0.0.1:" + port + path);
    await new Promise((resolve, reject) => {
      const timeout = setTimeout(() => reject(new Error("Browser connection timed out")), 3000);
      socket.addEventListener("open", () => { clearTimeout(timeout); resolve(); }, { once: true });
      socket.addEventListener("error", () => { clearTimeout(timeout); reject(new Error("Browser connection failed")); }, { once: true });
    });
  } catch (error) {
    socket?.close();
    browser.kill();
    throw error;
  }
  return { socket, browser };
}

async function main([out, scratch, target, sql, dbms]) {
  const { socket, browser } = await openBrowser(out, scratch);
  const pending = new Map();
  const errors = [];
  const requests = [];
  let id = 0;
  socket.addEventListener("message", (event) => {
    const reply = JSON.parse(event.data);
    if (reply.id) pending.get(reply.id)?.(reply);
    if (reply.method === "Runtime.exceptionThrown") errors.push(reply.params.exceptionDetails.text);
    if (reply.method === "Runtime.consoleAPICalled" && reply.params.type === "error") {
      errors.push("console.error");
    }
    if (reply.method === "Network.requestWillBeSent" && /^https?:/.test(reply.params.request.url)) {
      requests.push(reply.params.request.url);
    }
  });

  const send = (method, params = {}, sessionId) => new Promise((resolve, reject) => {
    const key = ++id;
    const timeout = setTimeout(() => {
      pending.delete(key);
      reject(new Error(method + " timed out"));
    }, 5000);
    pending.set(key, (reply) => {
      clearTimeout(timeout);
      pending.delete(key);
      if (reply.error) reject(new Error(method + ": " + reply.error.message));
      else resolve(reply.result);
    });
    socket.send(JSON.stringify({ id: key, method, params, sessionId }));
  });

  try {
    const { targetInfos } = await send("Target.getTargets");
    const page = targetInfos.find((target) => target.type === "page");
    expect(page, "browser page not available");
    const { sessionId } = await send("Target.attachToTarget", { targetId: page.targetId, flatten: true });
    const call = (method, params) => send(method, params, sessionId);
    const evaluate = async (expression) => {
      const response = await call("Runtime.evaluate", { expression, returnByValue: true });
      if (response.exceptionDetails) throw new Error(response.exceptionDetails.exception?.description || "Page check failed");
      return response.result.value;
    };
    await call("Page.enable");
    await call("Runtime.enable");
    await call("Network.enable");
    await call("Network.setBlockedURLs", { urls: ["http://*", "https://*"] });

    const pages = sql ? [target] : ["index.html", "usage.html", "security.html"].map((name) => join(target, name));
    const source = sql ? readFileSync(sql, "utf8").replace(/\r\n/g, "\n") : undefined;
    let checked = 0;
    const checkedLinks = new Set();
    for (const width of widths) {
      await call("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 1, mobile: false });
      for (const path of pages) {
        const url = pathToFileURL(resolve(path)).href;
        const navigation = await call("Page.navigate", { url });
        expect(!navigation.errorText, "Could not open " + path);
        await until(() => evaluate(
          "location.href === " + JSON.stringify(url) + " && document.readyState === 'complete'"
        ), "Page did not load: " + path);
        const options = { source, dbms, exerciseTabs: !sql && path === pages[0] };
        const links = await evaluate("(" + inspectPage.toString() + ")(" + JSON.stringify(options) + ")");
        for (const link of links) {
          const file = fileURLToPath(link);
          expect(!relative(target, file).startsWith(".."), "Link leaves published docs: " + link);
          expect(existsSync(file), "Missing local link: " + link);
          checkedLinks.add(file);
        }
        checked += 1;
      }
    }
    expect(errors.length === 0, "Page runtime errors: " + errors.join(", "));
    expect(requests.length === 0, "Unexpected network requests from offline pages");
    console.log(JSON.stringify({ pages: checked, widths, localLinks: checkedLinks.size, pageErrors: 0, externalRequests: 0 }));
  } finally {
    if (socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({ id: ++id, method: "Browser.close" }));
      await delay(300);
    }
    socket.close();
    if (browser.exitCode === null) browser.kill();
  }
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    await main(process.argv.slice(2));
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
}
