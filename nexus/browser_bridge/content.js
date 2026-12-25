(() => {
  const BRIDGE = "http://127.0.0.1:8765";
  const BRIDGE_VERSION = "0.9.23.0";
  const DELIVERY_STATES = Object.freeze({
    NOT_ATTEMPTED: "NOT_ATTEMPTED",
    SUBMIT_ATTEMPTED: "SUBMIT_ATTEMPTED",
    DELIVERY_CONFIRMED: "DELIVERY_CONFIRMED",
    DELIVERY_UNCERTAIN: "DELIVERY_UNCERTAIN",
  });
  let currentMissionId = null;
  let busy = false;
  let livePreviewEnabled = false;

  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  async function apiJson(path, options = {}) {
    const url = `${BRIDGE}${path}`;
    if (typeof chrome !== "undefined" && chrome.runtime && chrome.runtime.sendMessage) {
      const resp = await new Promise((resolve) => {
        const timer = setTimeout(() => resolve({ ok: false, error: "NEXUS bridge timeout" }), (path.startsWith("/api/autopilot/poll?") || path.startsWith("/api/brain/stop_") || path.startsWith("/api/chat/rotation_") || path==="/api/chat/rotate_new") ? 10000 : 145000);
        chrome.runtime.sendMessage({ type: "NEXUS_FETCH", url, options }, (r) => {
          clearTimeout(timer);
          if (chrome.runtime.lastError) {
            resolve({ ok: false, error: chrome.runtime.lastError.message });
          } else {
            resolve(r || { ok: false, error: "No response from background" });
          }
        });
      });
      if (!resp.text && resp.error) throw new Error(resp.error);
      return JSON.parse(resp.text || "{}");
    }
    const r = await fetch(url, options);
    return await r.json();
  }

  const LEGACY_MSG_SELECTOR = '[data-message-author-role="user"], [data-message-author-role="assistant"]';
  const MODERN_MSG_SELECTOR = '[data-chatgpt-search-unit-key], [data-accepted-prompt-id], [data-chatgpt-assistant-response], [data-final-response], [data-response-body]';
  const ANY_MSG_CONTAINER_SELECTOR = '[data-message-author-role], [data-chatgpt-search-unit-key], [data-accepted-prompt-id], [data-chatgpt-assistant-response], [data-final-response], .message-body[data-message-id], [data-dot-selectable-message="true"]';

  function isDotPage() {
    return typeof location !== "undefined" && /^\/dots\//.test(location?.pathname || "");
  }

  function messageRole(node) {
    if (!node || typeof node.getAttribute !== "function") return "";
    const legacy = node.getAttribute("data-message-author-role");
    if (legacy === "user" || legacy === "assistant") return legacy;
    const unitKey = (node.getAttribute("data-chatgpt-search-unit-key") || node.getAttribute("data-content-search-unit-key") || "").trim();
    if (unitKey.endsWith(":user")) return "user";
    if (unitKey.endsWith(":assistant")) return "assistant";
    if (node.getAttribute("data-accepted-prompt-id")) return "user";
    if (isDotPage() && node.classList?.contains?.("message-body") && node.getAttribute("data-message-id")) {
      const descId = (node.getAttribute("aria-describedby") || "").trim();
      const descEl = descId && typeof document?.getElementById === "function" ? document.getElementById(descId) : null;
      const sender = (descEl?.innerText || descEl?.textContent || "").trim().toLowerCase();
      if (/^(?:tu|you)\b/.test(sender)) return "user";
      if (node.querySelector?.('[data-markdown-text-style="user-message"]')) return "user";
      if (node.querySelector?.('[data-markdown-text-style="assistant-message"]')) return "assistant";
      if (sender) return "assistant";
      if (node.querySelector?.('[data-dot-selectable-message="true"], [data-content-search-unit-key]')) return "user";
    }
    if (
      node.getAttribute("data-chatgpt-assistant-response") !== null ||
      node.getAttribute("data-final-response") !== null ||
      node.getAttribute("data-response-body") ||
      node.getAttribute("data-markdown-text-style") === "assistant-message"
    ) {
      return "assistant";
    }
    return "";
  }

  function collapseNestedMessages(nodes) {
    const filtered = [];
    for (const node of nodes) {
      const role = messageRole(node);
      if (!role) continue;
      if (node.closest?.('nav, aside, [role="complementary"], [role="navigation"], [role="dialog"], dialog, [data-testid*="sidebar"], [data-testid*="drawer"], #nexus-v09-bar')) continue;
      const nestedInSameRole = filtered.some((prev) =>
        prev !== node && messageRole(prev) === role && typeof prev.contains === "function" && prev.contains(node)
      );
      if (!nestedInSameRole) filtered.push(node);
    }
    return filtered;
  }

  function dotConversationScope(selector) {
    if (typeof document === "undefined") return null;
    const composer = typeof findComposer === "function" ? findComposer() : null;
    let cur = composer?.parentElement || null;
    while (cur && cur !== document.body && cur !== document.documentElement) {
      if (typeof cur.querySelector === "function" && cur.querySelector(selector)) {
        return cur;
      }
      cur = cur.parentElement || null;
    }
    const main = typeof document.querySelector === "function" ? document.querySelector("main") : null;
    if (main && typeof main.querySelector === "function" && main.querySelector(selector)) {
      return main;
    }
    return document;
  }

  function allMessages() {
    const legacy = [...document.querySelectorAll(LEGACY_MSG_SELECTOR)];
    if (legacy.length) return legacy;
    if (isDotPage()) {
      const dotSel = '.message-body[data-message-id]';
      const scope = dotConversationScope(dotSel) || document;
      const dotMsgs = [...(scope.querySelectorAll?.(dotSel) || [])];
      if (dotMsgs.length) return collapseNestedMessages(dotMsgs);
    }
    const modern = [...document.querySelectorAll(MODERN_MSG_SELECTOR)];
    return collapseNestedMessages(modern);
  }

  function allUserMessages() {
    const legacy = [...document.querySelectorAll('[data-message-author-role="user"]')].filter((n) => messageRole(n) === "user");
    if (legacy.length) return legacy;
    return allMessages().filter((n) => messageRole(n) === "user");
  }

  function messageId(node) {
    if (!node || typeof node.getAttribute !== "function") return "";
    const direct =
      node.getAttribute("data-message-id") ||
      node.getAttribute("data-response-body") ||
      node.getAttribute("data-dil-message-id") ||
      node.getAttribute("data-accepted-prompt-id");
    if (direct) return direct;
    const innerBody = node.querySelector?.("[data-response-body]");
    const innerBodyId = innerBody?.getAttribute?.("data-response-body");
    if (innerBodyId) return innerBodyId;
    const innerDil = node.querySelector?.("[data-dil-message-id]");
    const innerDilId = innerDil?.getAttribute?.("data-dil-message-id");
    if (innerDilId) return innerDilId;
    const searchIds = (node.getAttribute("data-chatgpt-search-message-ids") || "").trim();
    if (searchIds) return searchIds.split(/\s+/)[0] || "";
    return node.getAttribute("data-chatgpt-search-unit-key") || "";
  }

  function looksLikePartialJson(text) {
    const s = String(text || "").trim();
    if (!s) return false;
    if (((s.match(/```/g) || []).length % 2) === 1) return true;
    if (/^\s*[\}\]]/.test(s) || /^\s*"[A-Za-z0-9_.-]{1,48}"\s*:/.test(s)) return true;
    // Only treat fenced blocks explicitly tagged `json` or untagged fences starting with JSON syntax as JSON.
    // Never parse ```python, ```diff, ```bash, ```text, etc. as JSON.
    const blocks = [...s.matchAll(/```(json)?[ \t]*\r?\n([\s\S]*?)```/gi)]
      .filter((m) => Boolean(m[1]) || /^\s*[\{\}\[\]"]/.test(m[2]))
      .map((m) => m[2]);
    const hasJsonSignal = (
      blocks.length > 0 ||
      /(?:^|\n)\s*\{/.test(s) ||
      /"(?:missions|pending_missions|status|reasoning|mission_dispositions|report_dispositions|operational_directives)"\s*:/.test(s)
    );
    if (!hasJsonSignal) return false;
    const targets = blocks.length ? blocks : [s];
    for (const raw of targets) {
      const t = String(raw || "").trim();
      if (!t) continue;
      if (/^\s*[\}\]]/.test(t) || /^\s*"[A-Za-z0-9_.-]{1,48}"\s*:/.test(t)) return true;
      let curly = 0, square = 0, inStr = false, esc = false, started = false;
      for (let i = 0; i < t.length; i++) {
        const ch = t[i];
        if (inStr) {
          if (esc) { esc = false; continue; }
          if (ch === "\\") { esc = true; continue; }
          if (ch === '"') inStr = false;
          continue;
        }
        if (ch === '"') { inStr = true; continue; }
        if (ch === "{") { curly++; started = true; }
        else if (ch === "}") { curly--; if (curly < 0) return true; }
        else if (ch === "[") { square++; started = true; }
        else if (ch === "]") { square--; if (square < 0) return true; }
      }
      if (inStr || curly !== 0 || square !== 0) return true;
      if (!started && /"(?:missions|pending_missions|status|reasoning)"\s*:/.test(t)) return true;
    }
    return false;
  }

  function readNodeText(el) {
    if (!el) return "";
    const clean = (s) => String(s || "").replace(/\u00a0/g, " ").replace(/[\u200b\ufeff]/g, "").trim();
    const inner = clean(el.innerText);
    const raw = clean(el.textContent);
    if (inner && looksLikePartialJson(inner) && raw && !looksLikePartialJson(raw)) return raw;
    return inner || raw;
  }

  function dedupeExactDouble(text) {
    const s = String(text || "").trim();
    if (s.length < 34) return s;
    const mid = Math.floor(s.length / 2);
    const searchFrom = Math.max(0, mid - 8);
    const searchTo = Math.min(s.length, mid + 8);
    let idx = s.indexOf("\n\n", searchFrom);
    while (idx !== -1 && idx <= searchTo) {
      const left = s.slice(0, idx).trim();
      const right = s.slice(idx).trim();
      if (left.length >= 16 && left === right) return left;
      idx = s.indexOf("\n\n", idx + 2);
    }
    return s;
  }

  function stripBareJsonCodeChrome(text) {
    const s = String(text || "").trim();
    const m = s.match(/^json\s*(?:\r?\n|\s+)(?:(?:copy(?:\s+code)?|copiaz[ăa](?:\s+codul)?)\s*(?:\r?\n|\s+))?(\{[\s\S]*\})$/i);
    if (m && m[1] && !looksLikePartialJson(m[1])) return m[1].trim();
    return s;
  }

  function extractMessageText(node) {
    if (!node) return "";
    const role = messageRole(node);
    if (role === "user") {
      const body = node.querySelector?.('[data-dot-selectable-message="true"]') || node.querySelector?.(".whitespace-pre-wrap") || node.querySelector?.("[data-content-search-unit-key]") || node;
      return readNodeText(body);
    }
    const stripPrefix = (t) => String(t || "").replace(/^(?:ChatGPT\s+(?:a spus|said)\s*:\s*)/i, "").trim();
    const finalizeAssistant = (t) => {
      const deduped = dedupeExactDouble(stripPrefix(t));
      return isDotPage() ? stripBareJsonCodeChrome(deduped) : deduped;
    };
    const fullRaw = finalizeAssistant(readNodeText(node));
    const pickParts = (list) => {
      if (!list.length) return "";
      const top = [];
      for (const el of list) {
        if (top.some((prev) => prev !== el && typeof prev.contains === "function" && prev.contains(el))) continue;
        top.push(el);
      }
      const rawParts = top.map((x) => readNodeText(x)).filter(Boolean);
      if (!rawParts.length) return "";
      const parts = [];
      for (const p of rawParts) {
        if (parts.length && parts[parts.length - 1] === p) continue;
        parts.push(p);
      }
      if (parts.length >= 2 && parts.length % 2 === 0) {
        const half = parts.length / 2;
        if (parts.slice(0, half).every((p, i) => p === parts[i + half])) parts.length = half;
      }
      const joined = finalizeAssistant(parts.join("\n\n"));
      if (!joined) return "";
      if (looksLikePartialJson(joined) && fullRaw && !looksLikePartialJson(fullRaw) && fullRaw.length > joined.length) {
        return fullRaw;
      }
      return joined;
    };
    if (role === "assistant") {
      const bodies = [...(node.querySelectorAll?.("[data-response-body]") || [])].filter(visible);
      const fromBodies = pickParts(bodies);
      if (fromBodies) return fromBodies;
      const contents = [...(node.querySelectorAll?.('[data-markdown-copy="contents"]') || [])].filter(visible);
      const fromContents = pickParts(contents);
      if (fromContents) return fromContents;
      if (isDotPage()) {
        const dotCodes = [...(node.querySelectorAll?.('pre code, .cm-content') || [])].filter(visible);
        const dotJsonCode = dotCodes.map(readNodeText).find((t) => t.startsWith("{") && t.endsWith("}") && !looksLikePartialJson(t));
        const dotMd = [...(node.querySelectorAll?.('[data-markdown-text-style="assistant-message"]') || [])].filter(visible);
        const fromDotMd = pickParts(dotMd);
        if (fromDotMd && (!dotJsonCode || fromDotMd.includes("{"))) return fromDotMd;
        if (dotJsonCode) return dotJsonCode;
        const dotSel = [...(node.querySelectorAll?.('[data-dot-selectable-message="true"]') || [])].filter(visible);
        const fromDotSel = pickParts(dotSel);
        if (fromDotSel) return fromDotSel;
      }
    }
    const raw = (node.innerText || node.textContent || "").trim();
    const cleaned = role === "assistant" ? finalizeAssistant(raw) : raw;
    if (role === "assistant" && looksLikePartialJson(cleaned) && fullRaw && !looksLikePartialJson(fullRaw)) {
      return fullRaw;
    }
    return cleaned;
  }

  // Never capture the whole page, a user prompt, or an earlier assistant turn.
  function latestAssistant() {
    const nodes = allMessages().filter(visible);
    const last = nodes.at(-1);
    if (messageRole(last) === "assistant") return last;
    const markedTurns = [...document.querySelectorAll('main [data-testid^="conversation-turn"]')].filter(visible);
    const turns = markedTurns.length ? markedTurns : [...document.querySelectorAll('main article')].filter(visible);
    if (turns.length) {
      const turn = turns.at(-1);
      const assistant = [...turn.querySelectorAll(
        '.agent-turn, [data-testid*="assistant-turn"], [data-testid*="assistant-message"], [data-chatgpt-assistant-response]'
      )].filter(visible).at(-1);
      const actionSelector = `${COPY_SELECTOR}, ${FEEDBACK_SELECTOR}`;
      const hasAssistantActions = [...turn.querySelectorAll(actionSelector)].some((button) =>
        visible(button) &&
        !button.closest('pre, code, [data-testid*="code"], [class*="code-block"], #nexus-v09-bar') &&
        !(button.closest('[data-markdown-copy="contents"]') && !button.closest('[data-markdown-copy="exclude"]'))
      );
      const candidate = assistant || (hasAssistantActions ? turn : null);
      if (!candidate) return null;
      if (last && (
        typeof last.compareDocumentPosition !== "function" ||
        !(last.compareDocumentPosition(candidate) & 4)
      )) return null;
      return candidate;
    }
    const candidate = [...document.querySelectorAll(
      'main .agent-turn, main [data-testid*="assistant-turn"], main [data-testid*="assistant-message"], main [data-chatgpt-assistant-response]'
    )].filter(visible).at(-1);
    if (last && (
      !candidate ||
      typeof last.compareDocumentPosition !== "function" ||
      !(last.compareDocumentPosition(candidate) & 4)
    )) return null;
    return candidate || null;
  }

  function lastAssistantText() {
    return extractMessageText(latestAssistant());
  }

  function lastAssistantMsgId() {
    return messageId(latestAssistant());
  }

  function visible(node) {
    if (!node || node.hidden || node.getAttribute?.("aria-hidden") === "true") return false;
    const st = typeof getComputedStyle === "function" ? getComputedStyle(node) : null;
    if (st && (st.display === "none" || st.visibility === "hidden")) return false;
    if (st && st.display === "contents") {
      return Boolean((node.innerText || node.textContent || "").trim() || (node.childElementCount || 0) > 0);
    }
    if (node.getClientRects && !node.getClientRects().length) return false;
    return true;
  }

  function enabled(node) {
    return visible(node) && !node.disabled && node.getAttribute?.("aria-disabled") !== "true";
  }

  // A generic new-chat action is not evidence of a conversation limit.
  // Never infer a limit from a draft, message content or the project landing page.
  function isConversationLimitReached() {
    if (!/\/c\/[A-Za-z0-9_-]+(?:\/|$)/.test(location.pathname)) return false;
    const notices = [...document.querySelectorAll('[role="alert"], [role="status"], [data-testid*="error"]')];
    // Some project views render a plain banner next to the new-chat button.
    // Read that banner only. Never click the generic button (it can leave the project).
    for (const button of document.querySelectorAll('button, [role="button"], a[href]')) {
      if (!/^(?:începe un chat nou|start a new chat)$/i.test((button.textContent || button.innerText || "").trim()) || !visible(button)) continue;
      let parent = button.parentElement;
      for (let depth=0; parent && depth<3; depth++,parent=parent.parentElement) {
        if ((parent.innerText || "").length > 500) break;
        notices.push(parent);
      }
    }
    for (const node of notices) {
      if (!visible(node) || node.closest(`${ANY_MSG_CONTAINER_SELECTOR}, #nexus-v09-bar, [contenteditable="true"], [role="textbox"]`)) continue;
      if (node.querySelector?.('[contenteditable="true"], [role="textbox"], textarea, ' + ANY_MSG_CONTAINER_SELECTOR)) continue;
      const t = node.innerText || node.textContent || "";
      if (/(?:Ai atins lungimea maxim[ăa] permis[ăa] pentru aceast[ăa] conversa[țt]ie|(?:you(?:'ve|’ve| have) reached (?:the )?)?maximum length for this conversation)/i.test(normalizePrompt(t))) return true;
    }
    return false;
  }

  // Legacy session records and ordinary project tabs have no current permit.
  function rotationHold(raw, pathname, now = Date.now()) {
    if (raw !== null) {
      let pending;
      try { pending = JSON.parse(raw); } catch (_) {
        return {code: "ROTATION_RECORD_INVALID", message: "Continuitate: înregistrare invalidă · verificare manuală"};
      }
      if (!pending || !pending.role || !pending.old_url || !Number.isFinite(Number(pending.ts))) {
        return {code: "ROTATION_RECORD_INVALID", message: "Continuitate: înregistrare incompletă · verificare manuală"};
      }
      const expired = now - Number(pending.ts) > 180000;
      return {code: expired ? "ROTATION_EXPIRED_PRESERVED" : "ROTATION_PENDING_MANUAL",
        message: `Continuitate ${pending.role} · ${expired ? "expirată, păstrată" : "în așteptare"} · verificare manuală`};
    }
    if (/^\/g\/[^/]+\/project\/?$/.test(pathname)) {
      return {code: "PROJECT_LANDING_MANUAL", message: "Pagina proiectului · chat nou neasociat · fără trimitere automată"};
    }
    return null;
  }

  const STOP_SELECTOR = '[data-testid="stop-button"], button[aria-label="Stop streaming"], button[aria-label="Oprește generarea"], button[aria-label*="Stop generating"], button[aria-label*="Oprește răspunsul"], form button[aria-label="Oprește"], form button[aria-label="Stop"], form button[aria-label*="Oprește"], form button[aria-label*="Stop"]';
  const COPY_SELECTOR = 'button[data-testid*="copy-turn-action"], button[aria-label="Copy"], button[aria-label*="Copy"], button[aria-label*="Copiază"], button[aria-label*="Copiere"], button[title*="Copy"], button[title*="Copiază"], button[title*="Copiere"]';
  const FEEDBACK_SELECTOR = 'button[data-testid="good-response-turn-action-button"], button[data-testid="bad-response-turn-action-button"], button[data-testid*="response-turn-action"], button[aria-label*="Good response"], button[aria-label*="Bad response"], button[aria-label*="Răspuns bun"], button[aria-label*="Răspuns slab"], button[aria-label*="Feedback"], button[data-testid*="feedback"]';
  const SEND_BUTTON_TEST_IDS = new Set(["send-button", "composer-send-button", "send-prompt-button", "composer-submit-button"]);
  const SEND_BUTTON_LABELS = /^(send|send prompt|send message|send a message|submit|submit prompt|trimite|trimite prompt|trimite promptul|trimite mesajul|trimite mesaj|trimite un mesaj|trimiteți|trimiteti|trimiteți promptul|trimiteti promptul|trimiteți mesajul|trimiteti mesajul|întreabă|întreabă chatgpt)$/i;
  const NON_SEND_LABELS = /stop|oprește|opreste|voce|voice|dicteaz|dictat|adaugă|adauga|add|ataș|atas|new chat|chat nou|model|selectează|selecteaza|mai multe|extinde|expand|minimize|restrânge|restrange|instant|thinking|gândire|gandire|ridicată|ridicata|medie|scăzută|scazuta|auto|search|caută|cauta|canvas|reason/i;

  function isComposerSendButton(button) {
    if (!button || typeof button.getAttribute !== "function") return false;
    if (button.getAttribute("data-composer-voice-start") || button.getAttribute("data-dictation-button")) return false;
    const testId = (button.getAttribute("data-testid") || "").trim().toLowerCase();
    const btnId = (button.getAttribute("id") || "").trim().toLowerCase();
    if (SEND_BUTTON_TEST_IDS.has(testId) || SEND_BUTTON_TEST_IDS.has(btnId)) return true;
    const label = (button.getAttribute("aria-label") || "").trim();
    const title = (button.getAttribute("title") || "").trim();
    if (SEND_BUTTON_LABELS.test(label) || SEND_BUTTON_LABELS.test(title)) return true;
    const btnType = (button.getAttribute("type") || "").trim().toLowerCase();
    if (
      btnType === "submit" &&
      !button.getAttribute("aria-haspopup") &&
      !button.getAttribute("data-composer-navigation-target") &&
      !NON_SEND_LABELS.test(`${label} ${title}`)
    ) {
      return true;
    }
    return false;
  }

  function isGenerating() {
    return [...document.querySelectorAll(STOP_SELECTOR)].some((b) =>
      visible(b) &&
      !b.getAttribute?.("data-composer-voice-start") &&
      !b.getAttribute?.("data-dictation-button") &&
      !b.closest?.(`${ANY_MSG_CONTAINER_SELECTOR}, #nexus-v09-bar`)
    );
  }

  function isTurnActionButton(b) {
    if (b.disabled || b.hidden || b.getAttribute?.("aria-disabled") === "true" || b.getAttribute?.("aria-hidden") === "true") return false;
    if (b.closest?.('pre, code, [data-testid*="code"], [class*="code-block"], #nexus-v09-bar')) return false;
    if (b.closest?.('[data-markdown-copy="contents"]') && !b.closest?.('[data-markdown-copy="exclude"]')) return false;
    const st = typeof getComputedStyle === "function" ? getComputedStyle(b) : null;
    return !st || st.display !== "none";
  }

  function turnControls(assistant, selector) {
    if (!assistant) return [];
    let turn = assistant.closest?.('article, [data-testid^="conversation-turn"], [data-chatgpt-assistant-response], [data-chatgpt-search-unit-key]') || assistant.parentElement || assistant;
    while (turn) {
      const legacyMsgs = [...(turn.querySelectorAll?.('[data-message-author-role]') || [])];
      const msgs = legacyMsgs.length
        ? legacyMsgs
        : collapseNestedMessages([...(turn.querySelectorAll?.(MODERN_MSG_SELECTOR) || [])]);
      const hasOtherMessage = msgs.some((m) =>
        m !== assistant && !(typeof assistant.contains === "function" && assistant.contains(m))
      );
      if (hasOtherMessage) break;
      const found = [...(turn.querySelectorAll?.(selector) || [])].filter(isTurnActionButton);
      if (found.length) return found;
      turn = turn.parentElement;
    }
    if (assistant !== latestAssistant() || !assistant.compareDocumentPosition) return [];
    const main = assistant.closest?.('main');
    if (!main) return [];
    return [...document.querySelectorAll(selector)].filter((b) => {
      if (!isTurnActionButton(b)) return false;
      const owner = b.closest?.(ANY_MSG_CONTAINER_SELECTOR);
      if (owner && owner !== assistant && !(typeof assistant.contains === "function" && assistant.contains(owner))) return false;
      return b.closest?.('main') === main && Boolean(assistant.compareDocumentPosition(b) & 4);
    });
  }

  function lastTurnHasCopyButton(assistant = latestAssistant()) {
    return turnControls(assistant, COPY_SELECTOR).length > 0;
  }

  function isDotBusy() {
    if (!isDotPage() || typeof document === "undefined" || typeof document.querySelectorAll !== "function") return false;
    const busySel = [
      '[aria-busy="true"]',
      '[role="progressbar"]',
      '[data-testid*="tool"]',
      '[data-testid*="thinking"]',
      '[data-testid*="loading"]',
      '[class*="animate-pulse"]',
      '[class*="animate-spin"]',
      '[class*="animate-bounce"]',
    ].join(", ");
    for (const n of document.querySelectorAll(busySel)) {
      if (!visible(n)) continue;
      if (n.closest?.(`${ANY_MSG_CONTAINER_SELECTOR}, .markdown, .prose, pre, code, #nexus-v09-bar, nav, aside`)) continue;
      return true;
    }
    const form = findComposer()?.closest?.("form");
    const scopes = form ? [form, form.parentElement].filter(Boolean) : [];
    for (const scope of scopes) {
      for (const n of scope.querySelectorAll?.("div, span, p") || []) {
        if (!visible(n) || n.closest?.(`${ANY_MSG_CONTAINER_SELECTOR}, #nexus-v09-bar, [contenteditable="true"], [role="textbox"], button`)) continue;
        const t = (n.innerText || n.textContent || "").trim();
        if (/^[•·.…\s]{2,8}$/.test(t)) return true;
        if (t && t.length < 80 && /^(?:working|running|thinking|calling|lucrează|lucreaza|execută|executa|caută|cauta)/i.test(t)) return true;
      }
    }
    return false;
  }

  function isReconnectingOrReasoning() {
    if (isDotBusy()) return true;
    const nodes = document.querySelectorAll('[role="status"], [role="alert"], [aria-live], [data-testid*="thinking"], [data-testid*="reasoning"], [data-testid*="reconnect"]');
    for (const n of nodes) {
      if (
        !visible(n) ||
        n.closest?.('[data-message-author-role="user"], [data-accepted-prompt-id], [data-markdown-copy="contents"], .markdown, .prose, pre, code, #nexus-v09-bar') ||
        n.matches?.(ANY_MSG_CONTAINER_SELECTOR) ||
        n.querySelector?.(`${ANY_MSG_CONTAINER_SELECTOR}, .markdown, .prose`)
      ) continue;
      const t = (n.innerText || n.textContent || "").trim();
      if (/conexiunea a fost întreruptă|se așteaptă răspunsul complet|connection interrupted|waiting for full response|reconnecting|^thinking(?:\.{1,3}|…)?$|^se gândește(?:\.{1,3}|…)?$/i.test(t)) return true;
    }
    const latest = latestAssistant();
    const turn = latest?.closest?.('article, [data-testid^="conversation-turn"], [data-chatgpt-assistant-response], [data-chatgpt-search-unit-key]') || latest;
    return [...(turn?.querySelectorAll?.("button") || [])].some((b) =>
      enabled(b) &&
      !b.closest?.('.markdown, .prose, pre, code, [data-markdown-copy="contents"]') &&
      /^(omite|skip)$/i.test((b.innerText || b.textContent || "").trim())
    );
  }

  function composerText() {
    const el = findComposer();
    return (el?.value || el?.innerText || el?.textContent || "").trim();
  }

  function hasBlockingDialog() {
    return [...document.querySelectorAll('[role="dialog"][aria-modal="true"], dialog[open]')].some(visible);
  }

  function screenBusy() {
    return isGenerating() || isReconnectingOrReasoning() || hasBlockingDialog();
  }

  // Deterministic decision policy: no model can override an active UI guard.
  function decideCompletion({ active, hasCopy, feedback, ready, partialJson = false }) {
    if (active) return { state: "WAIT_ACTIVE", confidence: "NONE", complete: false, stableMs: 0 };
    if (partialJson) return { state: "PARTIAL_JSON_WAIT", confidence: "LOW", complete: false, stableMs: 0 };
    if (hasCopy) return { state: "VERIFY_COPY", confidence: "HIGH", complete: true, stableMs: 3000 };
    if (feedback && ready) return { state: "VERIFY_FEEDBACK", confidence: "SUPPORTED", complete: true, stableMs: 8000 };
    if (ready && /^\/dots\//.test(location?.pathname || "")) {
      return { state: "VERIFY_DOT_STABLE", confidence: "SUPPORTED", complete: true, stableMs: 6000 };
    }
    return { state: "INSUFFICIENT_EVIDENCE", confidence: "LOW", complete: false, stableMs: 0 };
  }

  let pendingControl = null;

  const submissionKey = "nx_pending_control_v1";
  let localSubmission = null;
  function saveSubmission(value) {
    localSubmission = value;
    if (value) setTimeout(() => {
      if (localSubmission === value && !freshSubmission(value)) saveSubmission(null);
    }, Math.max(1, value.time + 30001 - Date.now()));
    try {
      sessionStorage.removeItem(submissionKey);
      if (value) sessionStorage.setItem(submissionKey, JSON.stringify({...value, ids:[...value.ids]}));
    } catch { /* Without storage only the current document can prove a rapid turn. */ }
  }
  function freshSubmission(value) {
    return value && value.url === location.href && Number.isFinite(value.time) &&
      Date.now() >= value.time && Date.now()-value.time <= 30000;
  }
  try {
    const saved = JSON.parse(sessionStorage.getItem(submissionKey) || "null");
    if (freshSubmission(saved) && typeof saved.prompt === "string" && saved.prompt &&
        typeof saved.previous === "string" && Array.isArray(saved.ids) &&
        saved.ids.every(id => typeof id === "string") &&
        saved.previous === (saved.ids.at(-1) || "") &&
        (!saved.request || /^[a-f0-9-]{36}$/.test(saved.request))) {
      saveSubmission({...saved, ids:new Set(saved.ids)});
    } else if (saved) saveSubmission(null);
  } catch { saveSubmission(null); }

  function markControlSubmission(event) {
    if (!event.isTrusted || event.isComposing || event.shiftKey) return;
    const composer = findComposer();
    if (!composer || !composerText()) return;
    if (event.type === "keydown") {
      if (event.key !== "Enter" || !composer.contains(event.target)) return;
    } else {
      const btn = event.target?.closest?.("button");
      if (!btn || (!btn.matches?.('[data-testid="send-button"],#composer-submit-button') && !isComposerSendButton(btn) && btn !== findComposerSendButton(composer))) return;
    }
    const turns = allMessages();
    saveSubmission({url:location.href, request:globalThis.crypto?.randomUUID?.(), time:Date.now(), prompt:normalizePrompt(composerText()),
      previous:messageId(turns.at(-1)), ids:new Set(turns.map(messageId))});
  }
  if (typeof document !== "undefined") {
    document.addEventListener?.("keydown", markControlSubmission, true);
    document.addEventListener?.("click", markControlSubmission, true);
  }

  async function observePendingUser() {
    const turns = allMessages();
    const rapid = messageRole(turns.at(-1)) === "assistant";
    const user = turns.at(rapid ? -2 : -1);
    if (!user || !visible(user) || messageRole(user) !== "user" || latestUserDelivery()) return;
    const id = messageId(user), url = location.href;
    if (!id || turns.filter(t => messageId(t) === id).length !== 1 || (pendingControl?.id === id && pendingControl.url === url)) return;
    let cached;
    try { cached = JSON.parse(sessionStorage.getItem("nx_control:"+url) || "null"); }
    catch { /* Missing or malformed storage provides no witness. */ }
    if (cached?.id === id && cached.url === url) {
      pendingControl = cached;
      return;
    }
    if (localSubmission && !freshSubmission(localSubmission)) saveSubmission(null);
    const start = localSubmission;
    if (rapid) {
      if (!start ||
          start.ids.has(id) || start.ids.has(messageId(turns.at(-1))) ||
          start.previous !== messageId(turns.at(-3)) ||
          start.prompt !== normalizePrompt(extractMessageText(user))) return;
    }
    pendingControl = null;
    const result = await apiJson("/api/coordinator/turn", {method:"POST",
      headers:{"Content-Type":"application/json"},
      body:JSON.stringify({conversation_url:url, user_msg_id:id, request_id:start?.request, phase:"pending_user"})});
    if (result?.ok && result.witness) {
      pendingControl = {url, id, witness:result.witness};
      try { sessionStorage.setItem("nx_control:"+url, JSON.stringify(pendingControl)); }
      catch { /* Keep the witnessed turn in this document only. */ }
      if (localSubmission === start) saveSubmission(null);
    }
  }

  function controlProof(assistant, evidence) {
    const turns = allMessages();
    const user = turns.at(-2);
    if (!pendingControl || pendingControl.url !== location.href || turns.at(-1) !== assistant ||
        !user || !visible(user) || messageRole(user) !== "user" || messageId(user) !== pendingControl.id ||
        !visible(assistant) || !messageId(assistant) ||
        turns.filter(t => messageId(t) === pendingControl.id).length !== 1 ||
        turns.filter(t => messageId(t) === messageId(assistant)).length !== 1 ||
        latestUserDelivery() || !evidence.complete) return {};
    return {user_msg_id:pendingControl.id, witness:pendingControl.witness,
            completion:evidence.hasCopy ? "copy" : "feedback"};
  }

  function completionEvidence(assistant, reception = false) {
    const generating = isGenerating();
    const reasoning = isReconnectingOrReasoning();
    const dialog = hasBlockingDialog();
    const active = generating || reasoning || (dialog && !reception);
    const copyCount = turnControls(assistant, COPY_SELECTOR).length;
    const feedbackCount = turnControls(assistant, FEEDBACK_SELECTOR).length;
    const hasCopy = copyCount > 0;
    const feedback = feedbackCount >= 1;
    const composer = findComposer();
    const ready = Boolean(composer && enabled(composer));
    // Partial-JSON wait applies strictly to Coordinator JSON reception (reception=true),
    // never to free-form worker reports (SECURITY, ARHITECT_*, WORKER_GPT_*, etc.) which
    // routinely contain Markdown code blocks, diffs, or quoted JSON snippets.
    const partialJson = Boolean(reception && assistant && looksLikePartialJson(extractMessageText(assistant)));
    const signals = { active, generating, reasoning, dialog, hasCopy, copyCount, feedback, feedbackCount, ready, partialJson };
    return { ...signals, ...decideCompletion(signals) };
  }

  function completionDiagnostic(ev) {
    if (ev.generating) return 'generare activa';
    if (ev.reasoning) return 'indicator de rationament/reconectare activ';
    if (ev.dialog) return 'dialog modal deschis';
    if (ev.partialJson) return 'JSON parțial detectat; aștept răspunsul complet';
    if (!ev.hasCopy && !(ev.feedback && ev.ready)) return `dovezi insuficiente: Copy=${ev.copyCount}, Feedback=${ev.feedbackCount}, composer=${ev.ready ? 'ready' : 'absent/dezactivat'}`;
    return 'dovezile sunt in perioada de stabilizare';
  }

  // Diagnostic metadata only: no message text and no changes to decision guards.
  function screenDiagnostics() {
    const generating = isGenerating();
    const reasoning = isReconnectingOrReasoning();
    const dialog = hasBlockingDialog();
    if (generating || reasoning || dialog) return {generating, reasoning, dialog, active: true};
    const ev = completionEvidence(latestAssistant());
    return {generating, reasoning, dialog, active: false, hasCopy: ev.hasCopy,
      feedback: ev.feedback, ready: ev.ready};
  }
  function diagnosticParam() {
    try { return "&ui_diag=" + encodeURIComponent(JSON.stringify(screenDiagnostics())); }
    catch (_) { return ""; }
  }

  async function activateTab() {
    if (typeof chrome !== "undefined" && chrome.runtime && chrome.runtime.sendMessage) {
      await new Promise((resolve) => {
        const timer = setTimeout(resolve, 3000);
        chrome.runtime.sendMessage({ type: "NEXUS_ACTIVATE_TAB" }, () => { clearTimeout(timer); resolve(); });
      });
      await sleep(350);
    }
  }

  function findComposer() {
    const candidates = [
      document.querySelector("#prompt-textarea"),
      document.querySelector('[data-testid="composer-input"] [contenteditable="true"]'),
      document.querySelector('form [role="textbox"][contenteditable="true"]'),
      document.querySelector('form div[contenteditable="true"]'),
      document.querySelector('form [role="textbox"]'),
      document.querySelector('form div[contenteditable="plaintext-only"]'),
      document.querySelector("form textarea"),
      document.querySelector('[role="textbox"][contenteditable="true"]'),
      document.querySelector('[role="textbox"]'),
      document.querySelector('textarea[placeholder], textarea[aria-label]'),
      ...document.querySelectorAll('div[contenteditable="true"], div[contenteditable="plaintext-only"], [role="textbox"], textarea'),
    ];
    for (const el of candidates) {
      if (el && visible(el) && !el.closest('pre, code, .cm-editor, article, #nexus-v09-bar, [role="dialog"]')) {
        return el;
      }
    }
    return null;
  }

  function setComposerText(text) {
    const el = findComposer();
    if (!el) return false;
    el.focus();
    if (el.tagName === "TEXTAREA") {
      const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, "value")?.set;
      if (setter) setter.call(el, text);
      else el.value = text;
      el.dispatchEvent(new Event("input", { bubbles: true }));
      el.dispatchEvent(new Event("change", { bubbles: true }));
    } else {
      // 1. Try native execCommand (works reliably once tab is active/focused)
      let ok = false;
      try {
        const sel = window.getSelection();
        const range = document.createRange();
        range.selectNodeContents(el);
        sel.removeAllRanges();
        sel.addRange(range);
        if (typeof document.execCommand === "function") {
          ok = document.execCommand("insertText", false, text);
        }
      } catch (_) {}

      // 2. Fallback: ProseMirror plain-text beforeinput (avoids rich-paste URL chip transforms when unfocused)
      if (!ok || !(el.innerText || el.textContent || "").trim()) {
        try {
          if (typeof InputEvent === "function") {
            el.dispatchEvent(new InputEvent("beforeinput", { bubbles: true, cancelable: true, inputType: "insertText", data: text }));
          }
        } catch (_) {}
      }

      // 3. Fallback: ProseMirror ClipboardEvent paste
      if (!(el.innerText || el.textContent || "").trim()) {
        try {
          const dt = new DataTransfer();
          dt.setData("text/plain", text);
          el.dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt, bubbles: true, cancelable: true }));
        } catch (_) {}
      }

      // 4. Fallback: direct <p> nodes + InputEvent
      if (!(el.innerText || el.textContent || "").trim()) {
        el.innerHTML = "";
        const lines = String(text).split(/\r?\n/);
        for (const line of lines) {
          const p = document.createElement("p");
          if (line.length) p.appendChild(document.createTextNode(line));
          else p.appendChild(document.createElement("br"));
          el.appendChild(p);
        }
        try {
          if (typeof InputEvent === "function") {
            el.dispatchEvent(new InputEvent("input", { bubbles: true, cancelable: true, inputType: "insertText", data: text }));
          } else {
            el.dispatchEvent(new Event("input", { bubbles: true }));
          }
        } catch (_) {
          el.dispatchEvent(new Event("input", { bubbles: true }));
        }
      }
      el.dispatchEvent(new Event("change", { bubbles: true }));
    }
    return ((el.innerText || el.value || el.textContent || "").trim().length > 0);
  }

  function isShortenedUrlLabel(inner, rawHref) {
    const cleanInner = String(inner || "").replace(/[\u200B-\u200D\u2060\uFEFF]+/gu, "").trim();
    const cleanHref = String(rawHref || "").trim();
    if (!cleanInner || !cleanHref) return false;
    if (cleanInner === cleanHref || cleanInner.includes(cleanHref)) return true;
    const strippedHref = cleanHref.replace(/^https?:\/\/(?:www\.)?/i, "");
    const strippedInner = cleanInner.replace(/^https?:\/\/(?:www\.)?/i, "").replace(/(?:…|\.\.\.)+$/u, "").trim();
    if (!strippedInner) return false;
    if (strippedHref.toLowerCase().startsWith(strippedInner.toLowerCase())) return true;
    try {
      const parsed = new URL(cleanHref);
      const host = parsed.hostname.replace(/^www\./i, "").toLowerCase();
      const lowerInner = strippedInner.toLowerCase();
      if (lowerInner === host || lowerInner.startsWith(host + "/")) return true;
    } catch (_) {}
    return false;
  }

  function hasHttpLinkNode(el) {
    if (!el || el.tagName === "TEXTAREA") return false;
    const walk = (node) => {
      if (!node || node.nodeType === 3) return false;
      const tag = String(node.tagName || "").toUpperCase();
      const rawHref = tag === "A" ? node.getAttribute?.("href") : null;
      const dataUrl = node.getAttribute?.("data-url");
      if (tag === "A" || (typeof rawHref === "string" && rawHref.trim() !== "") || (typeof dataUrl === "string" && dataUrl.trim() !== "")) {
        return true;
      }
      const kids = node.childNodes || node._children || [];
      for (const child of kids) {
        if (walk(child)) return true;
      }
      return false;
    };
    return walk(el);
  }

  function logicalDomTexts(el) {
    if (!el || el.tagName === "TEXTAREA") {
      return [String(el?.value || "")];
    }
    const BLOCK_TAGS = new Set(["P", "DIV", "LI", "PRE", "BLOCKQUOTE", "H1", "H2", "H3", "H4", "H5", "H6"]);
    const SKIP_TAGS = new Set(["SVG", "STYLE", "SCRIPT", "NOSCRIPT"]);
    const isVerifiableHttp = (raw) => {
      const s = String(raw || "").trim();
      const m = /^(https?):\/\/([^\/?#\s]+)(\/[^?#\s]*)?(\?[^#\s]*)?(#[^\s]*)?$/i.exec(s);
      if (!m) return false;
      const hostPort = m[2].includes("@") ? m[2].split("@").pop() : m[2];
      if (!hostPort) return false;
      if (typeof URL === "function") {
        try {
          const parsed = new URL(s);
          return (parsed.protocol === "http:" || parsed.protocol === "https:") && Boolean(parsed.hostname);
        } catch (_) {
          return false;
        }
      }
      return true;
    };
    const walk = (node, out, mode) => {
      if (!node) return;
      if (node.nodeType === 3) {
        out.push(node.nodeValue || "");
        return;
      }
      const tag = String(node.tagName || "").toUpperCase();
      if (SKIP_TAGS.has(tag)) return;
      if (node.getAttribute?.("aria-hidden") === "true" && !(node.textContent || "").trim()) return;
      if (tag === "BR") {
        out.push("\n");
        return;
      }
      const attrHref = node.getAttribute?.("href");
      const attrDataUrl = node.getAttribute?.("data-url");
      const isLinkNode = tag === "A" || (typeof attrHref === "string" && attrHref.trim() !== "") || (typeof attrDataUrl === "string" && attrDataUrl.trim() !== "");
      if (isLinkNode) {
        const rawHref = String(attrHref || attrDataUrl || "").trim();
        if (!isVerifiableHttp(rawHref)) {
          out.push(`[UNVERIFIABLE_LINK:${rawHref || "empty"}]`);
          return;
        }
        const inner = String(node.innerText || node.textContent || "").trim();
        if (mode === "plain") {
          out.push(rawHref);
          return;
        }
        if (mode === "href") {
          out.push(rawHref);
          return;
        }
        if (mode === "markdown") {
          const prev = out.join("").trimEnd();
          if (prev.endsWith("](") || prev.endsWith("]\\(")) {
            out.push(rawHref);
            return;
          }
          if (inner && !inner.includes(rawHref)) {
            out.push(`[${inner}](${rawHref})`);
            return;
          }
          out.push(rawHref);
          return;
        }
        if (mode === "mixed") {
          const prev = out.join("").trimEnd();
          if (prev.endsWith("](") || prev.endsWith("]\\(") || isShortenedUrlLabel(inner, rawHref)) {
            out.push(rawHref);
            return;
          }
          if (inner) {
            out.push(`[${inner}](${rawHref})`);
            return;
          }
          out.push(rawHref);
          return;
        }
      }
      const isBlock = node !== el && BLOCK_TAGS.has(tag);
      if (isBlock && out.length && !out[out.length - 1].endsWith("\n")) out.push("\n");
      const kids = node.childNodes || node._children || [];
      if (kids.length) {
        for (const child of kids) walk(child, out, mode);
      } else if (node !== el) {
        out.push(node.innerText || node.textContent || "");
      }
      if (isBlock && out.length && !out[out.length - 1].endsWith("\n")) out.push("\n");
    };
    const kids = el.childNodes || el._children;
    if (kids && kids.length) {
      const seen = new Set();
      const results = [];
      for (const mode of ["plain", "href", "markdown", "mixed"]) {
        const parts = [];
        walk(el, parts, mode);
        const joined = parts.join("");
        if (!seen.has(joined)) {
          seen.add(joined);
          results.push(joined);
        }
      }
      return results;
    }
    return [String(el.innerText || el.textContent || "")];
  }

  function composerLogicalTexts(el) {
    return logicalDomTexts(el);
  }

  function normalizeDraftUrlSpacing(value) {
    return normalizePrompt(value)
      .replace(/([(\[<"'«])\s+(https?:\/\/)/giu, "$1$2")
      .replace(/(https?:\/\/\S+?)\s+([)\]>,"'.;:!?»])/giu, "$1$2");
  }

  function canonicalizeProseMirrorLinks(value) {
    const parseHttpUrl = (raw) => {
      const s = String(raw || "").trim();
      const m = /^(https?):\/\/([^\/?#\s]+)(\/[^?#\s]*)?(\?[^#\s]*)?(#[^\s]*)?$/i.exec(s);
      if (!m) return null;
      const authHost = m[2];
      let userinfo = "";
      let hostPort = authHost;
      if (authHost.includes("@")) {
        const idx = authHost.lastIndexOf("@");
        userinfo = authHost.slice(0, idx);
        hostPort = authHost.slice(idx + 1);
      }
      if (!hostPort) return null;
      const scheme = m[1].toLowerCase();
      const hp = /^(.*):(\d+)$/.exec(hostPort);
      const host = (hp ? hp[1] : hostPort).toLowerCase();
      const port = hp ? hp[2] : "";
      const normPort = ((scheme === "http" && port === "80") || (scheme === "https" && port === "443")) ? "" : port;
      return {
        scheme,
        userinfo,
        host,
        port: normPort,
        path: m[3] || "/",
        query: m[4] || "",
        fragment: m[5] || "",
      };
    };
    const urlsEqual = (aRaw, bRaw) => {
      const a = parseHttpUrl(aRaw);
      const b = parseHttpUrl(bRaw);
      if (!a || !b) return false;
      return (
        a.scheme === b.scheme &&
        a.userinfo === b.userinfo &&
        a.host === b.host &&
        a.port === b.port &&
        a.path === b.path &&
        a.query === b.query &&
        a.fragment === b.fragment
      );
    };
    return normalizeDraftUrlSpacing(value)
      .replace(
        /\]\\\s*\(\s*\[(https?:\/\/[^\s\]]+)\]\s*\((https?:\/\/[^\s)]+)\)\s*\)/giu,
        (full, labelUrl, hrefUrl) => (urlsEqual(labelUrl, hrefUrl) ? `](${hrefUrl})` : full)
      )
      .replace(
        /\[(https?:\/\/[^\s\]]+)\]\s*\((https?:\/\/[^\s)]+)\)/giu,
        (full, labelUrl, hrefUrl) => (urlsEqual(labelUrl, hrefUrl) ? hrefUrl : full)
      );
  }

  function composerDraftMatches(actualRaw, expectedRaw, composerEl = null) {
    const expNorm = normalizePrompt(expectedRaw);
    const actNorm = normalizePrompt(actualRaw);
    if (!expNorm) return !actNorm;
    const expCanon = canonicalizeProseMirrorLinks(expNorm);
    const hasLinks = composerEl ? hasHttpLinkNode(composerEl) : false;
    if (!hasLinks) {
      if (actNorm === expNorm) return true;
      if (canonicalizeProseMirrorLinks(actNorm) === expCanon) return true;
    }
    if (composerEl) {
      for (const candidate of logicalDomTexts(composerEl)) {
        const candNorm = normalizePrompt(candidate);
        if (candNorm === expNorm || canonicalizeProseMirrorLinks(candNorm) === expCanon) return true;
      }
    }
    return false;
  }

  function userNodeMatchesPrompt(node, expectedPrompt) {
    if (!node || !expectedPrompt) return false;
    const bodyEl = node.querySelector?.(".whitespace-pre-wrap") || node.querySelector?.("[data-content-search-unit-key]") || node;
    if (composerDraftMatches(extractMessageText(node), expectedPrompt, bodyEl)) return true;
    if (bodyEl !== node && composerDraftMatches(node.innerText || node.textContent || "", expectedPrompt, node)) return true;
    return false;
  }

  function clearComposerIfExact(expectedText) {
    const el = findComposer();
    if (!el || !composerDraftMatches(composerText(), expectedText, el)) return;
    try {
      if (el.tagName === "TEXTAREA") {
        const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, "value")?.set;
        if (setter) setter.call(el, "");
        else el.value = "";
      } else {
        el.innerHTML = "";
      }
      el.dispatchEvent(new Event("input", { bubbles: true }));
      el.dispatchEvent(new Event("change", { bubbles: true }));
    } catch (_) {}
  }

  function sendGuardDiagnostic(expectedText) {
    const generating = isGenerating();
    const reasoning = isReconnectingOrReasoning();
    const dialog = hasBlockingDialog();
    const composer = findComposer();
    const rawActual = composerText();
    const actual = normalizePrompt(rawActual);
    const expected = normalizePrompt(expectedText);
    const matched = Boolean(composer) && composerDraftMatches(rawActual, expectedText, composer);
    const code = generating || reasoning || dialog ? "SEND_UI_BUSY" :
      !composer ? "SEND_COMPOSER_MISSING" : !matched ? "SEND_DRAFT_MISMATCH" : "SEND_GUARDS_OK";
    return {code, generating, reasoning, dialog, composerFound: Boolean(composer),
      actualLength: actual.length, expectedLength: expected.length, sameText: matched};
  }

  function findComposerSendButton(composer) {
    if (!composer) return { scope: null, btn: null };
    const scopes = [];
    const form = composer.closest?.("form");
    if (form) scopes.push(form);
    const testScope = composer.closest?.('[data-testid*="composer"]');
    if (testScope && !scopes.includes(testScope)) scopes.push(testScope);
    let cur = composer.parentElement;
    for (let depth = 0; cur && depth < 7; depth++, cur = cur.parentElement) {
      const tag = String(cur.tagName || "").toUpperCase();
      if (tag === "MAIN" || tag === "ARTICLE" || tag === "BODY") break;
      if (!scopes.includes(cur)) scopes.push(cur);
    }
    const isDot = isDotPage();
    for (const scope of scopes) {
      const allBtns = [...(scope?.querySelectorAll?.("button") || [])];
      const buttons = allBtns.filter((b) =>
        isComposerSendButton(b) && !b.closest?.(`${ANY_MSG_CONTAINER_SELECTOR}, #nexus-v09-bar`)
      );
      if (buttons.length) {
        const btn = buttons.find((button) => {
          const tid = (button.getAttribute("data-testid") || "").trim().toLowerCase();
          const bid = (button.getAttribute("id") || "").trim().toLowerCase();
          return SEND_BUTTON_TEST_IDS.has(tid) || SEND_BUTTON_TEST_IDS.has(bid);
        }) || buttons[0];
        return { scope, btn };
      }
      if (isDot) {
        const dotBtns = allBtns.filter((b) => {
          if (!enabled(b) || b.closest?.(`${ANY_MSG_CONTAINER_SELECTOR}, #nexus-v09-bar`)) return false;
          if (b.getAttribute("data-composer-voice-start") || b.getAttribute("data-dictation-button")) return false;
          const txt = `${b.getAttribute("aria-label") || ""} ${b.getAttribute("title") || ""} ${b.textContent || ""}`.trim();
          return !NON_SEND_LABELS.test(txt) && Boolean(b.querySelector?.("svg"));
        });
        if (dotBtns.length) return { scope, btn: dotBtns[dotBtns.length - 1] };
      }
    }
    return { scope: scopes[0] || null, btn: null };
  }

  function selectCompatibleSendMethod(composer) {
    if (!composer) return { ok: false, code: "SEND_COMPOSER_MISSING", method: null, scope: null, btn: null };
    const { scope, btn } = findComposerSendButton(composer);
    if (enabled(btn) && !btn.closest?.(`${ANY_MSG_CONTAINER_SELECTOR}, #nexus-v09-bar`)) {
      return {
        ok: true,
        method: "button_click",
        scope,
        btn,
        execute: () => btn.click(),
      };
    }
    const form = composer.closest?.("form");
    if (form && typeof form.requestSubmit === "function") {
      const anySendButton = [...(form.querySelectorAll?.("button") || [])].some(
        (b) => isComposerSendButton(b) && !b.closest?.(`${ANY_MSG_CONTAINER_SELECTOR}, #nexus-v09-bar`)
      );
      if (!anySendButton) {
        return {
          ok: true,
          method: "form_request_submit",
          scope: form,
          btn: null,
          execute: () => form.requestSubmit(),
        };
      }
    }
    return { ok: false, code: "SEND_BUTTON_NOT_CONFIRMED", method: null, scope, btn };
  }

  function normalizeConversationUrl(url) {
    try {
      const parsed = new URL(url);
      return parsed.origin + parsed.pathname.replace(/\/$/, "");
    } catch (_) {
      return String(url || "").split(/[?#]/, 1)[0].replace(/\/$/, "");
    }
  }

  function verifyDeliveredTurn(
    expectedText,
    deliveryId,
    expectedOrigin = "",
    currentUrl = (typeof location !== "undefined" ? location.href : "")
  ) {
    if (!deliveryId || !expectedText) return null;
    if (typeof findNotSentRetryButton === "function" && findNotSentRetryButton(deliveryId)) return null;
    const normExpectedOrigin = expectedOrigin ? normalizeConversationUrl(expectedOrigin) : "";
    const normCurrent = currentUrl ? normalizeConversationUrl(currentUrl) : "";
    if (normExpectedOrigin && normCurrent && normExpectedOrigin !== normCurrent) {
      return null;
    }
    const tag = `[NEXUS delivery: ${deliveryId}]`;
    const expectedPrompt = expectedText.includes(tag)
      ? expectedText
      : `${String(expectedText).trim()}\n\n${tag}`;
    const expectedNorm = normalizePrompt(expectedPrompt);
    const turns = allMessages();
    const matches = [];
    for (let i = 0; i < turns.length; i++) {
      const node = turns[i];
      if (messageRole(node) !== "user" || !visible(node)) continue;
      if (userNodeMatchesPrompt(node, expectedPrompt)) {
        matches.push(i);
      } else {
        const body = normalizePrompt(extractMessageText(node));
        const full = body !== expectedNorm ? normalizePrompt(node.innerText || "") : "";
        if ((typeof isDotPage === "function" && isDotPage()) && (body.endsWith(tag) || full.endsWith(tag)) &&
            Math.max(body.length, full.length) >= Math.min(40, Math.floor(expectedNorm.length * 0.5))) {
          matches.push(i);
        } else if (body.includes(tag) || full.includes(tag)) {
          return null;
        }
      }
    }
    if (matches.length !== 1) return null;
    const idx = matches[0];
    if (deliverySuperseded(deliveryId)) return null;
    const previous = turns[idx - 1];
    const tail = turns.at(-1);
    return {
      confirmed: true,
      deliveryId,
      origin: normCurrent || normExpectedOrigin,
      userNode: turns[idx],
      userMsgId: messageId(turns[idx]),
      previousId: messageRole(previous) === "assistant" ? messageId(previous) : "",
      reply: turns.length > idx + 1 ? tail : null,
    };
  }

  function classifyDeliveryState({
    attempted = false,
    expectedText = "",
    deliveryId = "",
    expectedOrigin = "",
    currentUrl = (typeof location !== "undefined" ? location.href : ""),
    timedOut = false,
  } = {}) {
    if (!attempted) return DELIVERY_STATES.NOT_ATTEMPTED;
    const normExpectedOrigin = expectedOrigin ? normalizeConversationUrl(expectedOrigin) : "";
    const normCurrent = currentUrl ? normalizeConversationUrl(currentUrl) : "";
    if (normExpectedOrigin && normCurrent && normExpectedOrigin !== normCurrent) {
      return DELIVERY_STATES.DELIVERY_UNCERTAIN;
    }
    if (verifyDeliveredTurn(expectedText, deliveryId, normExpectedOrigin, normCurrent)) {
      return DELIVERY_STATES.DELIVERY_CONFIRMED;
    }
    if (timedOut || isReconnectingOrReasoning() || isConversationLimitReached()) {
      return DELIVERY_STATES.DELIVERY_UNCERTAIN;
    }
    const comp = findComposer();
    const cur = composerText();
    if (!comp || !cur || !composerDraftMatches(cur, expectedText, comp)) {
      return DELIVERY_STATES.DELIVERY_UNCERTAIN;
    }
    return DELIVERY_STATES.SUBMIT_ATTEMPTED;
  }

  // NX-220. Isolated-world UI observations only. Never infer provider routing.
  const MODEL_SELECTOR = '[data-testid="model-switcher-dropdown-button"], [data-testid="model-selector"]';
  const EFFORT_SELECTOR = '[data-testid="reasoning-effort"], [data-testid="thinking-level"]';
  const COMPOSER_REASONING_SELECTOR = 'form button[data-composer-navigation-target="reasoning"]';
  const NOTICE_SELECTOR = '[role="alert"], [role="dialog"], [role="alertdialog"], [role="status"], [data-testid*="limit"], [data-testid*="error"], [data-testid*="quota"]';
  const guardClock = {ready_ms:0, standby_ms:0, unobserved_ms:0, last:null, ready:false};
  const guardHold = "nexus:reasoning_guard_v1:hold";
  let guardLast = null;

  function guardNodes(selector) {
    return [...document.querySelectorAll(selector)].filter(n => visible(n) &&
      !n.closest?.(ANY_MSG_CONTAINER_SELECTOR + ', #nexus-v09-bar, [contenteditable="true"], textarea, [role="textbox"], [hidden], [aria-hidden="true"]'));
  }

  function guardText(node) {
    return (node.innerText || node.textContent || node.getAttribute?.("aria-label") || "")
      .normalize("NFKD").replace(/[\u0300-\u036f]/g,"").trim().replace(/\s+/g," ").toLowerCase();
  }

  const STATUS_RISK_RE = /usage limit|rate limit|limit|quota|credit|upgrade|treci la|actualizeaza planul|locked|blocked|disabled|blocat|nu poti trimite|temporar|unavailable|try again|incearca din nou|indisponibil|server busy|epuizat|nu mai ai utilizari|error|eroare|restrict|denied|failed|esuat/;

  function guardNotices() {
    // Length exhaustion has a separate, authorized project handover. Never
    // ignore a combined quota/length warning.
    return guardNodes(NOTICE_SELECTOR).filter(node => {
      const t = guardText(node);
      if (!t) return false;
      if (/^(?:you(?:'ve|’ve| have) reached (?:the )?maximum length for this conversation|maximum length for this conversation|ai atins lungimea maxima permisa pentru aceasta conversatie)[.!]?$/.test(t)) return false;
      // ChatGPT renders benign accessibility/UI live regions with role="status".
      // Ignore role="status" unless it mentions an actual limit, quota, error, or restriction.
      if (node.getAttribute?.("role") === "status" && !STATUS_RISK_RE.test(t)) return false;
      return true;
    }).map(guardText);
  }

  function quotaSignal(notices, { ignoreBenign = false } = {}) {
    const text = notices.join(" ");
    const reset = text.match(/(?:resets?|try again|se reseteaza|reincearca|incearca din nou)\s+(?:at |in |la |dupa )?(\d{1,2}:\d{2}(?:\s?[ap]m)?|\d+\s?(?:hours?|hrs?|minutes?|mins?|ore|minute|h|m)\b)/i);
    const patterns = [
      ["EXHAUSTED", /usage limit|rate limit|reached.{0,30}limit|out of (?:messages|credits)|quota|limita de|atins.{0,24}limita|cota epuizata|nu mai ai utilizari/],
      ["CREDITS", /(?:buy|purchase|add|get|cumpara|achizition).{0,30}credit/],
      ["UPGRADE", /upgrade|treci la|actualizeaza planul/],
      ["LOCKED", /locked|blocked|disabled|conversation.{0,32}(?:closed|unavailable)|blocata|nu poti trimite/],
      ["TEMPORARY", /temporar|unavailable|try again|inc[eă]arca din nou|indisponibil|server busy/]
    ];
    return {quota_state:patterns.find(([,re])=>re.test(text))?.[0] ||
      ((notices.length && !ignoreBenign) ? "UNKNOWN" : "NO_VISIBLE_LIMIT"), reset_display:reset?.[1] || null};
  }

  const positiveEvidence = Symbol("local verified observation");
  const requiredCaps = "r1.atomic.instant.control";
  let guardEpoch = "";
  function negotiated(g) {
    return g?.allowed === true && g.version === BRIDGE_VERSION && g.caps === requiredCaps &&
      typeof g.epoch === "string" && /^[a-f0-9]{64}$/.test(g.epoch);
  }
  function guardPacket(obs, target = "") {
    return {bridge_version:BRIDGE_VERSION,caps:requiredCaps,epoch:guardEpoch,target,
      schema:obs.schema, reasoning:obs.reasoning, confidence:obs.confidence,
      ui:obs.admitted ? "yes" : "no",
      model:obs.model || "unknown",reason:obs.block_reason || "OK",checked:obs.checked_at,
      quota:obs.quota_state,origin:obs.conversation};
  }
  function guardQuery(obs) {
    return Object.entries(guardPacket(obs)).map(([k,v])=>k+"="+encodeURIComponent(v)).join("&");
  }

  function observeGuard(expected, previous = null, rotation = false, acknowledge = false) {
    const page = normalizeConversationUrl(location.href || rotationURL());
    const isDotPage = /^https:\/\/chatgpt\.com\/dots\/[A-Za-z0-9_~-]+$/.test(page);
    const identity = page === expected && (rotation
      ? /^https:\/\/chatgpt\.com\/g\/[\w-]+\/project$/
      : /^https:\/\/chatgpt\.com\/(?:(?:g\/[\w-]+\/)?c\/[\w-]+|dots\/[A-Za-z0-9_~-]+)$/).test(page);
    const models = guardNodes(MODEL_SELECTOR);
    const efforts = guardNodes(EFFORT_SELECTOR);
    const composerBtns = guardNodes(COMPOSER_REASONING_SELECTOR);
    const editor = findComposer();
    const composerBtn = (!models.length && !efforts.length && composerBtns.length === 1 && editor &&
      composerBtns[0].closest?.("form")?.contains?.(editor)) ? composerBtns[0] : null;
    const composerEffort = (composerBtn?.getAttribute?.("data-selected-reasoning-effort") || "").trim().toLowerCase();
    const composerLabel = composerBtn ? guardText(composerBtn) : "";
    const labels = [...models,...efforts,...composerBtns].flatMap(n => [
      guardText(n),
      n.getAttribute?.("aria-label") || "",
      n.getAttribute?.("title") || "",
      n.getAttribute?.("data-selected-reasoning-effort") || "",
    ]);
    const signals = labels.join(" ").normalize("NFKD").replace(/[\u0300-\u036f]/g,"").toLowerCase();
    const label = models.length === 1 ? guardText(models[0]) : composerLabel;
    const risk = /\b(extra[ -]?high|very high|foarte ridicata|xhigh|high|ridicata|medium|medie|pro|thinking|gandire|auto)\b/.exec(signals);
    const instant = /^(?:(?:chatgpt|gpt-5(?:\.\d+)?) )?instant$/.test(label);
    const composerInstant = /^(?:(?:(?:chatgpt|gpt-)?\d+(?:\.\d+)?(?:\s+[a-z0-9.-]+)?|chatgpt)\s+)?instant$/.test(composerLabel);
    const composerInstantReady = Boolean(
      composerBtn &&
      enabled(composerBtn) &&
      !composerBtn.closest?.('[disabled], [inert], [aria-disabled="true"]') &&
      composerInstant &&
      composerEffort === "none" &&
      !risk
    );
    const conflicting = [...models,...efforts].some(n => {
      const attr = key => n.getAttribute?.(key);
      if (!enabled(n) || n.closest?.('[disabled], [inert], [aria-disabled="true"]') ||
          attr("aria-controls") !== "prompt-textarea" || attr("aria-pressed") !== "true" ||
          !(n.tagName === "BUTTON" || attr("role") === "button")) return true;
      return ["aria-label","title","data-model","data-value","aria-valuetext","data-reasoning"]
        .some(key => attr(key) != null && attr(key).trim().toLowerCase() !== guardText(n));
    });
    const quota = isDotPage
      ? { quota_state: "NO_VISIBLE_LIMIT", reset_display: null }
      : quotaSignal(guardNotices(), { ignoreBenign: false });
    const dotReady = Boolean(isDotPage && !rotation && enabled(editor));
    const singleUiReady = dotReady || composerInstantReady;
    const effectiveLabel = singleUiReady ? "instant" : label;
    const reason = !identity ? "IDENTITY" : (!singleUiReady && models.length !== 1 && !composerBtn) ? "SELECTOR" :
      (!isDotPage && risk) ? "REASONING" : (!singleUiReady && (conflicting || !instant || efforts.length !== 1 || efforts.some(n=>guardText(n)!=="instant"))) ? "UNKNOWN" :
      previous && effectiveLabel !== previous && !dotReady ? "MODEL_CHANGED" :
      (!isDotPage && quota.quota_state !== "NO_VISIBLE_LIMIT") ? quota.quota_state :
      (!singleUiReady && !enabled(models[0])) || !enabled(editor) || editor.readOnly ||
      editor.closest?.('[disabled], [inert], [aria-disabled="true"], [contenteditable="false"], [aria-readonly="true"]') ||
      editor.getAttribute?.("contenteditable")==="false" || (!singleUiReady && document.querySelector("#prompt-textarea") !== editor) ? "UI_UNAVAILABLE" : null;
    let block = reason;
    try {
      const limit = quota.quota_state !== "NO_VISIBLE_LIMIT";
      if (limit || reason === "MODEL_CHANGED" || reason === "REASONING" ||
          (previous && ["SELECTOR", "UNKNOWN"].includes(reason))) {
        const hold = limit ? quota.quota_state : reason;
        if (sessionStorage.getItem(guardHold) !== hold) {
          sessionStorage.removeItem(guardHold+":review");
          sessionStorage.setItem(guardHold, hold);
        }
      }
      if (acknowledge === positiveEvidence && !reason && !screenBusy() && !composerText()) {
        const hold = sessionStorage.getItem(guardHold);
        if (isDotPage || !["REASONING","MODEL_CHANGED"].includes(hold) || sessionStorage.getItem(guardHold+":review")==="1") {
          sessionStorage.removeItem(guardHold);
          sessionStorage.removeItem(guardHold+":review");
        }
      }
      if (!block && sessionStorage.getItem(guardHold)) block = "RECHECK_REQUIRED";
    } catch (_) { block = "STORAGE_UNKNOWN"; }
    const now = performance.now();
    if (guardClock.last !== null) {
      const dt = Math.max(0, now - guardClock.last);
      guardClock[dt > 10000 ? "unobserved_ms" : guardClock.ready ? "ready_ms" : "standby_ms"] += dt;
    }
    guardClock.last = now;
    guardClock.ready = !block;
    guardLast = {schema:"reasoning_guard_v1", model:(dotReady || composerInstantReady) ? "instant" : (instant ? label : (models.length === 1 && /^(?:chatgpt |gpt-5(?:\.\d+)? )?(?:thinking|pro|auto|medium|high|extra high)$/.test(label) ? label : null)),
      reasoning:risk ? risk[1] : (dotReady || composerInstantReady || (instant && !efforts.some(n=>guardText(n)!=="instant"))) ? "instant" : "unknown",
      confidence:!block ? "UI_ONLY" : "INSUFFICIENT", conversation:identity ? page : null,
      ...quota, checked_at:Date.now(), block_reason:block, admitted:!block};
    return guardLast;
  }

  async function clickSendButton(expectedText, reportDiagnostic = () => {}, stillCurrent = () => true, fence = null) {
    for (let i = 0; i < 32; i++) {
      if (!stillCurrent()) {
        reportDiagnostic({ ...sendGuardDiagnostic(expectedText), code: "SEND_GUARD_CHANGED", deliveryState: DELIVERY_STATES.NOT_ATTEMPTED });
        return false;
      }
      const diagnostic = sendGuardDiagnostic(expectedText);
      if (diagnostic.code !== "SEND_GUARDS_OK") {
        reportDiagnostic({ ...diagnostic, deliveryState: DELIVERY_STATES.NOT_ATTEMPTED });
        return false;
      }
      const composer = findComposer();
      const plan = selectCompatibleSendMethod(composer);
      if (plan.ok) {
        if (fence) {
          // Wait for authorization after selecting the single compatible submit target,
          // then recheck every DOM invariant immediately before invoking it once.
          if (!await fence.beforeClick()) {
            reportDiagnostic({ code: "SEND_NOT_ARMED", deliveryState: DELIVERY_STATES.NOT_ATTEMPTED });
            return false;
          }
          const isDotBtn = /^\/dots\//.test(location.pathname || "") &&
            !NON_SEND_LABELS.test(`${plan.btn?.getAttribute?.("aria-label") || ""} ${plan.btn?.getAttribute?.("title") || ""}`);
          const btnStillValid = plan.method === "button_click"
            ? Boolean(plan.btn && plan.btn.isConnected !== false && enabled(plan.btn) &&
                [...(plan.scope?.querySelectorAll("button") || [])].includes(plan.btn) &&
                (isComposerSendButton(plan.btn) || isDotBtn) &&
                !plan.btn.closest?.(`${ANY_MSG_CONTAINER_SELECTOR}, #nexus-v09-bar`))
            : Boolean(plan.scope && plan.scope.isConnected !== false && plan.scope === composer?.closest?.("form"));
          if (!stillCurrent() || sendGuardDiagnostic(expectedText).code !== "SEND_GUARDS_OK" ||
              findComposer() !== composer || !btnStillValid) {
            reportDiagnostic({ code: "SEND_GUARD_CHANGED", deliveryState: DELIVERY_STATES.NOT_ATTEMPTED });
            return false;
          }
          fence.attempted();
        }
        // Strictly at most one effective submit action per delivery authorization.
        // Never follow up with requestSubmit, extra clicks, or Enter on DOM timeout.
        plan.execute();
        reportDiagnostic({ code: "SUBMIT_ATTEMPTED", deliveryState: DELIVERY_STATES.SUBMIT_ATTEMPTED, method: plan.method });
        return true;
      }
      await sleep(250);
    }
    reportDiagnostic({ ...sendGuardDiagnostic(expectedText), code: "SEND_BUTTON_NOT_CONFIRMED", deliveryState: DELIVERY_STATES.NOT_ATTEMPTED });
    return false;
  }

  async function sha256Hex(bytes) {
    const buf = await crypto.subtle.digest("SHA-256", bytes);
    return Array.from(new Uint8Array(buf))
      .map((b) => b.toString(16).padStart(2, "0"))
      .join("");
  }

  async function attachFilesToChatGPT(attachments, statusLbl) {
    if (!attachments || !attachments.length) return;
    const fileInput = document.querySelector('input[type="file"]');
    if (!fileInput) {
      throw new Error("Input upload fișiere negăsit în ChatGPT");
    }
    const dt = new DataTransfer();
    for (const att of attachments) {
      statusLbl.textContent = `Atașez ${att.name}...`;
      const data = await apiJson(`/api/artifact/${encodeURIComponent(att.artifact_id)}`);
      if (!data.ok) throw new Error(data.error || "Artefact indisponibil");
      const bin = atob(data.content_b64);
      const bytes = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
      const actualSha = await sha256Hex(bytes);
      if (att.sha256 && actualSha !== att.sha256) {
        throw new Error(`SHA-256 invalid la atașare: ${att.name}`);
      }
      dt.items.add(new File([bytes], data.name, { type: data.mime || "application/octet-stream" }));
    }
    fileInput.files = dt.files;
    fileInput.dispatchEvent(new Event("change", { bubbles: true }));
    await sleep(1200);
  }

  function bytesToBase64(bytes) {
    let bin = "";
    for (let i = 0; i < bytes.length; i += 0x8000) {
      bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    }
    return btoa(bin);
  }

  function sanitizeFilename(name, fallback = "artifact.zip") {
    const clean = String(name || "").split(/[\\/]/).pop().replace(/[^\w.\-]+/g, "_").trim();
    return clean || fallback;
  }

  function promisedZipNames(text) {
    const names = [];
    const source = String(text || "");
    for (const match of source.matchAll(/([\w.-]+\.zip)(?=\W|$)/giu)) {
      const start = match.index;
      const lineStart = source.lastIndexOf("\n", start) + 1;
      const lineEnd = source.indexOf("\n", start + match[0].length);
      const before = source.slice(Math.max(lineStart, start - 90), start).toLowerCase();
      const after = source.slice(start + match[0].length, Math.min(lineEnd < 0 ? source.length : lineEnd, start + match[0].length + 55)).toLowerCase();
      if (/desc\S*rc\S*|download|disponibil\S*\s+pentru\s+desc\S*rc/u.test(before) ||
          /(?:este\s+)?disponibil\S*\s+pentru\s+desc\S*rc/u.test(after) || /\]\([^)]*$/u.test(before)) {
        names.push(sanitizeFilename(match[1]));
      }
    }
    return [...new Set(names)];
  }

  async function captureAssistantArtifacts(missionId, role, statusLbl, expectedMsgId, attemptId, historical = null) {
    const lastTurn = historical ? historicalTurn(historical.prompt, attemptId)?.reply : latestAssistant();
    const originalPage = location.href;
    const validTurn = () => location.href === originalPage && !screenBusy() &&
      (!historical || historicalTurn(historical.prompt, attemptId)?.reply === lastTurn);
    if (!lastTurn || !validTurn() || (expectedMsgId && messageId(lastTurn) !== expectedMsgId)) {
      return { uploaded: [], failedErrors: ["Mesajul cu artefacte nu mai este ultimul răspuns activ"] };
    }

    const candidates = [];
    const seenEl = new Set();
    for (const el of lastTurn.querySelectorAll("a, button")) {
      if (seenEl.has(el)) continue;
      const href = el.tagName === "A" ? (el.getAttribute("href") || "") : "";
      const dlAttr = el.tagName === "A" ? el.getAttribute("download") : "";
      const txt = (el.innerText || el.textContent || "").trim();
      const isGithubWebLink = !dlAttr && /^https:\/\/(?:www\.|gist\.)?github\.com\//i.test(href);
      const isArtifactHref = !isGithubWebLink && (
        Boolean(dlAttr) || (historical && /\.(pdf|docx?|xlsx?|pptx?|csv|png|jpe?g|txt|md)(?:$|[?#])/i.test(href)) ||
        href.startsWith("blob:") ||
        href.startsWith("sandbox:") ||
        href.includes("oaiusercontent") ||
        href.includes("/estuary/content") ||
        /\.(zip|tar\.gz|tgz|json|patch|diff)$/i.test(href)
      );
      const isDownloadBtn = /^(?:descarc\S*|download)(?=\s|$)/iu.test(txt);
      const isNamedZip = !isGithubWebLink && el.tagName === "A" && /[\w.-]+\.zip\b/iu.test(txt);
      if (isArtifactHref || isDownloadBtn || isNamedZip) {
        seenEl.add(el);
        candidates.push({ el, href, dlAttr, txt });
      }
    }
    const promised = promisedZipNames(lastTurn.innerText || lastTurn.textContent || "");
    if (!candidates.length) return { uploaded: [], failedErrors: promised.map(
      (name) => `Fi?ierul ${name} este men?ionat, dar controlul de desc?rcare lipse?te din r?spuns`) };

    const uploaded = [];
    const failedErrors = [];
    const uploadedNames = new Set();
    for (const cand of candidates.slice(0, 20)) {
      try {
        if (!validTurn()) throw new Error("Tura originală s-a schimbat");
        if (historical && Array.isArray(historical.verifiedFiles)) {
          const hint=cand.dlAttr || cand.txt.match(/([\w.-]+\.(?:zip|tar\.gz|tgz|json|patch|diff|pdf|docx?|xlsx?|pptx?|csv|png|jpe?g|txt|md))\b/i)?.[1];
          const prior=hint && historical.verifiedFiles.find(a=>a.name===sanitizeFilename(hint));
          if (prior) {
            uploaded.push(prior.id); uploadedNames.add(prior.name.toLowerCase());
            continue;
          }
        }
        if (historical && cand.href && !/^(?:blob:https:\/\/chatgpt\.com\/|sandbox:|https:\/\/(?:[A-Za-z0-9-]+\.)*oaiusercontent\.com\/|https:\/\/chatgpt\.com\/(?:backend-api\/)?estuary\/content)/i.test(cand.href))
          throw new Error("URL de artefact istoric neacceptat");
        let bytes = null;
        let fname = cand.dlAttr || "";
        let downloadError = "";
        if (cand.href && (cand.href.startsWith("blob:") || cand.href.startsWith("https://"))) {
          try {
            const r = await fetch(cand.href, { credentials: "include", signal: AbortSignal.timeout(30000) });
            if (r.ok && !(historical && /text\/html/i.test(r.headers?.get("content-type")||"") &&
                !/\.html?(?:$|[?#])/i.test(cand.href))) {
              bytes = new Uint8Array(await r.arrayBuffer());
              if (!fname) fname = cand.href.split("?")[0].split("/").pop();
            }
          } catch (err) {
            if (!historical) throw err;
            downloadError="Fișierul nu poate fi citit direct";
          }
        }
        if (!bytes) {
          const labelZip = cand.txt.match(/([\w.-]+\.zip)(?=\W|$)/iu);
          const expectedName = cand.dlAttr || labelZip?.[1] || (promised.length === 1 ? promised[0] : "");
          const armed = await new Promise((resolve) => {
            const timer = setTimeout(() => resolve({ ok: false, error: "Watch arm timeout" }), 5000);
            chrome.runtime.sendMessage({ type: "NEXUS_WATCH_DOWNLOAD", conversation_url: location.href,
              expected_url: cand.href, expected_name: expectedName }, (resp) => {
              clearTimeout(timer); resolve(resp || { ok: false, error: "Watch arm failed" });
            });
          });
          if (!armed.ok || !armed.watch_id) throw new Error(armed.error || "Urmărire descărcare indisponibilă");
          if (!validTurn()) throw new Error("Tura originală s-a schimbat");
          cand.el.click();
          const dlInfo = await new Promise((resolve) => {
            const timer = setTimeout(() => resolve({ ok: false, error: "Download timeout" }), 35000);
            chrome.runtime.sendMessage({ type: "NEXUS_WAIT_DOWNLOAD", watch_id: armed.watch_id }, (resp) => {
              clearTimeout(timer); resolve(resp || { ok: false, error: "Download failed" });
            });
          });
          if (dlInfo && dlInfo.ok && dlInfo.url) {
            if (historical && !/^(?:blob:https:\/\/chatgpt\.com\/|https:\/\/(?:[A-Za-z0-9-]+\.)*oaiusercontent\.com\/|https:\/\/chatgpt\.com\/(?:backend-api\/)?estuary\/content)/i.test(dlInfo.url))
              throw new Error("URL de descărcare istoric neacceptat");
            if (!fname) fname = dlInfo.filename || dlInfo.url.split("?")[0].split("/").pop();
            const fetched = await new Promise((resolve) => {
              const timer = setTimeout(() => resolve({ ok: false }), 45000);
              chrome.runtime.sendMessage({ type: "NEXUS_FETCH_BYTES", url: dlInfo.url }, (resp) => { clearTimeout(timer); resolve(resp || { ok: false }); });
            });
            if (fetched && fetched.ok && fetched.content_b64) {
              const bin = atob(fetched.content_b64);
              bytes = new Uint8Array(bin.length);
              for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
            } else downloadError = fetched?.error || `Fetch eșuat (${fetched?.status || "fără status"})`;
          }
          else downloadError = dlInfo?.error || "Descărcarea nu a fost observată în fila agentului";
        }
        if (!bytes || !bytes.length) {
          failedErrors.push(`${fname || cand.txt || "artefact gol"}: ${downloadError || "fișier gol"}`);
          continue;
        }
        const labelZip = cand.txt.match(/([\w.-]+\.zip)(?=\W|$)/iu);
        if (labelZip) fname = labelZip[1];
        else if (promised.length === 1 && (!fname || !/\.zip$/i.test(fname))) fname = promised[0];
        if (historical && (!fname || !fname.includes("."))) {
          const hint=cand.txt.match(/([\w.-]+\.(?:zip|tar\.gz|tgz|json|patch|diff|pdf|docx?|xlsx?|pptx?|csv|png|jpe?g|txt|md))\b/i);
          if (!hint) throw new Error("Numele original al fișierului nu este verificabil");
          fname=hint[1];
        }
        if (!fname || !fname.includes(".")) {
          const hint = cand.txt.replace(/^(?:descarc\S*|download)\s+/iu, "").trim();
          fname = sanitizeFilename(hint ? `${hint}.zip` : `${missionId}-artifact.zip`);
        } else {
          fname = sanitizeFilename(fname, `${missionId}-artifact.zip`);
        }
        if (!validTurn()) throw new Error("Tura originală s-a schimbat");
        const sha = await sha256Hex(bytes);
        statusLbl.textContent = `Salvez artefact ${fname}...`;
        const res = await apiJson("/api/artifact/ingest", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            mission_id: missionId,
            name: fname,
            content_b64: bytesToBase64(bytes),
            sha256: sha,
            source_agent: role || "BROWSER",
            attempt_id: attemptId,
            conversation_url: location.href,
            ...(historical ? {historical:true,msg_id:expectedMsgId,prompt:historical.prompt} : {}),
          }),
        });
        if (res && res.ok) { uploaded.push(res.artifact_id); uploadedNames.add(fname.toLowerCase()); }
        else failedErrors.push(fname || "ingest eșuat");
      } catch (e) {
        failedErrors.push((e && e.message) || cand.txt || "eroare descărcare");
      }
    }
    for (const name of promised) {
      if (!uploadedNames.has(name.toLowerCase())) failedErrors.push(`ZIP promis f?r? transfer verificat: ${name}`);
    }
    if (candidates.length > 20) failedErrors.push("Peste 20 de artefacte ?n r?spuns; verificare manual? necesar?");
    return { uploaded, expectedCount: candidates.length, failedErrors };
  }

  function normalizePrompt(value) {
    return String(value || "").replace(/[\u200B-\u200D\u2060\uFEFF]+/gu, "").replace(/\s+/gu, " ").trim();
  }

  function sentTurn(text, deliveryId = "") {
    const turns = allMessages();
    const index = turns.findLastIndex((node) => messageRole(node) === "user");
    if (index < 0) return null;
    const user = turns[index];
    const normBody = normalizePrompt(extractMessageText(user));
    const tag = deliveryId ? `[NEXUS delivery: ${deliveryId}]` : "";
    const hasText = Boolean(normalizePrompt(text));
    const matched = hasText
      ? userNodeMatchesPrompt(user, text)
      : Boolean(tag && normBody.endsWith(tag));
    if (!matched) return null;
    const previous = turns[index - 1];
    const reply = turns.at(-1);
    return {
      previousId: messageRole(previous) === "assistant" ? messageId(previous) : "",
      reply: turns.length > index + 1 ? reply : null,
    };
  }

  // Read-only reconciliation: only one exact prompt, exactly one assistant reply
  // before the next user turn. Never use an unrelated newer response.
  function historicalTurn(prompt, deliveryId, check = {}) {
    check.reason = "NOT_VISIBLE";
    if (!prompt || !deliveryId) return null;
    const tag = `[NEXUS delivery: ${deliveryId}]`;
    const expectedPrompt = `${prompt.trim()}\n\n${tag}`;
    const expected = normalizePrompt(expectedPrompt);
    const turns = allMessages();
    const indices = [];
    for (let i = 0; i < turns.length; i++) {
      const n = turns[i];
      if (messageRole(n) !== "user" || !visible(n)) continue;
      if (userNodeMatchesPrompt(n, expectedPrompt)) {
        indices.push(i);
      } else {
        const body = normalizePrompt(extractMessageText(n));
        // A long report may be split across several text spans. Require the
        // complete normalized prompt AND marker, never the ID alone.
        const full = check.report && body !== expected ? normalizePrompt(n.innerText) : "";
        if (body.includes(tag) || full.includes(tag)) check.reason = "PROMPT_MISMATCH";
      }
    }
    if (indices.length > 1 || (indices.length && check.reason === "PROMPT_MISMATCH")) {
      check.reason = "DUPLICATE";
      return null;
    }
    if (!indices.length) return null;
    const i = indices[0];
    const replies = [];
    for (let j = i + 1; j < turns.length && messageRole(turns[j]) !== "user"; j++) {
      if (messageRole(turns[j]) === "assistant") replies.push(turns[j]);
    }
    const dotMode = typeof isDotPage === "function" && isDotPage();
    if (dotMode) {
      if (!replies.length || !visible(replies.at(-1))) {
        check.reason = "NO_REPLY";
        return null;
      }
    } else if (replies.length !== 1 || !visible(replies[0])) {
      check.reason = replies.length > 1 ? "MULTIPLE_REPLIES" : "NO_REPLY";
      return null;
    }
    const reply = dotMode ? replies.at(-1) : replies[0];
    const msgId = messageId(reply);
    const prevMsgId = messageRole(turns[i-1]) === "assistant" ? messageId(turns[i-1]) : "";
    const text = extractMessageText(reply);
    if (!msgId || msgId === prevMsgId || !text) { check.reason = "NO_ID"; return null; }
    check.reason = "STABILIZING";
    return { reply, msgId, prevMsgId, text };
  }

  function historicalEvidence(prompt, deliveryId, check = {}) {
    if (screenBusy()) { check.reason = "BUSY"; return null; }
    const turn = historicalTurn(prompt, deliveryId, check);
    if (!turn) return null;
    if (!lastTurnHasCopyButton(turn.reply) && !(typeof isDotPage === "function" && isDotPage())) { check.reason = "NO_COPY"; return null; }
    // Read exact historical text first. The worker recovery path can then
    // retrieve verified files from this turn without sending another prompt.
    const filesPending = [...turn.reply.querySelectorAll("a, button")].some(el => {
      const href = el.getAttribute("href") || "";
      const label = (el.innerText || el.textContent || "").trim();
      return (el.tagName === "A" && Boolean(el.hasAttribute?.("download"))) || /^(blob:|sandbox:)|oaiusercontent|\/estuary\/content|\.(zip|tar\.gz|tgz|json|patch|diff|pdf|docx?|xlsx?|pptx?|csv|png|jpe?g|txt|md)(?:$|[?#])/i.test(href) || /^(descarcă|download)\b/i.test(label);
    });
    if (filesPending && check.report) { check.reason = "FILES"; return null; }
    turn.filesPending = filesPending;
    return turn;
  }

  function latestUserDelivery() {
    const users = allUserMessages();
    const user = users.at(-1);
    if (!user) return "";
    return normalizePrompt(extractMessageText(user)).match(/\[NEXUS delivery: ([A-Za-z0-9_-]+)\]$/)?.[1] || "";
  }

  function deliverySuperseded(deliveryId) {
    const users = allUserMessages().filter(visible);
    const tag = `[NEXUS delivery: ${deliveryId}]`;
    const idx = users.findIndex((n) => normalizePrompt(extractMessageText(n)).endsWith(tag));
    if (idx === -1 || idx >= users.length - 1) return false;
    return users.slice(idx + 1).some((n) => Boolean(normalizePrompt(extractMessageText(n))));
  }

  function findNotSentRetryButton(deliveryId) {
    if (!deliveryId) return null;
    const tag = `[NEXUS delivery: ${deliveryId}]`;
    const users = allUserMessages();
    const userNode = [...users].reverse().find((n) => {
      const txt = normalizePrompt(extractMessageText(n));
      return txt.includes(tag);
    });
    if (!userNode) return null;
    const isRetryBtn = (el) =>
      visible(el) && enabled(el) &&
      /^(?:retry|reîncearcă|reincearca)$/i.test((el.innerText || el.textContent || el.getAttribute?.("aria-label") || "").trim());
    if (isDotPage()) {
      const turns = allMessages();
      if (turns.at(-1) !== userNode || !normalizePrompt(extractMessageText(userNode)).endsWith(tag)) return null;
      // Dot renders the delivery status beside the bubble, sometimes as plain spans.
      for (let row = userNode, depth = 0; row && depth < 6; row = row.parentElement, depth++) {
        const status = row.nextElementSibling;
        if (!status || userNode.contains(status) || turns.some(n => n !== userNode && (row.contains(n) || status.contains(n)))) continue;
        if (!/^(?:not sent|netrimis)\s*[·•.\-]?\s*(?:retry|reîncearcă|reincearca)$/i.test(normalizePrompt(status.innerText || ''))) continue;
        const buttons = [...status.querySelectorAll('button, [role="button"], a, span')].filter(isRetryBtn);
        const targets = buttons.filter(el => !buttons.some(child => child !== el && el.contains(child)));
        if (targets.length === 1) return targets[0];
      }
    }
    let root = userNode;
    for (let d = 0; d < 5 && root; d++, root = root.parentElement) {
      const msgCount = root.querySelectorAll?.(ANY_MSG_CONTAINER_SELECTOR)?.length || 0;
      if (msgCount > 1) break;
      const scopes = [root, root.nextElementSibling].filter(Boolean);
      for (const scope of scopes) {
        if ((scope.querySelectorAll?.(ANY_MSG_CONTAINER_SELECTOR)?.length || 0) > (scope === root ? 1 : 0)) continue;
        const txt = (scope.innerText || scope.textContent || "").trim();
        if (!/\b(?:not sent|netrimis)\b/i.test(txt)) continue;
        const btn = [...scope.querySelectorAll('button, [role="button"], a')].find(isRetryBtn);
        if (btn) return btn;
      }
    }
    return null;
  }

  async function sendHeartbeat(stage, missionId, deliveryId = "") {
    try {
      const observation = await apiJson(
        `/api/autopilot/poll?url=${encodeURIComponent(location.href)}&heartbeat=1&${guardQuery(observeGuard(normalizeConversationUrl(location.href)))}&stage=${encodeURIComponent(stage || "")}&mission_id=${encodeURIComponent(missionId || "")}&delivery_id=${encodeURIComponent(deliveryId)}${diagnosticParam()}`
      );
      livePreviewEnabled = observation?.live_preview === true;
      return observation;
    } catch (_) { livePreviewEnabled = false; return null; }
  }

  // Only a desktop-operator authorization can request a stop. Never stop a
  // different turn, click a dialog, or infer cancellation from a missing control.
  function exactStopButton(text, deliveryId) {
    if (!text || !deliveryId || hasBlockingDialog() || isConversationLimitReached()) return null;
    const expected = normalizePrompt(`${text.trim()}\n\n[NEXUS delivery: ${deliveryId}]`);
    const users = allUserMessages();
    const matches = users.filter(n => visible(n) && normalizePrompt(extractMessageText(n)) === expected);
    if (matches.length !== 1 || matches[0] !== users.at(-1)) return null;
    const buttons = [...document.querySelectorAll(STOP_SELECTOR)].filter(b =>
      enabled(b) &&
      !b.getAttribute?.("data-composer-voice-start") &&
      !b.getAttribute?.("data-dictation-button") &&
      !b.closest?.(`${ANY_MSG_CONTAINER_SELECTOR}, #nexus-v09-bar`)
    );
    return buttons.length === 1 ? buttons[0] : null;
  }

  async function applyOperatorStop(offer, text, missionId, deliveryId, statusLbl) {
    if (!offer || offer.mid !== missionId || offer.aid !== deliveryId || !offer.request_id || Date.now()/1000 >= offer.expires || !exactStopButton(text, deliveryId)) return false;
    const url = location.href;
    const body = {mission_id:missionId, attempt_id:deliveryId, request_id:offer.request_id, conversation_url:url};
    const post = (path, data) => apiJson(path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});
    // Claim commits a persistent uncertainty fence BEFORE any click. Lost
    // permission response means no click, no retry and no auto-promoted result.
    let claim;
    try { claim = await post('/api/brain/stop_claim',body); }
    catch (_) { throw new Error('OPERATOR_STOP: confirmarea permisului s-a pierdut; verificare manuală.'); }
    if (!claim?.ok) return false;
    let outcome = 'NOT_CLICKED';
    const stop = location.href === url && Date.now()/1000 < offer.expires ? exactStopButton(text, deliveryId) : null;
    if (stop) {
      try {
        stop.click();
        outcome = 'CLICKED_UNCONFIRMED';
        statusLbl.textContent = 'Stop individual solicitat · verific semnalul';
        await sleep(2000);
        if (location.href === url && latestUserDelivery() === deliveryId && !isGenerating()) outcome = 'STOP_SIGNAL_GONE';
      } catch (_) { /* no repeat click */ }
    }
    try { await post('/api/brain/stop_ack',{...body,outcome}); } catch (_) {}
    throw new Error('OPERATOR_STOP: '+outcome+' · rezultat nevalidat; fără retransmitere.');
  }

  // Only visible answer prose of the exact current delivery, never reasoning UI,
  // never used to determine completion. Disabled unless the operator opts in.
  function visibleAnswerPreview(text, deliveryId) {
    if (!isGenerating() || isReconnectingOrReasoning() || hasBlockingDialog()) return null;
    const turn = historicalTurn(text, deliveryId);
    if (!turn || turn.reply !== latestAssistant()) return null;
    let blocks = [...(turn.reply.querySelectorAll?.('.markdown') || [])].filter(n => visible(n) && !n.closest?.('[data-testid*="thinking"], [data-testid*="reasoning"], [hidden], [aria-hidden="true"]'));
    if (!blocks.length) {
      blocks = [...(turn.reply.querySelectorAll?.('[data-response-body], [data-markdown-copy="contents"]') || [])].filter(n => visible(n) && !n.closest?.('[data-testid*="thinking"], [data-testid*="reasoning"], [data-markdown-copy="exclude"], [hidden], [aria-hidden="true"]'));
    }
    const body = blocks.map(n => (n.innerText || '').trim()).filter(Boolean).join('\n').slice(-2000);
    return body ? {text: body, msg_id: turn.msgId} : null;
  }

  async function sendAndWaitForReply(text, statusLbl, attachments, missionId, deliveryId, recoveryOnly = false, boundPage = location.href, boundModel = null) {
    if (!deliveryId) throw new Error("Identificator de livrare NEXUS absent");
    const deliveryOrigin = normalizeConversationUrl(location.href);
    const prompt = `${text.trim()}\n\n[NEXUS delivery: ${deliveryId}]`;
    const intentKey = `nexus_sent:${location.pathname}:${deliveryId}`;
    const telemetry = {
      stages: [],
      signals: {},
      deliveryState: DELIVERY_STATES.NOT_ATTEMPTED,
      origin: deliveryOrigin,
      elapsed_ms: 0,
      reason: "",
    };
    const markStage = (s) => {
      if (!telemetry.stages.length || telemetry.stages[telemetry.stages.length - 1].stage !== s) {
        telemetry.stages.push({ stage: s, ts: Date.now() });
      }
    };

    let protectedModel = boundModel;
    let recoverOnly = recoveryOnly;
    let submitAttempted = false;
    if (missionId !== deliveryId && deliverySuperseded(deliveryId)) {
      telemetry.deliveryState = DELIVERY_STATES.DELIVERY_UNCERTAIN;
      throw new Error("DELIVERY_SUPERSEDED: un mesaj ulterior a înlocuit tura urmărită; nu asociez răspunsul nou celei vechi.");
    }
    if (verifyDeliveredTurn(prompt, deliveryId, deliveryOrigin)) {
      submitAttempted = true;
      telemetry.deliveryState = DELIVERY_STATES.DELIVERY_CONFIRMED;
      statusLbl.textContent = "Recuperez răspuns existent (fără retransmitere)...";
      markStage("PROMPT_RECOVERED");
    } else {
      if (recoveryOnly || sessionStorage.getItem(intentKey) || sentTurn(text)) {
        // The click may have reached ChatGPT even when the bridge could not
        // observe the resulting turn. Never resend; recover by the same ID.
        recoverOnly = true;
        submitAttempted = true;
        telemetry.deliveryState = DELIVERY_STATES.DELIVERY_UNCERTAIN;
        statusLbl.textContent = "Livrare incertă; verific aceeasi trimitere fără duplicare...";
        markStage("PROMPT_RECOVERY_PENDING");
      } else {
        await activateTab();
        const initial = observeGuard(normalizeConversationUrl(boundPage), boundModel);
        if (!initial.admitted) throw new Error("PRE_SEND_BUSY: NX220 " + initial.block_reason);
        protectedModel = initial.model;
        if (normalizeConversationUrl(location.href) !== deliveryOrigin) {
          throw new Error("PRE_SEND_BUSY: conversația s-a schimbat înainte de pregătire.");
        }
        // Never overwrite an operator's draft or interrupt an ongoing turn.
        if (screenBusy() || (composerText() && !composerDraftMatches(composerText(), prompt, findComposer()))) {
          throw new Error("PRE_SEND_BUSY: chat ocupat sau draft al operatorului; nu am trimis nimic.");
        }
        if (attachments && attachments.length) {
          await attachFilesToChatGPT(attachments, statusLbl);
        }
        if (normalizeConversationUrl(location.href) !== deliveryOrigin ||
            screenBusy() || (composerText() && !composerDraftMatches(composerText(), prompt, findComposer()))) {
          throw new Error("PRE_SEND_BUSY: starea chatului s-a schimbat înainte de trimitere.");
        }
        let insertedOwnDraft = false;
        if (!composerDraftMatches(composerText(), prompt, findComposer())) {
          if (!setComposerText(prompt)) {
            throw new Error("Composer ChatGPT negăsit");
          }
          insertedOwnDraft = true;
          await sleep(500);
        }
        // Claim the SQLite permit only after draft + compatible Submit control are
        // verified, immediately before the single submit action.
        let permitGranted = true;
        let permitBlockReason = "";
        let intentClaimed = false;
        let requestedAt = null;
        let clickAttempted = false;
        let sendDiagnostic = { code: "SEND_UNKNOWN", deliveryState: DELIVERY_STATES.NOT_ATTEMPTED };
        const sendFence = {
          beforeClick: async () => {
            sessionStorage.setItem(intentKey, "permit-requested");
            requestedAt = performance.now();
            const permit = await apiJson("/api/autopilot/send_intent", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ delivery_id: deliveryId, mission_id: missionId, conversation_url: location.href, guard:guardPacket(observeGuard(deliveryOrigin,protectedModel),deliveryId) }),
            });
            if (!permit?.ok) {
              sessionStorage.removeItem(intentKey);
              throw new Error(permit?.error || "Permisiunea de trimitere nu a fost confirmată");
            }
            if (!permit.granted || !negotiated(permit.guard) || permit.guard.epoch !== guardEpoch) {
              permitGranted = false;
              permitBlockReason = permit?.guard?.block_reason || permit?.guard?.reason || "DENIED";
              sessionStorage.removeItem(intentKey);
              return false;
            }
            intentClaimed = true;
            return true;
          },
          attempted: () => {
            clickAttempted = true;
            submitAttempted = true;
            telemetry.deliveryState = DELIVERY_STATES.SUBMIT_ATTEMPTED;
            sessionStorage.setItem(intentKey, "1");
          },
        };
        let sentOk = false;
        try {
          sentOk = await clickSendButton(
            prompt,
            (diagnostic) => { sendDiagnostic = diagnostic; },
            () => (requestedAt === null || performance.now()-requestedAt < 5000) && observeGuard(deliveryOrigin, protectedModel).admitted,
            sendFence
          );
        } catch (preClickErr) {
          if (!clickAttempted && insertedOwnDraft) clearComposerIfExact(prompt);
          throw preClickErr;
        }
        if (!permitGranted) {
          sessionStorage.removeItem(intentKey);
          if (insertedOwnDraft && !clickAttempted) {
            clearComposerIfExact(prompt);
          }
          telemetry.deliveryState = DELIVERY_STATES.NOT_ATTEMPTED;
          throw new Error(`PRE_SEND_BUSY: Permisiune refuzată (${permitBlockReason || "DENIED"}); niciun click executat`);
        } else if (!sentOk) {
          console.warn("[NEXUS] Send blocked", sendDiagnostic);
          statusLbl.textContent = "Trimitere blocată: " + (sendDiagnostic.code || "UNKNOWN");
          if (!intentClaimed && !clickAttempted) {
            if (insertedOwnDraft) clearComposerIfExact(prompt);
            telemetry.deliveryState = DELIVERY_STATES.NOT_ATTEMPTED;
            throw new Error(`PRE_SEND_BUSY: ${sendDiagnostic.code}; niciun click executat; ${JSON.stringify(sendDiagnostic)}`);
          }
          if (insertedOwnDraft && !clickAttempted) clearComposerIfExact(prompt);
          telemetry.deliveryState = DELIVERY_STATES.DELIVERY_UNCERTAIN;
          throw new Error(`RECOVERY_PENDING: ${sendDiagnostic.code}; stare incertă; fără retransmitere.`);
        } else {
          markStage("SUBMIT_ATTEMPTED");
          const afterClick = observeGuard(deliveryOrigin, protectedModel);
          if (!afterClick.admitted) telemetry.guard = afterClick.block_reason;
          statusLbl.textContent = "Trimitere inițiată · aștept confirmarea turei...";
        }
      }
    }

    const start = performance.now();
    // Active generation has priority over idle deadlines; absolute observation cap: 120 minutes.
    let stableSince = 0;
    let idleNoGenSince = 0;
    let lastHbTs = -Infinity;
    let lastSeen = "";
    let stableKey = "";
    let promptObserved = Boolean(verifyDeliveredTurn(prompt, deliveryId, deliveryOrigin));
    if (promptObserved) telemetry.deliveryState = DELIVERY_STATES.DELIVERY_CONFIRMED;
    const deadline = performance.now() + 7200000;
    // An orphaned attempt with no observed prompt never becomes a new send.
    let lastWaitLabel = "";
    let lastPreviewAt = -Infinity;
    let previewPending = false;
    let lastPreviewText = "";
    let stopOffer = null;
    let stopOfferSeen = "";
    let controlHalted = false;
    let notSentRetries = 0;
    let lastNotSentRetryAt = 0;
    const observeHeartbeat = (stage) => sendHeartbeat(stage, missionId, deliveryId).then((o) => {
      if (missionId !== deliveryId && o?.operator_stop) stopOffer = o.operator_stop;
      if (o && (o.autopilot === false || (missionId !== deliveryId && o.control_paused === true))) {
        controlHalted = true;
      }
    });
    while (performance.now() < deadline) {
      await sleep(1000);
      // Readback always continues. Observations cannot acknowledge or replay a turn.
      const monitored = observeGuard(deliveryOrigin, protectedModel);
      if (!monitored.admitted && !telemetry.guard) telemetry.guard = monitored.block_reason;
      if (normalizeConversationUrl(location.href) !== deliveryOrigin) {
        telemetry.deliveryState = DELIVERY_STATES.DELIVERY_UNCERTAIN;
        markStage("DELIVERY_UNCERTAIN");
        const navErr = new Error("RECOVERY_PENDING: ORIGIN_CHANGED: conversația s-a schimbat în timpul livrării; fără retransmitere.");
        navErr.telemetry = telemetry;
        throw navErr;
      }
      if (isConversationLimitReached()) {
        if (!promptObserved) {
          telemetry.deliveryState = DELIVERY_STATES.DELIVERY_UNCERTAIN;
          markStage("DELIVERY_UNCERTAIN");
        }
        throw new Error("LIMITA_CHAT_ATINSA: Conversația a atins lungimea maximă permisă.");
      }
      const now = performance.now();
      if (stopOffer && stopOffer.request_id !== stopOfferSeen && missionId !== deliveryId) {
        const offer = stopOffer;
        if (exactStopButton(text, deliveryId)) {
          stopOfferSeen = offer.request_id;
          await applyOperatorStop(offer, text, missionId, deliveryId, statusLbl);
        }
      }
      if (deliverySuperseded(deliveryId)) {
        telemetry.deliveryState = DELIVERY_STATES.DELIVERY_UNCERTAIN;
        markStage("DELIVERY_UNCERTAIN");
        throw new Error("DELIVERY_SUPERSEDED: există o tură nouă; rezultatul nu poate fi atribuit automat.");
      }
      const confirmed = verifyDeliveredTurn(prompt, deliveryId, deliveryOrigin);
      const turn = confirmed ? { previousId: confirmed.previousId, reply: confirmed.reply } : null;
      if (confirmed) {
        telemetry.deliveryState = DELIVERY_STATES.DELIVERY_CONFIRMED;
        if (!promptObserved) {
          promptObserved = true;
          lastHbTs = now;
          markStage("DELIVERY_CONFIRMED");
          observeHeartbeat("PROMPT_OBSERVED");
        }
      } else {
        const liveState = classifyDeliveryState({
          attempted: submitAttempted || recoverOnly,
          expectedText: prompt,
          deliveryId,
          expectedOrigin: deliveryOrigin,
          timedOut: false,
        });
        telemetry.deliveryState = liveState;
        if (liveState === DELIVERY_STATES.DELIVERY_UNCERTAIN) {
          markStage("DELIVERY_UNCERTAIN");
        }
      }
      const cur = extractMessageText(turn?.reply);
      const curMsgId = messageId(turn?.reply);
      const prevMsgId = turn?.previousId || "";
      const generating = isGenerating();
      const isCoordinatorTurn = missionId === deliveryId;
      const evidence = completionEvidence(turn?.reply || null, isCoordinatorTurn);
      const hasCopy = evidence.hasCopy;
      const reconnectingOrReasoning = isReconnectingOrReasoning();
      const isNewTurn = Boolean(messageRole(turn?.reply) === "assistant" && (!curMsgId || curMsgId !== prevMsgId));

      if (generating || reconnectingOrReasoning) {
        markStage("GENERATION_ACTIVE");
      }
      if (now - lastHbTs >= 12000) {
        lastHbTs = now;
        const curStage = generating || reconnectingOrReasoning ? "GENERATION_ACTIVE" : "WAITING_COMPLETION";
        observeHeartbeat(curStage);
      }

      if (livePreviewEnabled && missionId !== deliveryId && generating && !reconnectingOrReasoning && !previewPending && now-lastPreviewAt >= 3000) {
        const preview = visibleAnswerPreview(text, deliveryId);
        if (preview && preview.text !== lastPreviewText) {
          lastPreviewAt = now;
          lastPreviewText = preview.text;
          previewPending = true;
          apiJson('/api/brain/live_preview', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({...preview, mission_id:missionId, attempt_id:deliveryId, conversation_url:location.href})})
            .catch(()=>{}).finally(()=>{previewPending=false;});
        }
      }
      if (reconnectingOrReasoning) {
        statusLbl.textContent = confirmed
          ? "Conexiune întreruptă / raționament activ, aștept..."
          : "Livrare incertă · reconectare activă, verific fără retransmitere...";
      }

      telemetry.signals = {
        generating,
        hasCopy,
        reconnectingOrReasoning,
        isNewTurn,
        feedback: evidence.feedback,
        composerReady: evidence.ready,
        decision: evidence.state,
        confidence: evidence.confidence,
        deliveryState: telemetry.deliveryState,
        origin: deliveryOrigin,
      };
      if (controlHalted && !promptObserved && !generating) {
        telemetry.deliveryState = DELIVERY_STATES.DELIVERY_UNCERTAIN;
        markStage("DELIVERY_UNCERTAIN");
        const haltErr = new Error("RECOVERY_PENDING: STOP/PAUSE activ înainte de confirmarea livrării; fără retransmitere.");
        haltErr.telemetry = telemetry;
        throw haltErr;
      }
      const doneEnough = Boolean(confirmed) && evidence.complete && Boolean(turn?.reply) && !generating && !reconnectingOrReasoning;
      const label = generating || reconnectingOrReasoning
        ? "Generează / raționează · aștept"
        : doneEnough
          ? "Răspuns nou · verific stabilitatea"
          : confirmed
            ? "Tura confirmată · aștept finalizarea"
            : telemetry.deliveryState === DELIVERY_STATES.DELIVERY_UNCERTAIN
              ? "Livrare incertă · verific istoricul fără retrimitere"
              : "Aștept confirmarea livrării";
      if (label !== lastWaitLabel) { statusLbl.textContent = label; lastWaitLabel = label; }
      if (doneEnough && isNewTurn && cur) {
        const key = JSON.stringify([curMsgId, cur, evidence.stableMs]);
        if (key === stableKey) {
          if (!stableSince) stableSince = now;
          if (now - stableSince >= evidence.stableMs) {
            markStage("COMPLETION_VERIFIED");
            markStage("RESPONSE_EXTRACTED");
            telemetry.elapsed_ms = Math.round(now - start);
            telemetry.reason = hasCopy ? "Copy de tură + generare oprită + stabil 3s" : "Feedback de tură + composer disponibil + stabil 8s";
            return { text: cur, msgId: curMsgId, prevMsgId, uncertain: false, deliveryState: DELIVERY_STATES.DELIVERY_CONFIRMED, telemetry };
          }
        } else {
          lastSeen = cur;
          stableKey = key;
          stableSince = now;
        }
      } else {
        stableKey = "";
        stableSince = 0;
        if (cur && isNewTurn) lastSeen = cur;
      }

      if (!generating && !reconnectingOrReasoning && (!doneEnough || !cur || !isNewTurn)) {
        if (!idleNoGenSince) idleNoGenSince = now;
        if (notSentRetries < 2 && now - lastNotSentRetryAt >= 5000 && !controlHalted) {
          const retryBtn = findNotSentRetryButton(deliveryId);
          if (retryBtn && observeGuard(deliveryOrigin, protectedModel).admitted) {
            notSentRetries++;
            lastNotSentRetryAt = now;
            idleNoGenSince = now;
            markStage("NOT_SENT_RETRY");
            statusLbl.textContent = `Retrimit mesaj netrimis (Retry ${notSentRetries}/2)...`;
            retryBtn.click();
            continue;
          }
        }
        // A visible Coordinator report may sit idle between reasoning phases.
        // Recovery-only checks allow 75s so 60s ChatGPT latency never cuts off prematurely.
        const isWorkerTurn = missionId !== deliveryId;
        const observedReport = turn && !isWorkerTurn && /^(REP|SYNC)-/.test(deliveryId);
        const observedDot = Boolean(isWorkerTurn && isDotPage() && (turn || (submitAttempted && !recoverOnly)));
        const idleLimit = recoverOnly && !turn ? 75000 : (observedDot || (isWorkerTurn && (turn || (submitAttempted && !recoverOnly)))) ? 900000 : observedReport ? 180000 : 120000;
        if (now - idleNoGenSince >= idleLimit) {
          telemetry.elapsed_ms = Math.round(now - start);
          if (cur && isNewTurn) {
            telemetry.reason = "Text modificat fără buton Copy (semnale insuficiente)";
            return {
              text: cur,
              msgId: curMsgId,
              prevMsgId,
              uncertain: true,
              deliveryState: telemetry.deliveryState,
              uncertainReason: `Semnale insuficiente de finalizare după ${idleLimit / 1000}s fără generare.`,
              telemetry,
            };
          }
          telemetry.deliveryState = DELIVERY_STATES.DELIVERY_UNCERTAIN;
          markStage("DELIVERY_UNCERTAIN");
          const idleErr = new Error("RECOVERY_PENDING: fără răspuns nou verificabil în perioada idle; nu retransmit.");
          idleErr.telemetry = telemetry;
          throw idleErr;
        }
      } else {
        idleNoGenSince = 0;
      }
    }
    telemetry.deliveryState = DELIVERY_STATES.DELIVERY_UNCERTAIN;
    markStage("DELIVERY_UNCERTAIN");
    const capErr = new Error(recoverOnly
      ? "RECOVERY_PENDING: trimiterea existentă nu a putut fi confirmată; promptul nu a fost retransmis pentru a evita duplicatele."
      : "RECOVERY_PENDING: timeout așteptare răspuns nou ChatGPT (120m; fără retransmitere)");
    capErr.telemetry = telemetry;
    throw capErr;
  }

  async function submitWorkerResult(api, payload) {
    let last;
    for (let i = 0; i < 3; i++) {
      try {
        return await api("/api/worker/result", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      } catch (err) {
        last = err;
        if (i < 2) await sleep(1000 * (i + 1));
      }
    }
    throw new Error(`RESULT_TRANSPORT_PENDING: ${last?.message || "bridge indisponibil"}`);
  }

  function coordinatorReceiptLabel(reply) {
    if (!reply?.ok) return reply?.error || "Eroare";
    const decision = reply.decision;
    if (decision && typeof decision.message === "string" && decision.message.trim()) {
      return (reply.deduplicated ? "Deja recepționat · " : "") + decision.message;
    }
    const added = Array.isArray(reply.added) ? reply.added.length : (reply.parsed || 0);
    const skipped = Array.isArray(reply.skipped) ? reply.skipped.length : 0;
    return `Recepționat · ${added} noi · ${skipped} existente`;
  }

  async function deliverReportReply(api, reportId, text) {
    const post = (path, body) => api(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const saved = await post("/api/coordinator/ingest", { text, dedup: true, report_id: reportId, structured_only: true, ...(typeof location !== "undefined" ? { conversation_url: location.href } : {}) });
    if (!saved?.ok) throw new Error(saved?.error || "Deciziile Coordonatorului nu au fost salvate");
    const ack = await post("/api/autopilot/report_ack", { report_id: reportId, require_saved_reply: true });
    if (!ack?.ok) throw new Error(ack?.error || "Confirmarea raportului a eșuat");
    return saved;
  }

  function simpleHash(str) {
    let h = 0;
    for (let i = 0; i < str.length; i++) {
      h = ((h << 5) - h + str.charCodeAt(i)) | 0;
    }
    return String(h) + ":" + str.length;
  }

  // Bind the new tab to one server-issued rotation. Ordinary project pages
  // have no such context and must remain entirely operator-controlled.
  function rotationURL() {
    return location.origin + location.pathname.replace(/\/$/, "");
  }

  async function rotationRPC(type, data = {}) {
    let timer;
    const response = await Promise.race([chrome.runtime.sendMessage({type, ...data}),
      new Promise((_,reject)=>{timer=setTimeout(()=>reject(new Error("Rotation RPC timeout")),8000);})])
      .finally(()=>clearTimeout(timer));
    if (!response?.ok) throw new Error(response?.error || "Confirmarea filei lipsește.");
    return response;
  }

  async function rotationPost(action, data) {
    if (data.page_url && data.page_url === data.project_url) {
      data.guard = guardPacket(observeGuard(data.page_url,null,true),data.action_id);
    }
    const result = await apiJson("/api/chat/" + action, {
      method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(data)
    });
    if (!result?.ok) throw new Error(result?.error || "Transfer neconfirmat.");
    return result;
  }

  function rotationBlank(project, expected = "") {
    if (rotationURL() !== project || screenBusy() || allMessages().some(visible)) return false;
    const editor = findComposer();
    if (!editor || !enabled(editor) || normalizePrompt(composerText()) !== normalizePrompt(expected)) return false;
    const scope = editor.closest("form") || editor.parentElement;
    if (scope?.querySelector?.('input[type="file"]')?.files?.length) return false;
    return !scope?.querySelector?.('[data-testid*="attachment-preview"], [data-testid*="file-preview"], [data-testid*="remove-file"], [data-testid*="remove-attachment"], [data-file-id]');
  }

  function rotationObserved(record, state) {
    const url = rotationURL();
    if (url === record.old_url || !url.startsWith(record.project_url.slice(0, -8) + "/c/")
        || isConversationLimitReached()) return null;
    const turns = allMessages().filter(visible);
    if (!turns.length || turns.length>2 || messageRole(turns[0])!=="user") return null;
    const expected=normalizePrompt(state.prompt), id=messageId(turns[0]);
    if (!id || !expected || (normalizePrompt(extractMessageText(turns[0]))!==expected &&
                              normalizePrompt(turns[0].innerText)!==expected)) return null;
    return {user_msg_id:id,prompt:state.prompt,new_url:url};
  }

  function rotationProof(record, state) {
    const observed=rotationObserved(record,state);
    if (!observed || screenBusy()) return null;
    const turns=allMessages().filter(visible);
    if (turns.length!==2 || messageRole(turns[1])!=="assistant") return null;
    const reply=turns[1], id=messageId(reply);
    if (!id || id===observed.user_msg_id || normalizePrompt(extractMessageText(reply))!==state.ack) return null;
    const ev=completionEvidence(reply);
    if (!ev.complete || ev.active) return null;
    return {...observed,msg_id:id,reply:state.ack,stableMs:ev.stableMs};
  }

  const ROTATION_MENU_SELECTOR='button[aria-haspopup="menu"], button[data-testid*="history-item-menu"], button[data-testid*="conversation-options"]';

  function rotationLinkTitle(link) {
    const label=link?.querySelector?.('[data-testid="history-item-title"]') || link;
    return String(label?.innerText||label?.textContent||"").trim();
  }

  function isOwnedConversationRow(row, link, button, prior) {
    if (!row || !link || !button || row === link) return false;
    if (row.isConnected === false || link.isConnected === false || button.isConnected === false) return false;
    if (!enabled(button)) return false;
    const links=[...(row.querySelectorAll?.('a[href]')||[])];
    if (links.length!==1 || links[0]!==link) return false;
    const btnTestId=String(button.getAttribute?.("data-testid")||"");
    const btnLabel=String(button.getAttribute?.("aria-label")||"").trim();
    const rowRole=String(row.getAttribute?.("role")||"").toLowerCase();
    const rowAria=String(row.getAttribute?.("aria-label")||"").trim();
    const rowTestId=String(row.getAttribute?.("data-testid")||"");
    const rowTag=String(row.tagName||"").toUpperCase();
    const explicitAction=/(?:^|-)history-item-menu(?:$|-)|(?:^|-)conversation-options(?:$|-)/i.test(btnTestId) ||
      /^(?:ac[țt]iuni pentru conversa[țt]ie|conversation\s*(?:options|actions)|chat\s*(?:options|actions))$/iu.test(btnLabel);
    const explicitRow=(rowRole==="group" && (!rowAria || !prior || rowAria===prior)) ||
      rowTag==="LI" || /^history-item(?:-|$)/i.test(rowTestId);
    return explicitRow && explicitAction;
  }

  function rotationRowAndMenu(link, prior) {
    let row=link?.parentElement;
    for(let i=1; row && i<6; i++,row=row.parentElement) {
      const links=[...(row.querySelectorAll?.('a[href]')||[])];
      if (links.length!==1 || links[0]!==link) break;
      const buttons=[...(row.querySelectorAll?.(ROTATION_MENU_SELECTOR)||[])].filter(enabled);
      if(buttons.length===1) {
        if (isOwnedConversationRow(row, link, buttons[0], prior)) return {row,button:buttons[0]};
        continue;
      }
      if(buttons.length>1) break;
    }
    return null;
  }

  // Supported visible UI only; never use private network endpoints. The exact
  // new conversation link must be unique in the sidebar (or unanimous across
  // duplicate sidebar views for the same conversation ID), not message content.
  function rotationTitleLink(page) {
    const cid=page.split("/").at(-1);
    const links=[...document.querySelectorAll('nav a[href], aside a[href], a[data-testid^="history-item"]')].filter(a=>{
      if (!visible(a) || a.closest(ANY_MSG_CONTAINER_SELECTOR)) return false;
      try {
        const u=new URL(a.getAttribute("href"),location.origin);
        const path=u.pathname.replace(/\/$/,"");
        return u.origin===location.origin && (u.origin+path===page || path==="/c/"+cid);
      } catch (_) {return false;}
    });
    if (!links.length) return null;
    if (links.length===1) return links[0];
    const titles=links.map(rotationLinkTitle);
    if (!titles[0] || titles.some(t=>t!==titles[0])) return null;
    return links.find(a=>Boolean(rotationRowAndMenu(a,titles[0]))) || links[0];
  }

  function rotationTitle(page) {
    const link=rotationTitleLink(page);
    return link ? rotationLinkTitle(link) : "";
  }

  async function rotationRename(page,title,authorize) {
    const same=()=>rotationURL()===page && !isGenerating() && !isReconnectingOrReasoning() &&
      !composerText();
    if (rotationTitle(page)===title) return true;
    if (!same() || hasBlockingDialog()) return false;
    const link=rotationTitleLink(page);
    if (!link) return false;
    const prior=rotationTitle(page);
    if (!prior) return false;
    const found=rotationRowAndMenu(link,prior);
    const row=found?.row, button=found?.button;
    const ownershipIntact=()=>{
      if (!same() || rotationTitle(page)!==prior) return false;
      const curLink=rotationTitleLink(page);
      if (!curLink || curLink!==link) return false;
      const cur=rotationRowAndMenu(curLink,prior);
      return Boolean(cur && cur.row===row && cur.button===button && enabled(button) &&
        row.isConnected!==false && link.isConnected!==false && button.isConnected!==false);
    };
    if(!button || !ownershipIntact() || !await authorize() || !ownershipIntact()) return false;
    const menus=()=>[...document.querySelectorAll('[role="menu"]')].filter(visible);
    if(menus().length) return false; // Do not touch the operator's menu.
    const initialControl=button.getAttribute("aria-controls")||button.getAttribute("aria-owns")||"";
    const resolveOwnedMenu=(expectedMenu, expectedOption, requireOption=true)=>{
      if (!ownershipIntact()) return null;
      const curControls=[button.getAttribute("aria-controls"),button.getAttribute("aria-owns")].filter(Boolean);
      const curControl=curControls[0]||"";
      if (initialControl && curControl!==initialControl) return null;
      if (button.getAttribute("aria-expanded")==="false") return null;
      const opened=menus();
      if (opened.length!==1) return null;
      const menu=opened[0];
      if (menu.isConnected===false) return null;
      if (expectedMenu && menu!==expectedMenu) return null;
      const bound=(menu.id && curControls.includes(menu.id)) || Boolean(row.contains?.(menu));
      if (!bound) return null;
      const options=[...menu.querySelectorAll('[role="menuitem"], button')].filter(x=>enabled(x) &&
        x.isConnected!==false &&
        /^(rename|redenumire|redenumește|redenumeste)$/iu.test(String(x.innerText||x.textContent||"").trim()));
      if (!requireOption) return {menu, option: options.length===1 ? options[0] : null};
      if (options.length!==1) return null;
      if (expectedOption && options[0]!==expectedOption) return null;
      return {menu, option: options[0]};
    };
    const isOwnedDialog=dlg=>{
      if (!dlg || dlg.isConnected===false || !visible(dlg)) return false;
      const heading=String(dlg.querySelector?.('h1,h2,h3,[role="heading"]')?.textContent||
        dlg.getAttribute?.("aria-label")||"").trim();
      if (!/^(rename|redenumire|redenumește|redenumeste)(?: (?:chat|conversation|conversația))?$/iu.test(heading)) return false;
      if (row.contains?.(dlg)) return true;
      const dlgId=dlg.getAttribute?.("id")||dlg.id;
      return Boolean(dlgId && [row.getAttribute?.("aria-controls"),row.getAttribute?.("aria-owns"),
          button.getAttribute?.("aria-controls"),button.getAttribute?.("aria-owns")].includes(dlgId));
    };
    const inputSelector='input:not([type]), input[type="text"]';
    const resolveOwnedEditor=(beforeDialogs, expectedScope, expectedInput, expectedVal)=>{
      if (!ownershipIntact()) return null;
      const liveDialogs=[...document.querySelectorAll('[role="dialog"], dialog[open]')].filter(x=>
        !beforeDialogs.includes(x) && isOwnedDialog(x));
      const scopes=[row, ...liveDialogs];
      const fields=scopes.flatMap(scope=>[...(scope?.querySelectorAll?.(inputSelector)||[])].filter(input=>
        enabled(input) && input.isConnected!==false && input.value===expectedVal).map(input=>({scope,input})));
      if (fields.length!==1) return null;
      const {scope, input}=fields[0];
      if (expectedScope && scope!==expectedScope) return null;
      if (expectedInput && input!==expectedInput) return null;
      return {scope, input};
    };
    let ownedMenu=null,ownedScope=null,ownedInput=null,beforeDialogs=[],verified=false;
    try {
    button.click();
    await sleep(250);
    const m1=resolveOwnedMenu(null,null);
    if(!m1) return false;
    ownedMenu=m1.menu;
    if(!await authorize()) {
      const stillMenu=resolveOwnedMenu(m1.menu,null,false);
      if(stillMenu) stillMenu.menu.dispatchEvent(new KeyboardEvent("keydown",{key:"Escape",bubbles:true}));
      return false;
    }
    const m2=resolveOwnedMenu(m1.menu,m1.option);
    if(!m2) {
      const stillMenu=resolveOwnedMenu(m1.menu,null,false);
      if(stillMenu) stillMenu.menu.dispatchEvent(new KeyboardEvent("keydown",{key:"Escape",bubbles:true}));
      return false;
    }
    beforeDialogs=[...document.querySelectorAll('[role="dialog"], dialog[open]')].filter(visible);
    m2.option.click();
    await sleep(250);
    const e1=resolveOwnedEditor(beforeDialogs,null,null,prior);
    if(!e1) return false;
    if(!await authorize()) return false;
    const e2=resolveOwnedEditor(beforeDialogs,e1.scope,e1.input,prior);
    if(!e2) return false;
    const {scope,input}=e2;
    ownedScope=scope; ownedInput=input;
    const setter=Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype,"value")?.set;
    if(!setter) return false;
    input.focus();
    if(!resolveOwnedEditor(beforeDialogs,scope,input,prior)) return false;
    setter.call(input,title);
    if(!resolveOwnedEditor(beforeDialogs,scope,input,title)) return false;
    input.dispatchEvent(new Event("input",{bubbles:true}));
    if(!resolveOwnedEditor(beforeDialogs,scope,input,title)) return false;
    input.dispatchEvent(new Event("change",{bubbles:true}));
    const e3=resolveOwnedEditor(beforeDialogs,scope,input,title);
    if(!e3) return false;
    const saves=[...e3.scope.querySelectorAll("button")].filter(x=>enabled(x) && x.isConnected!==false &&
      /^(save|rename|salvează|salveaza|redenumește|redenumeste)$/iu.test(String(x.innerText||x.textContent||"").trim()));
    if(saves.length===1) saves[0].click();
    else if(!saves.length) e3.input.dispatchEvent(new KeyboardEvent("keydown",{key:"Enter",code:"Enter",bubbles:true,cancelable:true}));
    else return false;
    await sleep(500);
    verified=rotationURL()===page && rotationTitle(page)===title;
    return verified;
    } finally {
      // Cancel only the ephemeral editor/menu proven still owned by this call,
      // never a recycled control, different operator draft, or arbitrary dialog.
      if(!verified && rotationURL()===page) {
        const cancel=el=>el.dispatchEvent(new KeyboardEvent("keydown",{key:"Escape",bubbles:true,cancelable:true}));
        const stillEditor=ownedInput && (
          resolveOwnedEditor(beforeDialogs,ownedScope,ownedInput,prior) ||
          resolveOwnedEditor(beforeDialogs,ownedScope,ownedInput,title)
        );
        if(stillEditor) cancel(stillEditor.input);
        const stillMenu=ownedMenu && resolveOwnedMenu(ownedMenu,null,false);
        if(stillMenu) cancel(stillMenu.menu);
      }
    }
  }

  function projectTransfer(status, done) {
    let sample=null,lastOpened="",retryAt=0,sendRetryAt=0,mapped="",unassignedPage="",unassignedUntil=0;
    const tokenKey="nexus_rotation_binding_v2";
    async function open(role, missionId) {
      const old=rotationURL();
      if(!role || lastOpened===old) return;
      if(!/^https:\/\/chatgpt\.com\/g\/g-p-[a-f0-9]{32}-nazera\/c\/[A-Za-z0-9_-]+$/.test(old)) {
        status("Limită · fila nu aparține unui proiect NAZERA verificat.");return;
      }
      if(guardNotices().length || sessionStorage.getItem(guardHold)) return;
      if(screenBusy() || !isConversationLimitReached() || Date.now()<retryAt) return;
      retryAt=Date.now()+15000;
      const result=await rotationPost("limit_reached",{role,conversation_url:old,mission_id:missionId||"",
        bridge_version:BRIDGE_VERSION,limit:"MAX_CONVERSATION_LENGTH"});
      if(rotationURL()!==old || !isConversationLimitReached() || guardNotices().length || sessionStorage.getItem(guardHold)) return;
      // Background reconfirms the exact pending rotation after its own waits,
      // immediately before create/navigation; begin is not an action permit.
      await rotationRPC("NEXUS_ROTATION_OPEN",result.rotation); // idempotent wake of exact binding
      lastOpened=old;
      status("Transfer în curs · am păstrat conversația veche.");
    }

    async function resume() {
      const page=rotationURL();
      let token="";
      try {token=sessionStorage.getItem(tokenKey)||"";} catch (_) {}
      if(!token && unassignedPage===page && Date.now()<unassignedUntil) return false;
      let tab;
      try {tab=await rotationRPC("NEXUS_ROTATION_CONTEXT",{resume_token:token});}
      catch(e) {
        // An unavailable rotation lookup cannot globally suppress regular
        // mapped tabs. Server pending fences and the project landing guard
        // still prevent work in unconfirmed handovers.
        if(token) throw e;
        unassignedPage=page;unassignedUntil=Date.now()+3000;return false;
      }
      if(page!==rotationURL()) return true;
      if(!tab.rotation) {sample=null;unassignedPage=page;unassignedUntil=Date.now()+15000;return false;}
      unassignedPage="";
      const r=tab.rotation;
      try {sessionStorage.setItem(tokenKey,r.binding);} catch (_) {
        status("Transfer · stocare filă indisponibilă.");return true;
      }
      const payload={...r,protocol:2,page_url:page};
      const rpc=(type,extra={})=>rotationRPC(type,{rotation_id:r.rotation_id,binding:r.binding,...extra});
      const post=(stage,extra={})=>rotationPost("rotation_context",{...payload,stage,...extra});
      const diagnostic=async code=>{
        status("Transfer "+r.role+" · "+code);
        try {await post("diagnostic",{code});} catch (_) {}
      };
      let state=await post("context");
      if(rotationURL()!==page) return true;
      if(!state.done && page===r.project_url) {
        if(state.legacy || tab.send_state==="attempted" || state.sent) {
          if(tab.send_state==="attempted" && state.intent && !state.legacy) await post("action_fenced");
          await diagnostic(state.legacy?"LEGACY_SEND_UNKNOWN":"SEND_ATTEMPT_UNKNOWN");
          return true; // no replay on ambiguous click, even with an intact draft
        }
        guardEpoch = negotiated(state.guard) ? state.guard.epoch : "";
        if(guardEpoch) observeGuard(page,null,true,positiveEvidence);
        if(!guardEpoch || !state.allowed) {status("Transfer suspendat prin control operațional.");return true;}
        const guard = observeGuard(r.project_url, null, true);
        if(!guard.admitted) {status("NX220 · "+guard.block_reason);return true;}
        if(Date.now()<sendRetryAt) return true;
        sendRetryAt=Date.now()+15000;
        if(tab.arm_count>=4) {await diagnostic("SEND_PRECLICK_LIMIT");return true;}
        if(!rotationBlank(page) && !rotationBlank(page,state.prompt)) {
          status("Aștept editorul sau păstrez ciorna operatorului.");return true;
        }
        if(rotationBlank(page)) {
          // Only the exact bound new tab may be focused, once; this makes
          // ProseMirror insertion reliable in a newly opened background tab.
          if(typeof document.hasFocus==="function" && !document.hasFocus()) {
            await rpc("NEXUS_ROTATION_ACTIVATE");
            await sleep(350);
          }
          if(!rotationBlank(page)) return true;
          const ready=await post("context");
          if(ready.allowed!==true || ready.done || ready.sent || ready.legacy ||
             ready.prompt!==state.prompt || !rotationBlank(page)) return true;
          if(!setComposerText(state.prompt)) {await diagnostic("SEND_INSERT_FAILED");return true;}
          await sleep(500);
        }
        if(!rotationBlank(page,state.prompt)) {await diagnostic("SEND_DRAFT_MISMATCH");return true;}
        await post("prepared");
        let nonce="",attempted=false,code="SEND_NOT_ARMED";
        try {
          const sent=await clickSendButton(state.prompt,d=>{code=d.code;},()=>rotationBlank(page,state.prompt) && observeGuard(page,guard.model,true).admitted,{
            beforeClick:async()=>{
              const permit=await rotationPost("rotation_intent",{...payload,stage:"arm",action_id:r.binding});
              if(!permit.granted || permit.prompt!==state.prompt || !rotationBlank(page,state.prompt)) return false;
              nonce=crypto.randomUUID();
              if((await rpc("NEXUS_ROTATION_ARM",{nonce})).granted!==true) return false;
              // ARM persisted the fence, not authority to click after its wait.
              // Revalidate the bound tab and then current server control.
              const current=await rotationRPC("NEXUS_ROTATION_CONTEXT",{resume_token:r.binding});
              if(current.send_state!=="attempted" || !current.rotation ||
                 ["rotation_id","binding","role","old_url","project_url"].some(k=>current.rotation[k]!==r[k]) ||
                 !rotationBlank(page,state.prompt)) return false;
              const checkStart=performance.now();
              const final=await post("context");
              return performance.now()-checkStart < 5000 && negotiated(final.guard) && final.guard.epoch===guardEpoch && final.allowed===true && !final.done && !final.sent && !final.legacy &&
                final.action_id===r.binding && final.prompt===state.prompt &&
                rotationBlank(page,state.prompt);
            },
            attempted:()=>{attempted=true;}
          });
          if(sent) observeGuard(page,guard.model,true);
          if(sent) status("Aștept tura și confirmarea identității "+r.role);
        } finally {
          if(nonce && !attempted) {
            // This live call knows click was never invoked; no inference from
            // an empty/unchanged editor or a timeout after attempted click.
            try {await rpc("NEXUS_ROTATION_DISARM",{nonce});} catch (_) {}
          }
          if(!attempted) await diagnostic(code);
        }
        return true;
      }
      if(!state.done) {
        const observed=rotationObserved(r,state);
        if(!observed) {sample=null;status("Aștept tura exactă a rolului "+r.role);return true;}
        await post("submitted",observed);
        const proof=rotationProof(r,state);
        if(!proof) {sample=null;status("Tura confirmată · aștept răspunsul exact "+r.role);return true;}
        if(!sample || sample.id!==proof.msg_id || sample.user!==proof.user_msg_id || sample.page!==page) {
          sample={id:proof.msg_id,user:proof.user_msg_id,page,at:performance.now()};return true;
        }
        if(performance.now()-sample.at<proof.stableMs || (!state.allowed && !state.mapping_committed)) return true;
        await rotationPost("rotate_new",{...payload,...proof});
        state=await post("context");
        if(!state.done) return true;
      }
      if(page!==rotationURL()) return true;
      if(mapped!==page) {mapped=page;sample=null;done(r.role);}
      // Mapping is already committed and must not wait on cosmetic UI.
      // Subsequent polls continue ordinary eligible work if rename is pending.
      try {
        let verified=state.rename_status==="VERIFIED" || rotationTitle(page)===state.title;
        if(!verified && state.allowed && !screenBusy() && !composerText() &&
           state.rename_attempts<state.rename_limit) {
          const permit=await post("rename_attempt");
          if(permit.granted) {
            verified=await rotationRename(page,state.title,async()=>Boolean((await post("context")).allowed));
            if(!verified) await post("rename_pending");
          }
        }
        if(verified && state.rename_status!=="VERIFIED") {
          state=await post("title_verified",{title:state.title});
        } else state=await post("context");
        if(state.rename_status==="VERIFIED" || state.rename_attempts>=state.rename_limit) {
          await rpc("NEXUS_ROTATION_FINISH");
          try {sessionStorage.removeItem(tokenKey);} catch (_) {}
        }
        status(state.rename_status==="VERIFIED"?"Identitate și titlu confirmate · "+r.role:
          "Identitate asociată · redenumire neconfirmată · "+r.role);
      } catch (_) {status("Identitate asociată · redenumire în așteptare · "+r.role);}
      return false;
    }
    return {open,resume};
  }

  function createBar() {
    if (document.getElementById("nexus-v09-bar")) return;
    const bar = document.createElement("div");
    bar.id = "nexus-v09-bar";
    Object.assign(bar.style, {
      position: "fixed",
      top: "10px",
      right: "64px",
      zIndex: "99999",
      background: "rgba(21, 26, 30, 0.94)",
      backdropFilter: "blur(8px)",
      color: "#e9efee",
      border: "1px solid rgba(141, 228, 194, 0.55)",
      borderRadius: "10px",
      padding: "5px 9px",
      fontFamily: "Segoe UI, sans-serif",
      fontSize: "11.5px",
      display: "flex",
      gap: "7px",
      alignItems: "center",
      maxWidth: "min(560px, calc(100vw - 24px))",
      boxShadow: "0 4px 16px rgba(0,0,0,0.45)",
      userSelect: "none",
    });

    const grip = document.createElement("span");
    grip.textContent = "⠿";
    grip.title = "Trage bara NEXUS oriunde pe ecran (dublu-click resetează poziția sus-dreapta)";
    Object.assign(grip.style, {
      color: "#6f8581",
      cursor: "grab",
      fontSize: "13px",
      lineHeight: "1",
      padding: "0 2px",
      flexShrink: "0",
    });
    bar.appendChild(grip);

    const roleLbl = document.createElement("span");
    Object.assign(roleLbl.style, {
      color: "#8de4c2",
      fontWeight: "600",
      whiteSpace: "nowrap",
      flexShrink: "0",
      cursor: "grab",
    });
    roleLbl.textContent = "NEXUS " + BRIDGE_VERSION;
    bar.appendChild(roleLbl);

    const statusLbl = document.createElement("span");
    Object.assign(statusLbl.style, {
      color: "#9ba9ad",
      maxWidth: "210px",
      overflow: "hidden",
      textOverflow: "ellipsis",
      whiteSpace: "nowrap",
    });
    statusLbl.textContent = "Conectare...";
    statusLbl.addEventListener("mouseenter", () => {
      if (!statusLbl.title || statusLbl.title.length < statusLbl.textContent.length) {
        statusLbl.title = statusLbl.textContent;
      }
    });
    bar.appendChild(statusLbl);
    const recheck = document.createElement("button");
    if (!recheck.dataset) recheck.dataset = {};
    recheck.textContent = "NX220";
    recheck.addEventListener("click", event => {
      if (!event.isTrusted || busy || polling) return;
      const page = normalizeConversationUrl(location.href);
      if (!screenBusy() && !composerText()) {
        try { sessionStorage.setItem(guardHold+":review","1"); } catch (_) {}
      }
      const result = observeGuard(page, null, page.endsWith("/project"), positiveEvidence);
      statusLbl.textContent = "NX220 · " + (result.block_reason || "Instant UI");
    });
    bar.appendChild(recheck);

    const collapsibleNodes = [statusLbl];

    const btn = (label, onClick, isCollapsible = true) => {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = label;
      Object.assign(b.style, {
        background: "#20282c",
        color: "#e9efee",
        border: "1px solid #31564e",
        borderRadius: "6px",
        padding: "3px 7px",
        cursor: "pointer",
        fontSize: "11px",
        whiteSpace: "nowrap",
        flexShrink: "0",
      });
      b.onclick = onClick;
      bar.appendChild(b);
      if (isCollapsible) collapsibleNodes.push(b);
      return b;
    };

    btn("Trimite → NEXUS", async () => {
      if (handlePendingRotation()) return;
      if (busy || polling) { statusLbl.textContent = "Verificare în curs"; return; }
      const assistant = latestAssistant();
      if (!assistant) { statusLbl.textContent = "Nu există un răspuns curent"; return; }
      busy = true;
      try {
        const initialText = lastAssistantText();
        const poll = await apiJson(`/api/autopilot/poll?observe=1&url=${encodeURIComponent(location.href)}`);
        if (!poll?.ok || !poll.role) throw new Error("Tab neasociat");
        const firstEvidence = completionEvidence(assistant);
        if (!firstEvidence.complete) throw new Error("Răspunsul nu este finalizat sau verificabil");
        await sleep(firstEvidence.stableMs);
        const finalEvidence = completionEvidence(assistant);
        if (screenBusy() || assistant !== latestAssistant() || initialText !== lastAssistantText() ||
            !finalEvidence.complete)
          throw new Error("Răspunsul încă se modifică");
        if (poll.role !== "COORDONATOR") {
          const aid = poll.dispatched_attempt_id;
          const mid = poll.dispatched_mission_id;
          const turn = aid && sentTurn("", aid);
          if (!mid || !turn || turn.reply !== assistant || assistant !== latestAssistant() || screenBusy()) throw new Error("Nu există un rezultat asociat exact încercării active.");
          const art = await captureAssistantArtifacts(mid, poll.role, statusLbl, lastAssistantMsgId(), aid);
          const saved = await apiJson("/api/worker/result", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: mid, attempt_id: aid, response: initialText, msg_id: messageId(assistant), prev_msg_id: turn.previousId, conversation_url: location.href, uncertain: Boolean(art.failedErrors?.length), artifact_errors: art.failedErrors || [] }) });
          if (!saved?.ok) throw new Error(saved?.error || "Rezultat respins");
          statusLbl.textContent = saved.uncertain ? `Incert: ${mid}` : `Livrat: ${mid}`;
          return;
        }
        const text = lastAssistantText();
        if (!text || screenBusy() || assistant !== latestAssistant()) throw new Error("Tura s-a schimbat");
        let receipt;
        if (poll.action === "send_report" && sentTurn(poll.text + `\n\n[NEXUS delivery: ${poll.report_id}]`, poll.report_id)?.reply === assistant) {
          receipt = await deliverReportReply(apiJson, poll.report_id, text);
          sessionStorage.removeItem(`nexus_sent:${location.pathname}:${poll.report_id}`);
        } else {
          receipt = await apiJson("/api/coordinator/ingest", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text, dedup: true, conversation_url: location.href, source_delivery: latestUserDelivery(), msg_id: messageId(assistant), ...controlProof(assistant, finalEvidence) }) });
        }
        if (!receipt?.ok) throw new Error(receipt?.error || "Mesaj respins");
        lastHash = simpleHash(text);
        sessionStorage.setItem(storageKey, lastHash);
        lastReceiptLabel = coordinatorReceiptLabel(receipt);
        statusLbl.textContent = lastReceiptLabel;
      } catch (err) { statusLbl.textContent = `Eroare: ${err.message}`; }
      finally { busy = false; }
    });

    btn("Reset", () => {
      // Reset is visual only, never release an in-flight execution lock.
      if (busy || polling) { statusLbl.textContent = "Operațiune activă · reset indisponibil"; return; }
      candidateHash = "";
      candidateStableTicks = 0;
      statusLbl.textContent = "Verific din nou starea";
    });

    const COLLAPSE_KEY = "nexus_bar_collapsed_v1";
    const POS_KEY = "nexus_bar_pos_v1";
    let collapsed = false;
    try { collapsed = localStorage.getItem(COLLAPSE_KEY) === "1"; } catch (_) {}

    const collapseBtn = btn("−", () => {
      collapsed = !collapsed;
      try { localStorage.setItem(COLLAPSE_KEY, collapsed ? "1" : "0"); } catch (_) {}
      applyCollapsedState();
      clampBarToViewport();
    }, false);
    collapseBtn.title = "Restrânge / extinde bara NEXUS";
    collapseBtn.style.padding = "2px 6px";

    function applyCollapsedState() {
      for (const el of collapsibleNodes) {
        el.style.display = collapsed ? "none" : "";
      }
      collapseBtn.textContent = collapsed ? "+" : "−";
      bar.title = collapsed ? `${roleLbl.textContent} · ${statusLbl.textContent}` : "";
    }

    function clampBarToViewport() {
      if (!bar.style.left || !bar.style.top) return;
      const rect = bar.getBoundingClientRect();
      const maxX = Math.max(8, window.innerWidth - rect.width - 8);
      const maxY = Math.max(8, window.innerHeight - rect.height - 8);
      const left = Math.min(Math.max(8, parseFloat(bar.style.left) || 8), maxX);
      const top = Math.min(Math.max(8, parseFloat(bar.style.top) || 8), maxY);
      bar.style.left = `${Math.round(left)}px`;
      bar.style.top = `${Math.round(top)}px`;
      bar.style.right = "auto";
      bar.style.bottom = "auto";
    }

    function restoreBarPosition() {
      try {
        const saved = JSON.parse(localStorage.getItem(POS_KEY) || "null");
        if (saved && Number.isFinite(saved.left) && Number.isFinite(saved.top)) {
          bar.style.left = `${saved.left}px`;
          bar.style.top = `${saved.top}px`;
          bar.style.right = "auto";
          bar.style.bottom = "auto";
          clampBarToViewport();
        }
      } catch (_) {}
    }

    function resetBarPosition() {
      try { localStorage.removeItem(POS_KEY); } catch (_) {}
      bar.style.left = "";
      bar.style.bottom = "";
      bar.style.top = "10px";
      bar.style.right = "64px";
    }

    let dragState = null;
    const onPointerDown = (e) => {
      if (e.button !== 0 || e.target?.closest?.("button")) return;
      const rect = bar.getBoundingClientRect();
      dragState = { dx: e.clientX - rect.left, dy: e.clientY - rect.top, pointerId: e.pointerId };
      bar.style.left = `${Math.round(rect.left)}px`;
      bar.style.top = `${Math.round(rect.top)}px`;
      bar.style.right = "auto";
      bar.style.bottom = "auto";
      grip.style.cursor = "grabbing";
      roleLbl.style.cursor = "grabbing";
      try { bar.setPointerCapture(e.pointerId); } catch (_) {}
      e.preventDefault();
    };
    const onPointerMove = (e) => {
      if (!dragState) return;
      const rect = bar.getBoundingClientRect();
      const maxX = Math.max(8, window.innerWidth - rect.width - 8);
      const maxY = Math.max(8, window.innerHeight - rect.height - 8);
      const left = Math.min(Math.max(8, e.clientX - dragState.dx), maxX);
      const top = Math.min(Math.max(8, e.clientY - dragState.dy), maxY);
      bar.style.left = `${Math.round(left)}px`;
      bar.style.top = `${Math.round(top)}px`;
    };
    const onPointerUp = (e) => {
      if (!dragState) return;
      const pid = dragState.pointerId;
      dragState = null;
      grip.style.cursor = "grab";
      roleLbl.style.cursor = "grab";
      try { bar.releasePointerCapture(pid); } catch (_) {}
      try {
        localStorage.setItem(POS_KEY, JSON.stringify({
          left: Math.round(parseFloat(bar.style.left) || 8),
          top: Math.round(parseFloat(bar.style.top) || 8),
        }));
      } catch (_) {}
    };
    bar.addEventListener("pointerdown", onPointerDown);
    bar.addEventListener("pointermove", onPointerMove);
    bar.addEventListener("pointerup", onPointerUp);
    bar.addEventListener("pointercancel", onPointerUp);
    grip.addEventListener("dblclick", resetBarPosition);
    window.addEventListener("resize", clampBarToViewport);

    document.body.appendChild(bar);
    applyCollapsedState();
    restoreBarPosition();

    let storageKey = "nexus_last_hash_" + location.pathname;
    let lastHash = sessionStorage.getItem(storageKey) || "";
    let lastReceiptLabel = "";
    let candidateHash = "";
    let candidateStableTicks = 0;
    const transfer = projectTransfer(message => {
      statusLbl.textContent = message;
      statusLbl.title = message;
    }, role => {
      roleLbl.textContent = "NEXUS " + BRIDGE_VERSION + " · " + role;
      storageKey = "nexus_last_hash_" + location.pathname;
      lastHash = simpleHash(lastAssistantText());
      sessionStorage.setItem(storageKey, lastHash);
    });

    function handlePendingRotation() {
      let hold;
      try {
        hold = rotationHold(sessionStorage.getItem("nexus_pending_rotate"), location.pathname);
      } catch (_) {
        hold = {code: "ROTATION_STORAGE_UNAVAILABLE", message: "Continuitate: stocare indisponibilă · verificare manuală"};
      }
      if (!hold) return false;
      statusLbl.textContent = hold.message;
      statusLbl.title = `${hold.code}: ${hold.message}. Conversația originală nu este înlocuită. Redeschide chatul original într-un tab separat sau verifică manual asocierea în Echipa AI.`;
      return true;
    }

    let candidateSince = 0;
    async function watchCoordinator() {
      if ((isGenerating() || isReconnectingOrReasoning())) { candidateHash = ""; candidateStableTicks = 0; statusLbl.textContent = "Coordonator in asteptare: protectia busy este activa (generare/rationament/dialog); fara citirea raspunsului"; recheck.dataset.step = "watch_busy"; return true; }
      const source = latestUserDelivery();
      const assistant = latestAssistant();
      if (source && sessionStorage.getItem("nexus_sent:"+location.pathname+":"+source)) {
        const lastUser = allUserMessages().at(-1);
        const answered = Boolean(
          lastUser && assistant &&
          (lastUser.compareDocumentPosition(assistant) & Node.DOCUMENT_POSITION_FOLLOWING) &&
          completionEvidence(assistant, true).complete
        );
        if (!answered) { recheck.dataset.step = "watch_nexus_sent:" + source; return true; }
        sessionStorage.removeItem("nexus_sent:"+location.pathname+":"+source);
      }
      const cur = lastAssistantText();
      const ev = completionEvidence(assistant, true);
      const stableMs = ev.stableMs;
      if (!assistant || !cur || !ev.complete || looksLikePartialJson(cur)) {
        candidateHash = ""; candidateStableTicks = 0;
        statusLbl.textContent = `Coordonator in asteptare: ${completionDiagnostic(ev)}`;
        return false;
      }
      const h = simpleHash(cur);
      const candidate = JSON.stringify([lastAssistantMsgId(), cur, stableMs]);
      if (h === lastHash) { statusLbl.textContent = lastReceiptLabel || "Coordonator monitorizat"; return false; }
      if (candidate !== candidateHash) { candidateHash = candidate; candidateSince = performance.now(); candidateStableTicks = 1; statusLbl.textContent = "Verific stabilitatea deciziei"; recheck.dataset.step = "watch_candidate_init"; return true; }
      candidateStableTicks++;
      if (candidateStableTicks < 2 || performance.now() - candidateSince < stableMs) { recheck.dataset.step = "watch_stabilizing"; return true; }
      const finalEvidence = completionEvidence(assistant, true);
      if ((isGenerating() || isReconnectingOrReasoning()) || assistant !== latestAssistant() || cur !== lastAssistantText() ||
          !finalEvidence.complete) { recheck.dataset.step = "watch_final_incomplete"; return true; }
      const delivery = latestUserDelivery();
      const proof = controlProof(assistant, finalEvidence);
      if (!delivery && !proof.user_msg_id) {
        lastHash = h;
        sessionStorage.setItem(storageKey, h);
        candidateHash = "";
        candidateStableTicks = 0;
        statusLbl.textContent = lastReceiptLabel || "Coordonator monitorizat";
        return false;
      }
      const j = await apiJson("/api/coordinator/ingest", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: cur, dedup: true, structured_only: true, conversation_url: location.href, source_delivery: delivery, msg_id: messageId(assistant), ...proof }) });
      if (j?.deferred_reply) {
        lastHash = h; sessionStorage.setItem(storageKey, h); candidateHash = ""; candidateStableTicks = 0;
        lastReceiptLabel = "Răspuns tardiv păstrat · verificare necesară";
        statusLbl.textContent = lastReceiptLabel;
        return false;
      }
      if (!j?.ok) {
        const errTxt = String(j?.error || "");
        if (/^(?:Tură|Răspuns vechi)/.test(errTxt)) {
          lastHash = h; sessionStorage.setItem(storageKey, h); candidateHash = ""; candidateStableTicks = 0;
          lastReceiptLabel = "Tură anterioară ignorată · monitorizez";
          statusLbl.textContent = lastReceiptLabel;
          return false;
        }
        throw new Error(errTxt || "Decizia Coordonatorului nu a fost salvată");
      }
      lastHash = h; sessionStorage.setItem(storageKey, h); candidateHash = ""; candidateStableTicks = 0;
      lastReceiptLabel = coordinatorReceiptLabel(j); statusLbl.textContent = lastReceiptLabel; statusLbl.title = j?.decision?.reason || lastReceiptLabel;
      recheck.dataset.step = "watch_ingested";
      return true;
    }

    const lateCandidates = new Map();
    let scanAfter = 0;
    let scanUntil = 0;
    let recoveryWait = null;
    const inspected = new Set();
    let reportChecks = new Map();
    let scanPage = "";
    function shouldScan(now, occupied, page) {
      if (page !== scanPage) {
        scanPage = page;
        scanAfter = scanUntil = 0;
        lateCandidates.clear();
        reportChecks.clear();
        inspected.clear();
        recoveryWait = null;
      }
      if (occupied) return false;
      if (now < scanAfter) return now < scanUntil;
      scanAfter = now + 60000;
      return true;
    }
    async function checkReportHistory(items, now) {
      const eligible = items.filter(r => !inspected.has(r.id));
      const matched = await reconcileLateResults(eligible.map(r => ({ ...r, attempt_id: r.id })), true);
      // Poll briefly for the second stability sample only when a reply exists.
      // An absent turn is not a completed inspection. Retry it next minute or
      // when the operator requests a fresh check after loading older history.
      if (!lateCandidates.size) scanUntil = 0;
      else if (!scanUntil || now >= scanUntil) scanUntil = now + 18000;
      return matched;
    }
    async function reconcileLateResults(items, reports = false) {
      const now = performance.now();
      const eligible = new Set((items || []).map(x => x.attempt_id));
      for (const id of lateCandidates.keys()) if (!eligible.has(id)) lateCandidates.delete(id);
      if (screenBusy()) { lateCandidates.clear(); return false; }
      for (const item of items || []) {
        const check = { report: reports };
        const turn = historicalEvidence(item.prompt, item.attempt_id, check);
        if (reports) reportChecks.set(item.id, check.reason);
        if (!turn) { lateCandidates.delete(item.attempt_id); continue; }
        const old = lateCandidates.get(item.attempt_id);
        if (!old || old.msgId !== turn.msgId || old.text !== turn.text || old.node !== turn.reply ||
            (reports && (old.prevMsgId !== turn.prevMsgId || old.prompt !== item.prompt || old.page !== location.href))) {
          lateCandidates.set(item.attempt_id, { msgId: turn.msgId, text: turn.text, node: turn.reply, since: now,
            prevMsgId: turn.prevMsgId, prompt: item.prompt, page: location.href });
          continue;
        }
        if (now - old.since < 8000 || (old.retryAfter && now < old.retryAfter)) continue;
        old.retryAfter = now + 60000;
        if (reports) {
          // No Send, composer interaction, tab rotation, file transfer or worker dispatch.
          const reply = await apiJson("/api/coordinator/ingest", { method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ report_id: item.id, source_delivery: item.id, historical: true, prompt: item.prompt,
              msg_id: turn.msgId, prev_msg_id: turn.prevMsgId, text: turn.text,
              structured_only: true, conversation_url: location.href }) });
          if (reply?.ok || reply?.deferred_reply) {
            lateCandidates.delete(item.attempt_id);
            inspected.add(item.id);
            reportChecks.delete(item.id);
            statusLbl.textContent = reply.ok ? "Răspuns verificat fără retrimitere: " + item.id
              : "Răspuns păstrat pentru verificare: " + item.id;
            // Do not ingest the very same answer again through the generic watcher.
            if (typeof latestUserDelivery === "function" &&
                old.page === location.href && latestUserDelivery() === item.id &&
                latestAssistant() === turn.reply && lastAssistantMsgId() === turn.msgId &&
                lastAssistantText() === turn.text) {
              lastHash = simpleHash(turn.text);
              sessionStorage.setItem(storageKey, lastHash);
              candidateHash = ""; candidateStableTicks = 0;
              lastReceiptLabel = statusLbl.textContent;
            }
            return true;
          }
          reportChecks.set(item.id, "REJECTED");
          statusLbl.textContent = "Asociere neconfirmată: " + item.id;
          continue;
        }
        const evidence = { id:item.id,attempt_id:item.attempt_id,prompt:item.prompt,response:turn.text,
          msg_id:turn.msgId,prev_msg_id:turn.prevMsgId,conversation_url:location.href };
        const post = (pending,ids,errors=null) => apiJson("/api/worker/recover_result", {method:"POST",
          headers:{"Content-Type":"application/json"},body:JSON.stringify({...evidence,artifact_pending:pending,artifact_ids:ids,
            capture_finished:errors!==null,artifact_errors:errors})});
        // Save text before attempting file transfers. A failed transfer must
        // never hide the actual worker response.
        let response = await post(turn.filesPending===true,[]);
        if (response?.ok && response.uncertain && turn.filesPending && !old.artifactTried &&
            (item.result_msg_id!==turn.msgId || (item.file_attempts||0)<2)) {
          old.artifactTried=true;
          const art=await captureAssistantArtifacts(item.id,item.agent,statusLbl,turn.msgId,item.attempt_id,{prompt:item.prompt,
            verifiedFiles:item.result_msg_id===turn.msgId?item.verified_files:[]});
          if (location.href===evidence.conversation_url && !screenBusy())
            response=await post(Boolean(art.failedErrors.length || !art.uploaded.length),art.uploaded,art.failedErrors);
        }
        if (response?.ok) {
          if (!response.uncertain) lateCandidates.delete(item.attempt_id);
          statusLbl.textContent = response.uncertain
            ? `Rezultat parțial recuperat; transfer neconfirmat: ${item.id}`
            : `Rezultat recuperat fără retrimitere: ${item.id}`;
          return true;
        }
        statusLbl.textContent = `Recuperare neconfirmată: ${item.id}`;
      }
      return false;
    }

    let polling = false;
    async function pollLoop() {
      if (busy || polling) return;
      polling = true;
      try {
        if (await transfer.resume()) return;
        if (handlePendingRotation()) {
          // A legacy handover hold must not suppress original-turn readback.
          // Explicit recovery-only poll cannot claim or send a mandate.
          if (!screenBusy()) {
            const page=location.href;
            const data=await apiJson("/api/autopilot/poll?recovery_only=1&observe=1&url="+encodeURIComponent(page));
            if (data.autopilot && page===location.href) {
              if (data.historical_reports?.length) await checkReportHistory(data.historical_reports,performance.now());
              else await reconcileLateResults(data.recoverable||[]);
            }
          }
          return;
        }
        const attemptKey = `nexus_active_worker:${location.pathname}`;
        const attempt = sessionStorage.getItem(attemptKey) || "";
        const limited = isConversationLimitReached();
        const admission = observeGuard(normalizeConversationUrl(location.href));
        const occupied = limited || screenBusy() || !findComposer() || Boolean(composerText());
        const stage = isGenerating() || isReconnectingOrReasoning() ? "GENERATION_ACTIVE" : (occupied || !admission.admitted) ? "WAITING_UI_READY" : "IDLE";
        const scanNow = performance.now();
        const page = location.href;
        const scan = shouldScan(scanNow, occupied, page);
        const checks = Array.from(reportChecks, ([id, code]) => id + ":" + code).slice(0, 4).join(",");
        // Ask the server for the original prompt even between periodic scans.
        // A delivery marker alone is never sufficient proof of a historical turn.
        const delivery = !occupied && latestAssistant() ? latestUserDelivery() : "";
        const target = /^(REP|SYNC)-[A-Za-z0-9_-]{1,64}$/.test(delivery) && !inspected.has(delivery)
          ? delivery : "";
        const data = await apiJson(`/api/autopilot/poll?scan_reports=${scan ? 1 : 0}&history_target=${encodeURIComponent(target)}&${guardQuery(admission)}&guard_hold=${admission.admitted ? 0 : 1}&chat_limit=${limited ? 1 : 0}&report_checks=${encodeURIComponent(checks)}&url=${encodeURIComponent(page)}&resume_attempt=${encodeURIComponent(attempt)}&recover_active=1&protocol=0912&observe=${occupied || !admission.admitted ? 1 : 0}&stage=${stage}${diagnosticParam()}`);
        if (!data.ok || page !== location.href) return;
        guardEpoch = negotiated(data.guard) ? data.guard.epoch : "";
        if (guardEpoch && admission.block_reason === "RECHECK_REQUIRED")
          observeGuard(normalizeConversationUrl(page), null, false, positiveEvidence);
        reportChecks.clear();
        livePreviewEnabled = data.live_preview === true;

        roleLbl.textContent = `NEXUS ${BRIDGE_VERSION}` + (data.role ? ` · ${data.role}` : "");
        recheck.dataset.poll = JSON.stringify({ ok: data.ok, auto: data.autopilot, role: data.role, act: data.action, quiet: data.coordinator_quiet, at: Date.now() });
        if (!data.autopilot) {
          lateCandidates.clear(); recoveryWait = null; scanUntil = scanAfter = 0;
          statusLbl.textContent = "Autopilot OFF";
          return;
        }
        if (statusLbl.textContent === "Autopilot OFF" || statusLbl.textContent === "Conectare...") {
          statusLbl.textContent = admission.admitted ? "Autopilot ON · standby" : "NX220 · " + admission.block_reason;
        }
        if (data.role === "COORDONATOR") await observePendingUser();
        recheck.dataset.step = "after_pending:" + data.action;
        if (data.role === "COORDONATOR" && (data.action === "guard_standby" ||
            (data.action === "watch_coordinator" && (!guardEpoch || data.control_paused)) ||
            (data.action === "send_report" && !data.intent_saved && !data.reply_saved &&
             !data.recovery_only && (!guardEpoch || data.control_paused || !admission.admitted)))) {
          await watchCoordinator();
          if (data.historical_reports?.length) await checkReportHistory(data.historical_reports,scanNow);
          return;
        }
        if (data.recovery_origins?.length && typeof chrome!=="undefined" && chrome.runtime?.sendMessage) {
          chrome.runtime.sendMessage({type:"NEXUS_RECOVERY_ORIGINS",urls:data.recovery_origins},()=>{void chrome.runtime.lastError;});
        }
        if (data.action==="recover_original") {
          if (screenBusy()) return;
          if (data.historical_reports?.length) await checkReportHistory(data.historical_reports,scanNow);
          else await reconcileLateResults(data.recoverable||[]);
          statusLbl.textContent="Conversație originală · numai recuperare, fără mandate noi";
          return;
        }
        if (["idle","rotation_pending"].includes(data.action) && data.recoverable?.length && !screenBusy() &&
            await reconcileLateResults(data.recoverable)) return;
        if (["send_report", "watch_coordinator"].includes(data.action) && data.historical_reports?.length) {
          if (screenBusy()) { lateCandidates.clear(); return; }
          if (target && (composerText() || target !== latestUserDelivery())) {
            lateCandidates.delete(target);
            return;
          }
          if (await checkReportHistory(data.historical_reports, scanNow)) return;
          // While exact evidence stabilizes, the faster generic watcher must
          // not save an originless reply or advance to an unrelated send.
          const waiting = lateCandidates.get(target);
          if (waiting && waiting.node === latestAssistant() && performance.now() - waiting.since < 18000) {
            statusLbl.textContent = "Verific tura originală fără retrimitere · " + target;
            return;
          }
        }
        if (isConversationLimitReached()) {
          if (!data.role) {
            statusLbl.textContent = "Limită · fila veche nu mai este asociată.";
            return;
          }
          if (data.role === "COORDONATOR" && data.coordinator_quiet) {
            statusLbl.textContent = "Comunicare suspendată · limita conversației împiedică livrarea; verificarea locală continuă.";
            if (!screenBusy()) await watchCoordinator();
            return;
          }
          await transfer.open(data.role, currentMissionId);
          return;
        }
        if (!data.role) {
          statusLbl.textContent = "Tab neasociat";
          return;
        }

        // Preserve read-only recovery even under a hold. Never promote an
        // observation poll to a fresh send after the async server roundtrip.
        if ((!guardEpoch || !admission.admitted || data.control_paused) && data.action === "send_prompt" && !data.recovery_only) {
          statusLbl.textContent = "NX220 · " + admission.block_reason;
          return;
        }
        if (data.action === "send_prompt") {
          lateCandidates.clear();
          busy = true;
          currentMissionId = data.mission_id;
          sessionStorage.setItem(attemptKey, data.attempt_id);
          if (data.recovery_only) sessionStorage.setItem(`nexus_sent:${location.pathname}:${data.attempt_id}`, "recovery-only");
          statusLbl.textContent = `Trimit ${currentMissionId}...`;
          try {
            const replyObj = await sendAndWaitForReply(data.prompt, statusLbl, data.attachments || [], currentMissionId, data.attempt_id, Boolean(data.recovery_only), page, admission.model);
            const artRes = replyObj.uncertain ? { failedErrors: [] }
              : await captureAssistantArtifacts(currentMissionId, data.role || "BROWSER", statusLbl, replyObj.msgId, data.attempt_id);
            const wRes = await submitWorkerResult(apiJson, {
                id: currentMissionId,
                attempt_id: data.attempt_id,
                response: replyObj.text,
                msg_id: replyObj.msgId,
                prev_msg_id: replyObj.prevMsgId,
                conversation_url: location.href,
                uncertain: Boolean(replyObj.uncertain || (artRes.failedErrors && artRes.failedErrors.length)),
                uncertain_reason: replyObj.uncertainReason || "",
                artifact_errors: artRes.failedErrors || [],
                capture_telemetry: replyObj.telemetry || {},
            });
            if (!wRes || !wRes.ok) {
              throw new Error((wRes && wRes.error) || "Rezultat respins de NEXUS");
            }
            sessionStorage.removeItem(`nexus_sent:${location.pathname}:${data.attempt_id}`);
            sessionStorage.removeItem(attemptKey);
            statusLbl.textContent = wRes.uncertain ? `Incert: ${currentMissionId}` : `Livrat: ${currentMissionId}`;
          } catch (err) {
            statusLbl.textContent = `Eroare: ${err.message}`;
            if (String(err.message || "").includes("LIMITA_CHAT_ATINSA")) {
              await transfer.open(data.role,currentMissionId);
            } else if (String(err.message || "").includes("OPERATOR_STOP:")) {
              statusLbl.textContent = "Stop individual · verificare necesară";
              sessionStorage.removeItem(attemptKey);
            } else if (String(err.message || "").includes("RESULT_TRANSPORT_PENDING")) {
              statusLbl.textContent = "Rezultat capturat · conexiune indisponibilă, reiau același ID";
              // Keep the attempt/intent and recover the same turn; never retransmit the prompt.
            } else {
              try {
                const sent = sessionStorage.getItem(`nexus_sent:${location.pathname}:${data.attempt_id}`);
                const ambiguous = sent || data.recovery_only || /RECOVERY_PENDING|DELIVERY_SUPERSEDED|timeout/i.test(err.message);
                const error = ambiguous ? `Livrare incertă: ${err.message}` : err.message;
                const retry = await apiJson("/api/worker/requeue", {
                  method: "POST",
                  headers: { "Content-Type": "application/json" },
                  body: JSON.stringify({ id: currentMissionId, attempt_id: data.attempt_id, conversation_url: location.href, error, capture_telemetry: err?.telemetry || {} }),
                });
                if (retry?.ok) sessionStorage.removeItem(attemptKey);
              } catch (_) {}
            }
          } finally {
            busy = false;
          }
          return;
        }

        if (data.action !== "send_prompt" && !data.dispatched_mission_id) {
          sessionStorage.removeItem(attemptKey);
        }
        if (data.action === "send_report") {
          recheck.dataset.step = "enter_send_report:" + data.report_id;
          const reportIntent = `nexus_sent:${location.pathname}:${data.report_id}`;
          const reportPrompt = `${data.text.trim()}\n\n[NEXUS delivery: ${data.report_id}]`;
          const matched = sentTurn(reportPrompt, data.report_id);
          if (data.reply_saved) {
            recheck.dataset.step = "sr_reply_saved";
            const ack = await apiJson("/api/autopilot/report_ack", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ report_id: data.report_id, require_saved_reply: true }) });
            if (ack?.ok) {
              if (matched?.reply && matched.reply === latestAssistant()) {
                lastHash = simpleHash(lastAssistantText()); sessionStorage.setItem(storageKey, lastHash);
              }
              sessionStorage.removeItem(reportIntent); statusLbl.textContent = "Raport deja salvat · confirmat";
            }
            return;
          }
          if (screenBusy()) { recheck.dataset.step = "sr_screen_busy"; lateCandidates.clear(); const generating = isGenerating() || isReconnectingOrReasoning(); statusLbl.textContent = generating ? "Coordonator generează · nu trimit alt mesaj" : "Fereastră activă · aștept operatorul"; await sendHeartbeat(generating ? "GENERATION_ACTIVE" : "WAITING_UI_READY", data.report_id, data.report_id); return; }
          if (data.recovery_only) {
            recheck.dataset.step = "sr_recovery_only";
            // Only observe the exact original turn. Never fall through to sendAndWaitForReply.
            if (!recoveryWait || recoveryWait.id !== data.report_id) {
              recoveryWait = { id: data.report_id, since: performance.now() };
              lateCandidates.clear();
            }
            if (data.intent_saved && !occupied && await reconcileLateResults([
                { id: data.report_id, attempt_id: data.report_id, prompt: data.text }], true)) {
              recoveryWait = null;
              return;
            }
            statusLbl.textContent = "Verific tura originală fără retrimitere · " + data.report_id;
            const reportVisibleAtBottom = typeof latestUserDelivery === "function" && latestUserDelivery() === data.report_id;
            const deferThresholdMs = (data.intent_saved && reportVisibleAtBottom) ? 180000 : 45000;
            if (screenBusy()) {
              recoveryWait.since = performance.now();
            }
            if (performance.now() - recoveryWait.since >= deferThresholdMs || !data.intent_saved) {
              const held = await apiJson("/api/autopilot/report_defer", { method: "POST", headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ report_id: data.report_id, conversation_url: location.href,
                  reason: "RECOVERY_PENDING: stare incertă fără tură confirmată; pornesc inspecția istoricului fără retransmitere." }) });
              if (held?.ok) {
                lateCandidates.delete(data.report_id);
                recoveryWait = null;
                scanAfter = 0;
                scanUntil = performance.now() + 30000;
                statusLbl.textContent = "Raport incert păstrat · verificare automată în curs · " + data.report_id;
              }
            }
            return;
          }
          if (deliverySuperseded(data.report_id)) {
            recheck.dataset.step = "sr_superseded";
            const held = await apiJson("/api/autopilot/report_defer", {
              method: "POST", headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ report_id: data.report_id, conversation_url: location.href,
                reason: "DELIVERY_SUPERSEDED: raport anterior fără confirmare, solicit decizie separată" })
            });
            if (held?.ok) {
              sessionStorage.removeItem(reportIntent);
              await watchCoordinator();
            }
            return;
          }
          // A lost delivery marker is not a reason to ignore a new decision.
          // Import it independently, never acknowledge the old report with it.
          if (!matched && (data.intent_saved || sessionStorage.getItem(reportIntent)) && lastHash) {
            const cur = lastAssistantText();
            if (cur && simpleHash(cur) !== lastHash && completionEvidence(latestAssistant()).complete) {
              recheck.dataset.step = "sr_lost_marker_watch";
              const previousHash = lastHash;
              await watchCoordinator();
              if (lastHash !== previousHash) {
                const held = await apiJson("/api/autopilot/report_defer", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ report_id: data.report_id, conversation_url: location.href, reason: "Decizie independentă nouă salvată; raportul anterior rămâne neconfirmat." }) });
                if (held?.ok) statusLbl.textContent = "Decizie nouă salvată · raport anterior păstrat";
              }
              return;
            }
          }
          // A new Coordinator decision may arrive before the queued report has been sent.
          // Process it first rather than overwrite/ignore it.
          if (!matched && !sessionStorage.getItem(reportIntent) && !data.intent_saved) {
            if (!guardEpoch || !admission.admitted || data.control_paused) {
              recheck.dataset.step = "sr_guard_block";
              statusLbl.textContent = "NX220 · " + (admission.block_reason || "STOP/PAUSE");
              return;
            }
            const cur = lastAssistantText();
            if (cur && simpleHash(cur) !== lastHash) {
              if (!completionEvidence(latestAssistant()).complete) {
                recheck.dataset.step = "sr_incomplete_decision";
                statusLbl.textContent = "Decizie Coordonator neconfirmată · nu suprascriu tura";
                return;
              }
              recheck.dataset.step = "sr_before_watch";
              if (await watchCoordinator()) { recheck.dataset.step = "sr_watch_returned_true:" + (recheck.dataset.step || ""); return; }
              recheck.dataset.step = "sr_watch_returned_false";
            }
            if (composerText()) { recheck.dataset.step = "sr_composer_draft"; statusLbl.textContent = "Draft operator · aștept"; return; }
          }
          busy = true;
          recheck.dataset.step = "before_sendAndWaitForReply:" + data.report_id;
          statusLbl.textContent = "Trimit raport la Coordonator...";
          try {
            const nextReplyObj = await sendAndWaitForReply(data.text, statusLbl, [], data.report_id, data.report_id, Boolean(data.intent_saved), page, admission.model);
            if (nextReplyObj.uncertain) {
              throw new Error("RECOVERY_PENDING: răspuns Coordonator incomplet sau incert; nu îl import ca decizie.");
            }
            const nextReply = nextReplyObj.text;
            const receipt = await deliverReportReply(apiJson, data.report_id, nextReply);
            lastHash = simpleHash(nextReply);
            sessionStorage.setItem(storageKey, lastHash);
            sessionStorage.removeItem(`nexus_sent:${location.pathname}:${data.report_id}`);
            lastReceiptLabel = coordinatorReceiptLabel(receipt);
            statusLbl.textContent = lastReceiptLabel;
            statusLbl.title = receipt?.decision?.reason || lastReceiptLabel;
          } catch (err) {
            console.warn("[NEXUS] Report send error:", err?.message || err);
            statusLbl.textContent = String(err.message || "").includes("RECOVERY_PENDING")
              ? "Confirmare incertă · pornesc recuperarea automată fără retransmitere..."
              : `Eroare raport: ${err.message}`;
            sendHeartbeat("ERR:" + String(err?.message || err).slice(0, 140), data.report_id, data.report_id).catch(() => {});
            if (/RECOVERY_PENDING|DELIVERY_SUPERSEDED|timeout/i.test(String(err.message || ""))) {
              try {
                const held = await apiJson("/api/autopilot/report_defer", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ report_id: data.report_id, conversation_url: location.href, reason: err.message }) });
                if (held?.ok) {
                  sessionStorage.removeItem(reportIntent);
                  scanAfter = 0;
                  scanUntil = performance.now() + 30000;
                  statusLbl.textContent = "Raport incert păstrat · verificare automată în curs...";
                }
              } catch (_) {}
            }
            if (String(err.message || "").includes("LIMITA_CHAT_ATINSA")) {
              await transfer.open(data.role,"");
            }
          } finally {
            busy = false;
          }
          return;
        }

        if (data.action === "watch_coordinator") {
          if (screenBusy()) { lateCandidates.clear(); return; }
          await watchCoordinator();
          return;
        }

        if (await reconcileLateResults(data.recoverable || [])) return;
        statusLbl.textContent = admission.admitted ? "Autopilot ON · standby" : "NX220 · "+admission.block_reason;
      } catch (err) {
        const msg = String((err && err.message) || err || "");
        if (/extension context invalidated/i.test(msg)) {
          statusLbl.textContent = "Extensia a fost actualizată · reîncarcă fila";
          statusLbl.title = "Salvează ciornele și reîncarcă fila pentru a porni noua versiune NEXUS.";
        } else if (/fetch|network|connection|refused|offline/i.test(msg)) {
          statusLbl.textContent = "NEXUS offline";
        } else {
          statusLbl.textContent = `Eroare extensie: ${msg.slice(0, 48)}`;
        }
      } finally {
        recheck.title = JSON.stringify({observation:guardLast, durations:guardClock, poll: recheck.dataset.poll || null, step: recheck.dataset.step || null});
        polling = false;
      }
    }

    setInterval(pollLoop, 3000);
    document.addEventListener("visibilitychange", () => { if (!document.hidden) pollLoop(); });
    window.addEventListener("focus", pollLoop);
    if (typeof chrome !== "undefined" && chrome.runtime && chrome.runtime.onMessage) {
      chrome.runtime.onMessage.addListener((msg) => {
        if (msg && msg.type === "NEXUS_WAKE_POLL") pollLoop();
      });
    }
    setTimeout(pollLoop, 1000);
  }

  setTimeout(createBar, 1500);
})();

