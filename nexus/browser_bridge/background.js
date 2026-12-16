const activeDownloadWatches = new Map();
const downloadWatchesById = new Map();

function normalizedConversation(url) {
  try {
    const parsed = new URL(url);
    return parsed.origin + parsed.pathname.replace(/\/$/, "");
  } catch (_) { return ""; }
}

function downloadMatches(item, source, expectedUrl, expectedName, startedAt) {
  if (!item || !expectedUrl) return false;
  try {
    if (new URL(item.referrer).origin !== new URL(source).origin) return false;
  } catch (_) { return false; }
  const downloadStartedAt = Date.parse(item.startTime || "");
  if (!Number.isFinite(downloadStartedAt) || downloadStartedAt < startedAt - 1000) return false;
  if (item.url !== expectedUrl && item.finalUrl !== expectedUrl) return false;
  if (expectedName) {
    const actual = String(item.filename || "").split(/[\\/]/).pop().toLowerCase();
    if (actual && actual !== expectedName.toLowerCase()) return false;
  }
  return true;
}

// Rotation is bound to the exact tab we create. Keep no conversation text in
// extension storage; role instructions and the single-send permit live in NEXUS.
const ROTATIONS = "nexus_project_rotations_v1";
const PROJECT_CHAT = /^(https:\/\/chatgpt\.com\/g\/g-p-[a-fA-F0-9]{32}-nazera)\/c\/[A-Za-z0-9_-]+$/;
let rotationQueue = Promise.resolve();
let recoveryOpenQueue = Promise.resolve();

// Reuse the existing extension tab/wake path. Only known original URLs from
// the local ledger, one per invocation, never focus or send a prompt.
async function openRecoveryOrigin(msg,sender) {
  const tab=sender?.tab;
  if (!Number.isInteger(tab?.id) || (sender.frameId!=null && sender.frameId!==0)) return {ok:false};
  const source=PROJECT_CHAT.exec(rotationUrl(tab.url));
  if (!source || !Array.isArray(msg.urls)) return {ok:false};
  const current=await chrome.tabs.get(tab.id);
  if (rotationUrl(current.url)!==rotationUrl(tab.url)) return {ok:false};
  const session=chrome.storage.session;
  const key="nexus_recovery_opened_v1";
  const opened=(await session.get(key))[key]||{};
  const tabs=await chrome.tabs.query({url:["https://chatgpt.com/*"]});
  const visible=new Set((tabs||[]).map(t=>rotationUrl(t.pendingUrl||t.url)));
  for (const raw of msg.urls.slice(0,32)) {
    const url=rotationUrl(raw);
    const target=PROJECT_CHAT.exec(url);
    if (!target || target[1]!==source[1] || url===rotationUrl(tab.url) || visible.has(url) || opened[url]) continue;
    // Reserve before opening; a failed/ambiguous tab creation will not loop.
    opened[url]=Date.now();
    await session.set({[key]:opened});
    await chrome.tabs.create({windowId:tab.windowId,url,active:false});
    return {ok:true,opened:true};
  }
  return {ok:true,opened:false};
}

function rotationUrl(url) {
  return typeof url === "string" ? url.split(/[?#]/, 1)[0].replace(/\/$/, "") : "";
}

// Rotation-only fresh authority, using the existing local context endpoint.
async function rotationAuthority(record,page,stage="context") {
  let timer;
  const controller=new AbortController();
  try {
    const data=await Promise.race([
      (async()=>{
        const response=await fetch("http://127.0.0.1:8765/api/chat/rotation_context",{
          method:"POST",headers:{"Content-Type":"application/json"},
          body:JSON.stringify({rotation_id:record.rotation_id,role:record.role,
            old_url:record.old_url,project_url:record.project_url,binding:record.binding,
            protocol:2,page_url:page,stage}),signal:controller.signal,
          cache:"no-store",redirect:"error"
        });
        return response.ok ? await response.json() : null;
      })(),
      new Promise(resolve=>{timer=setTimeout(()=>{controller.abort();resolve(null);},5000);})
    ]);
    return data?.ok===true && data.allowed===true &&
      (stage==="open_authority" || (!data.done && !data.sent && !data.legacy));
  } catch (_) {return false;}
  finally {clearTimeout(timer);}
}

async function rotationMessage(msg, sender) {
  const tab = sender?.tab;
  if (!Number.isInteger(tab?.id) || tab.id < 0 || !Number.isInteger(tab.windowId) ||
      (sender.frameId != null && sender.frameId !== 0)) {
    return { ok: false, error: "Fila sursă nu este confirmată." };
  }
  const session = chrome.storage.session;
  const local = chrome.storage.local;
  const live = (await session.get(ROTATIONS))[ROTATIONS] || [];
  const records = (await local.get(ROTATIONS))[ROTATIONS] || live.map(x=>({...x}));
  const bound = r => live.some(x => x.rotation_id === r.rotation_id &&
    x.tab_id === r.tab_id && x.window_id === r.window_id);
  const markLive = r => {
    const i=live.findIndex(x=>x.rotation_id===r.rotation_id);
    const copy={rotation_id:r.rotation_id,tab_id:r.tab_id,window_id:r.window_id};
    if(i<0) live.push(copy); else live[i]=copy;
  };
  const save = async () => {
    await local.set({[ROTATIONS]:records});
    await session.set({[ROTATIONS]:live});
  };
  const from = rotationUrl(tab.url);
  const tabCurrent=async(id,windowId,page)=>{
    try {
      const current=await chrome.tabs.get(id);
      return current.id===id && current.windowId===windowId &&
        rotationUrl(current.url)===page &&
        (!current.pendingUrl || rotationUrl(current.pendingUrl)===page);
    } catch (_) {return false;}
  };
  if (msg.type === "NEXUS_ROTATION_OPEN") {
    const old = rotationUrl(msg.old_url);
    const match = PROJECT_CHAT.exec(old);
    const project = match && match[1] + "/project";
    if (!match || from !== old || rotationUrl(msg.project_url) !== project ||
        typeof msg.rotation_id !== "string" || !/^ROT-[a-fA-F0-9]{32}$/.test(msg.rotation_id) ||
        typeof msg.role !== "string" || !/^[A-Za-z0-9_-]{1,64}$/.test(msg.role) ||
        /^(?:CODEX|NEMOTRON$|OLLAMA_LOCAL$)/i.test(msg.role)) {
      return { ok: false, error: "Rol, proiect sau conversație NAZERA neconfirmată." };
    }
    const sourceCurrent=()=>tabCurrent(tab.id,tab.windowId,old);
    if (!await sourceCurrent()) {
      return { ok: false, error: "Fila sursă s-a schimbat." };
    }
    const denied={ok:false,error:"Transfer suspendat sau autoritate neconfirmată."};
    let record = records.find(r => r.old_url === old || r.rotation_id === msg.rotation_id);
    const duplicate = Boolean(record);
    if (record) {
      if (record.rotation_id !== msg.rotation_id || record.old_url !== old || record.role !== msg.role ||
          !Number.isInteger(record.tab_id) || (!bound(record) && record.state!=="finished")) {
        return { ok: false, error: "Există deja un transfer rezervat. Verifică Echipa AI." };
      }
    } else {
      record = { rotation_id: msg.rotation_id, old_url: old, project_url: project, role: msg.role,
        window_id: tab.windowId, state: "reserved", binding:msg.rotation_id,
        send_state:"prepared", arm_count:0 };
      if (!await rotationAuthority(record,old,"open_authority")) return denied;
      records.push(record);
      // A failure between reservation and binding must not open another tab.
      await save();
      // Storage and tab lookup are asynchronous. Reconfirm after both.
      // Only this live invocation can prove create was never invoked.
      if (!await sourceCurrent() || !await rotationAuthority(record,old,"open_authority") ||
          !await sourceCurrent()) {
        records.splice(records.indexOf(record),1);
        await save();
        return denied;
      }
      const child = await chrome.tabs.create({ windowId: tab.windowId, url: "about:blank", active: false });
      if (!Number.isInteger(child?.id) || child.id === tab.id || child.windowId !== tab.windowId) {
        return { ok: false, error: "Fila creată nu a putut fi identificată." };
      }
      record.tab_id = child.id;
      record.state = "bound";
      markLive(record);
      await save();
    }
    if (record.state === "bound") {
      if (!await sourceCurrent()) return denied;
      const current = await chrome.tabs.get(record.tab_id);
      const destination = rotationUrl(current.pendingUrl || current.url);
      if (current.windowId !== record.window_id ||
          (destination !== "about:blank" && destination !== project)) {
        return { ok: false, error: "Destinația filei noi s-a schimbat." };
      }
      if (destination === "about:blank") {
        if (!await rotationAuthority({...record,binding:record.binding||record.rotation_id},old,"open_authority"))
          return denied; // keep the exact bound blank tab for later continuation
        // Authority covers the ledger, not the live Chrome destination.
        // Re-read both tabs after the wait; the bound target must still be blank.
        if (!await sourceCurrent() || !bound(record) || record.tab_id===tab.id ||
            !await tabCurrent(record.tab_id,record.window_id,"about:blank"))
          return {ok:false,error:"Fila sursă sau destinația filei noi s-a schimbat."};
        await chrome.tabs.update(record.tab_id, { url: project });
      }
      record.state = "opened";
      await save();
    }
    return { ok: true, tab_id: record.tab_id, duplicate };
  }

  let record = records.find(r => r.tab_id === tab.id && bound(r) && r.state !== "finished");
  const current = await chrome.tabs.get(tab.id);
  if (current.windowId !== tab.windowId || rotationUrl(current.url) !== from ||
      (current.pendingUrl && rotationUrl(current.pendingUrl) !== from)) {
    return {ok:false,error:"Verificarea așteaptă stabilizarea filei."};
  }
  // Browser restarts clear storage.session. Restore a unique exact known new
  // URL (readback only), or a tab-scoped token; never trust a reused numeric ID.
  if (!record && msg.type==="NEXUS_ROTATION_CONTEXT" && typeof msg.resume_token==="string") {
    const candidates=records.filter(r=>r.state!=="finished" && !bound(r) &&
      (r.new_url===from || (r.binding && r.binding===msg.resume_token &&
       (from===r.project_url && !r.new_url ||
        r.send_state==="attempted" && !r.new_url && PROJECT_CHAT.exec(from)?.[1]+"/project"===r.project_url && from!==r.old_url))));
    if(candidates.length>1) return {ok:false,error:"Restaurarea transferului este ambiguă."};
    const saved=candidates[0];
    if (saved) {
      const matches=(await chrome.tabs.query({url:["https://chatgpt.com/*"]})).filter(t=>rotationUrl(t.pendingUrl||t.url)===from);
      if(matches.length!==1 || matches[0].id!==tab.id)
        return {ok:false,error:"Restaurarea filei este ambiguă; nu repet transferul."};
      saved.tab_id=tab.id; saved.window_id=tab.windowId;
      markLive(saved); await save(); record=saved;
    }
  }
  if (!record) {
    return msg.type==="NEXUS_ROTATION_CONTEXT"?{ok:true,rotation:null}:
      {ok:false,error:"Niciun transfer activ în această filă."};
  }
  // Migrate old same-session bindings without asserting that any old intent
  // was never clicked. The server independently fences legacy intents.
  if (!record.binding) {
    record.binding=record.rotation_id;
    record.send_state="prepared";
    record.arm_count=0;
    markLive(record);
    await save();
  }
  const {rotation_id,old_url,project_url,role,binding}=record;
  const inProject=PROJECT_CHAT.exec(from);
  const isNew=Boolean(inProject && inProject[1]+"/project"===project_url && from!==old_url);
  if (msg.type==="NEXUS_ROTATION_CONTEXT") {
    if (from===project_url && !record.new_url) {
      if (record.state!=="landing") {record.state="landing";await save();}
    } else if (isNew && record.state==="landing" && (!record.new_url || record.new_url===from)) {
      if (!record.new_url) {record.new_url=from;await save();}
    } else {
      return {ok:false,error:"Fila nu este în proiectul și conversația așteptate."};
    }
    return {ok:true,rotation:{rotation_id,old_url,project_url,role,binding},
      send_state:record.send_state,arm_count:record.arm_count||0};
  }
  if (rotation_id!==msg.rotation_id || binding!==msg.binding)
    return {ok:false,error:"Transferul nu corespunde filei."};
  if (["NEXUS_ROTATION_ARM","NEXUS_ROTATION_DISARM"].includes(msg.type)) {
    if (from!==project_url || record.new_url || typeof msg.nonce!=="string" ||
        !/^[a-zA-Z0-9_-]{1,100}$/.test(msg.nonce))
      return {ok:false,error:"Acțiune în altă destinație."};
    if (msg.type==="NEXUS_ROTATION_ARM") {
      if (record.send_state!=="prepared" || (record.arm_count||0)>=4)
        return {ok:true,granted:false};
      record.send_state="attempted";
      record.arm_nonce=msg.nonce;
      record.arm_count=(record.arm_count||0)+1;
      await save();
      return {ok:true,granted:true};
    }
    // Only the live caller that has not invoked click may release its own
    // exact nonce. No timeout or restart infers non-submission.
    if (record.send_state==="attempted" && record.arm_nonce===msg.nonce) {
      record.send_state="prepared";
      delete record.arm_nonce;
      await save();
    }
    return {ok:true};
  }
  if (msg.type==="NEXUS_ROTATION_ACTIVATE") {
    if (from!==project_url || record.send_state!=="prepared" || record.focused)
      return {ok:true,granted:false};
    if (!await rotationAuthority(record,from)) return {ok:true,granted:false};
    record.focused=true;
    await save();
    if (!await tabCurrent(tab.id,record.window_id,from) ||
        !await rotationAuthority(record,from) ||
        !bound(record) || record.tab_id!==tab.id ||
        !await tabCurrent(tab.id,record.window_id,from)) {
      // No focus call made; preserve eligibility on resumption.
      delete record.focused;
      await save();
      return {ok:true,granted:false};
    }
    await chrome.tabs.update(tab.id,{active:true});
    return {ok:true,granted:true};
  }
  if (!isNew || record.new_url!==from)
    return {ok:false,error:"Transferul nu corespunde conversației noi."};
  record.state="finished";
  await save();
  return {ok:true};
}

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (!msg) return false;
  if (msg.type==="NEXUS_RECOVERY_ORIGINS") {
    recoveryOpenQueue=recoveryOpenQueue.then(()=>openRecoveryOrigin(msg,sender)).catch(()=>({ok:false}));
    recoveryOpenQueue.then(sendResponse);
    return true;
  }
  if (["NEXUS_ROTATION_OPEN", "NEXUS_ROTATION_CONTEXT", "NEXUS_ROTATION_FINISH",
      "NEXUS_ROTATION_ARM","NEXUS_ROTATION_DISARM","NEXUS_ROTATION_ACTIVATE"].includes(msg.type)) {
    // Serialize the read-reserve-create-bind sequence across concurrent notices.
    rotationQueue = rotationQueue.then(() => rotationMessage(msg, sender)).catch(() => ({
      ok: false, error: "Nu pot verifica fila sau starea transferului. Conversația veche rămâne asociată."
    }));
    rotationQueue.then(sendResponse).catch(() => {});
    return true;
  }

  if (msg.type === "NEXUS_ACTIVATE_TAB" && sender && sender.tab && sender.tab.id) {
    chrome.tabs.update(sender.tab.id, { active: true }, () => {
      sendResponse({ ok: !chrome.runtime.lastError });
    });
    return true;
  }

  if (msg.type === "NEXUS_WATCH_DOWNLOAD") {
    const source = normalizedConversation(msg.conversation_url);
    const senderSource = normalizedConversation(sender.tab?.url);
    if (!source || source !== senderSource || !sender.tab?.id) {
      sendResponse({ ok: false, error: "Proveniența filei nu poate fi verificată" });
      return true;
    }
    if (activeDownloadWatches.has(source)) {
      sendResponse({ ok: false, error: "Altă descărcare este urmărită în aceeași conversație" });
      return true;
    }
    const watchId = crypto.randomUUID();
    const watch = { id: watchId, source, tabId: sender.tab.id, result: null, waiter: null };
    activeDownloadWatches.set(source, watch);
    downloadWatchesById.set(watchId, watch);
    const startedAt = Date.now();
    let expectedUrl = "";
    if (msg.expected_url) {
      try {
        const url = new URL(msg.expected_url, sender.tab.url);
        if (["https:", "http:", "blob:"].includes(url.protocol)) expectedUrl = url.href;
      } catch (_) { /* Buttons and sandbox links have no HTTP URL to bind. */ }
    }
    if (!expectedUrl || new URL(expectedUrl).origin !== new URL(source).origin) {
      activeDownloadWatches.delete(source);
      downloadWatchesById.delete(watchId);
      sendResponse({ ok: false, error: "Linkul nu oferă un URL verificabil pentru această filă" });
      return true;
    }
    const expectedName = String(msg.expected_name || "").split(/[\\/]/).pop();
    let done = false;
    const timer = setTimeout(() => {
      if (!done) {
        finish({ ok: false, error: "Descărcare neconfirmată sau fără proveniență exactă" });
      }
    }, 30000);
    function finish(result) {
      if (done) return;
      done = true;
      clearTimeout(timer);
      activeDownloadWatches.delete(source);
      chrome.downloads.onCreated.removeListener(onCreated);
      chrome.downloads.onChanged.removeListener(onChanged);
      watch.result = result;
      if (watch.waiter) {
        watch.waiter(result);
        downloadWatchesById.delete(watchId);
      } else {
        setTimeout(() => downloadWatchesById.delete(watchId), 15000);
      }
    }
    let downloadId = null;
    function check(id) {
      chrome.downloads.search({ id }, (items) => {
        if (done) return;
        const item = (items || [])[0];
        if (!downloadMatches(item, source, expectedUrl, expectedName, startedAt)) {
          finish({ ok: false, error: "Proveniență descărcare neconfirmată" });
        } else if (item.state === "interrupted") {
          finish({ ok: false, error: "Descărcare întreruptă" });
        } else if (item.state === "complete") {
          if (item.totalBytes >= 0 && item.bytesReceived !== item.totalBytes) {
            finish({ ok: false, error: "Descărcare incompletă" });
          } else {
            finish({ ok: true, id, url: item.finalUrl || item.url, filename: item.filename, mime: item.mime || "" });
          }
        }
      });
    }
    function onCreated(item) {
      if (done || downloadId !== null) return;
      if (!downloadMatches(item, source, expectedUrl, expectedName, startedAt)) return;
      downloadId = item.id;
      check(downloadId);
    }
    function onChanged(delta) {
      if (!done && delta.id === downloadId && delta.state) check(downloadId);
    }
    chrome.downloads.onCreated.addListener(onCreated);
    chrome.downloads.onChanged.addListener(onChanged);
    sendResponse({ ok: true, watch_id: watchId });
    return true;
  }

  if (msg.type === "NEXUS_WAIT_DOWNLOAD") {
    const watch = downloadWatchesById.get(msg.watch_id);
    if (!watch || watch.tabId !== sender.tab?.id || watch.source !== normalizedConversation(sender.tab?.url)) {
      sendResponse({ ok: false, error: "Urmărirea descărcării nu aparține acestei file" });
      return true;
    }
    if (watch.result) {
      downloadWatchesById.delete(watch.id);
      sendResponse(watch.result);
    } else if (watch.waiter) {
      sendResponse({ ok: false, error: "Urmărire duplicată" });
    } else {
      watch.waiter = sendResponse;
    }
    return true;
  }

  if (msg.type === "NEXUS_FETCH_BYTES") {
    fetch(msg.url, { credentials: "include" })
      .then(async (res) => {
        if (!res.ok) {
          sendResponse({ ok: false, status: res.status });
          return;
        }
        const buf = await res.arrayBuffer();
        const bytes = new Uint8Array(buf);
        let bin = "";
        for (let i = 0; i < bytes.length; i += 0x8000) {
          bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
        }
        sendResponse({ ok: true, content_b64: btoa(bin), size_bytes: bytes.length });
      })
      .catch((err) => sendResponse({ ok: false, error: err ? err.message : "Fetch bytes error" }));
    return true;
  }

  if (msg.type !== "NEXUS_FETCH") return false;
  fetch(msg.url, msg.options || {})
    .then(async (res) => {
      const text = await res.text();
      sendResponse({ ok: res.ok, status: res.status, text });
    })
    .catch((err) => {
      sendResponse({ ok: false, status: 0, error: err ? err.message : "Fetch error" });
    });
  return true;
});

// Keep background ChatGPT worker tabs alive against Brave/Chrome timer throttling
if (typeof chrome !== "undefined" && chrome.alarms) {
  const ensureAlarm = () => {
    chrome.alarms.create("nexus_wake_poll", { periodInMinutes: 0.5 });
  };
  ensureAlarm();
  if (chrome.runtime && chrome.runtime.onInstalled) {
    chrome.runtime.onInstalled.addListener(ensureAlarm);
  }
  if (chrome.runtime && chrome.runtime.onStartup) {
    chrome.runtime.onStartup.addListener(ensureAlarm);
  }
  chrome.alarms.onAlarm.addListener((alarm) => {
    if (!alarm || alarm.name !== "nexus_wake_poll") return;
    chrome.tabs.query({ url: ["https://chatgpt.com/*"] }, (tabs) => {
      for (const tab of tabs || []) {
        if (tab && tab.id) {
          chrome.tabs.sendMessage(tab.id, { type: "NEXUS_WAKE_POLL" }, () => {
            void chrome.runtime.lastError;
          });
        }
      }
    });
  });
}
