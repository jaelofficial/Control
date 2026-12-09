let token = "";
let socket = null;
let monitors = [];
let pendingFrameMonitor = 0;
let zoom = 1;
let pointerStates = new Map();
let remoteCursors = {};
let lastMoveSentAt = 0;
const MOUSE_MOVE_INTERVAL = 1000 / 30;
const $ = (id) => document.getElementById(id);
const SAVED_TOKEN_KEY = "control.savedAccessToken";
const rememberedToken = localStorage.getItem(SAVED_TOKEN_KEY);
if (rememberedToken) {
  $("token").value = rememberedToken;
  $("remember-device").checked = true;
}

$("toggle-token-visibility").addEventListener("click", () => {
  const field = $("token");
  const reveal = field.type === "password";
  field.type = reveal ? "text" : "password";
  $("toggle-token-visibility").textContent = reveal ? "Hide" : "Show";
  $("toggle-token-visibility").setAttribute("aria-label", reveal ? "Hide access token" : "Show access token");
  $("toggle-token-visibility").setAttribute("aria-pressed", String(reveal));
});

$("forget-device").addEventListener("click", () => {
  localStorage.removeItem(SAVED_TOKEN_KEY);
  $("token").value = "";
  $("remember-device").checked = false;
  token = "";
  $("login-error").textContent = "Saved access removed from this phone.";
});

function setConnected(connected) {
  $("connection").textContent = connected ? "Connected" : "Offline";
  $("connection").classList.toggle("online", connected);
  $("login").hidden = connected;
  $("remote").hidden = !connected;
}

async function api(path, body) {
  const response = await fetch(path, {
    method: body ? "POST" : "GET",
    headers: {"X-Control-Token": token, ...(body ? {"Content-Type":"application/json"} : {})},
    body: body ? JSON.stringify(body) : undefined
  });
  if (!response.ok) {
    let message = "Request failed";
    try { message = (await response.json()).detail || message; } catch (_) {}
    throw new Error(message);
  }
  return response;
}

function sendSocket(data) {
  if (socket && socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify(data));
}

function sendMouseMove(monitor, x, y, force = false) {
  const now = performance.now();
  if (!force && now - lastMoveSentAt < MOUSE_MOVE_INTERVAL) return;
  lastMoveSentAt = now;
  sendSocket({type:"mouse", action:"move", monitor, x, y});
}

function updateZoom() {
  document.querySelectorAll(".remote-screen").forEach((canvas) => {
    canvas.style.width = (zoom * 100) + "%";
  });
  $("zoom-level").textContent = Math.round(zoom * 100) + "%";
  Object.keys(remoteCursors).forEach((id) => {
    const p = remoteCursors[id];
    setCursorPosition(Number(id), p.x, p.y);
  });
}

function buildMonitors(items) {
  monitors = items || [];
  const grid = $("screen-grid");
  const select = $("display-select");
  grid.innerHTML = "";
  select.innerHTML = "";
  monitors.forEach((monitor) => {
    const option = document.createElement("option");
    option.value = String(monitor.id);
    option.textContent = "Screen " + (monitor.id + 1);
    select.appendChild(option);

    const tile = document.createElement("div");
    tile.className = "monitor-tile";
    tile.dataset.monitor = String(monitor.id);
    tile.innerHTML =
      '<div class="monitor-label">Screen ' + (monitor.id + 1) + ' · ' +
      monitor.width + ' × ' + monitor.height + '</div>' +
      '<div class="screen-viewport">' +
      '<canvas class="remote-screen" aria-label="Remote screen. Tap to click and drag to move or select."></canvas>' +
      '<div class="remote-cursor" aria-hidden="true" hidden></div>' +
      '<div class="screen-hint">Waiting for screen frame…</div></div>';
    grid.appendChild(tile);
    attachScreenControls(tile);
  });

  if (monitors.length > 1) {
    const both = document.createElement("option");
    both.value = "both";
    both.textContent = "Both screens";
    select.appendChild(both);
    $("display-options").hidden = false;
  } else {
    $("display-options").hidden = true;
  }
  applyDisplaySelection();
}

function applyDisplaySelection() {
  const selected = $("display-select").value || "0";
  const both = selected === "both";
  $("screen-grid").classList.toggle("both", both);
  document.querySelectorAll(".monitor-tile").forEach((tile) => {
    tile.hidden = !both && tile.dataset.monitor !== selected;
  });
  Object.keys(remoteCursors).forEach((id) => {
    const p = remoteCursors[id];
    setCursorPosition(Number(id), p.x, p.y);
  });
}
$("display-select").addEventListener("change", applyDisplaySelection);

function connectSocket() {
  const scheme = location.protocol === "https:" ? "wss:" : "ws:";
  socket = new WebSocket(scheme + "//" + location.host + "/ws/remote");
  socket.binaryType = "blob";
  socket.addEventListener("open", () => {
    $("stream-status").textContent = "Authenticating…";
    socket.send(JSON.stringify({type:"auth", token:token}));
  });
  socket.addEventListener("message", async (event) => {
    if (typeof event.data === "string") {
      try {
        const message = JSON.parse(event.data);
        if (message.type === "ready") {
          buildMonitors(message.monitors || [{id:0,width:message.width,height:message.height,left:0,top:0}]);
          $("screen-dimensions").textContent = monitors.length + (monitors.length === 1 ? " display" : " displays");
          $("stream-status").textContent = "Live screen";
        } else if (message.type === "frame") {
          pendingFrameMonitor = message.monitor;
        } else if (message.type === "cursor") {
          setCursorPosition(message.monitor, message.x, message.y);
        } else if (message.type === "error") {
          $("stream-status").textContent = message.message;
        }
      } catch (_) {}
      return;
    }
    try {
      const frameMonitor = pendingFrameMonitor;
      const bitmap = await createImageBitmap(event.data);
      const tile = document.querySelector('.monitor-tile[data-monitor="' + frameMonitor + '"]');
      if (tile) {
        const canvas = tile.querySelector(".remote-screen");
        if (canvas.width !== bitmap.width || canvas.height !== bitmap.height) {
          canvas.width = bitmap.width;
          canvas.height = bitmap.height;
        }
        canvas.getContext("2d", {alpha:false}).drawImage(bitmap, 0, 0);
        tile.querySelector(".screen-hint").hidden = true;
      }
      bitmap.close();
      $("stream-status").textContent = "Live screen · target up to 15 FPS";
    } catch (error) {
      console.error("Could not display screen frame", error);
    }
  });
  socket.addEventListener("close", () => {
    if (!$("remote").hidden) {
      $("stream-status").textContent = "Stream disconnected";
      setConnected(false);
    }
  });
  socket.addEventListener("error", () => {
    $("stream-status").textContent = "Connection error";
  });
}

$("connect").addEventListener("click", async () => {
  token = $("token").value.trim();
  try {
    await api("/api/status");
    await api("/api/screen");
    if ($("remember-device").checked) {
      localStorage.setItem(SAVED_TOKEN_KEY, token);
    } else {
      localStorage.removeItem(SAVED_TOKEN_KEY);
    }
    setConnected(true);
    $("login-error").textContent = "";
    connectSocket();
  } catch (error) {
    $("login-error").textContent = error.message;
  }
});

function screenPoint(event, canvas) {
  const rect = canvas.getBoundingClientRect();
  return {
    x: Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width)),
    y: Math.max(0, Math.min(1, (event.clientY - rect.top) / rect.height))
  };
}

function setCursorPosition(monitorId, x, y) {
  remoteCursors[monitorId] = {x:x,y:y};
  const tile = document.querySelector('.monitor-tile[data-monitor="' + monitorId + '"]');
  if (!tile) return;
  const cursor = tile.querySelector(".remote-cursor");
  const viewport = tile.querySelector(".screen-viewport").getBoundingClientRect();
  const canvas = tile.querySelector(".remote-screen").getBoundingClientRect();
  cursor.style.left = (canvas.left - viewport.left + x * canvas.width) + "px";
  cursor.style.top = (canvas.top - viewport.top + y * canvas.height) + "px";
  cursor.hidden = false;
}

function attachScreenControls(tile) {
  const canvas = tile.querySelector(".remote-screen");
  const monitorId = Number(tile.dataset.monitor);
  tile.querySelector(".screen-viewport").addEventListener("scroll", () => {
    const p = remoteCursors[monitorId];
    if (p) setCursorPosition(monitorId, p.x, p.y);
  });

  canvas.addEventListener("contextmenu", (event) => {
    event.preventDefault();
    const p = screenPoint(event, canvas);
    setCursorPosition(monitorId, p.x, p.y);
    sendSocket({type:"mouse",action:"right_click",monitor:monitorId,x:p.x,y:p.y});
  });

  // Touch taps click; finger movement updates the remote cursor. Keep the
  // listeners passive so the browser can still handle native page scrolling.
  let touchStart = null;
  canvas.addEventListener("touchstart", (event) => {
    if (event.touches.length !== 1) {
      touchStart = null;
      return;
    }
    const touch = event.touches[0];
    touchStart = {x:touch.clientX,y:touch.clientY,moved:false};
  }, {passive:true});

  canvas.addEventListener("touchmove", (event) => {
    if (!touchStart || event.touches.length !== 1) {
      touchStart = null;
      return;
    }
    const touch = event.touches[0];
    if (Math.hypot(touch.clientX-touchStart.x,touch.clientY-touchStart.y) > 8) {
      touchStart.moved = true;
    }
    const p = screenPoint(touch, canvas);
    setCursorPosition(monitorId,p.x,p.y);
    sendMouseMove(monitorId,p.x,p.y);
  }, {passive:true});

  canvas.addEventListener("touchend", (event) => {
    if (!touchStart) return;
    const state = touchStart;
    touchStart = null;
    if (event.changedTouches.length !== 1) return;
    const touch = event.changedTouches[0];
    const p = screenPoint(touch, canvas);
    setCursorPosition(monitorId,p.x,p.y);
    sendMouseMove(monitorId,p.x,p.y,true);
    if (!state.moved) {
      sendSocket({type:"mouse",action:"click",monitor:monitorId,x:p.x,y:p.y});
    }
  }, {passive:true});

  canvas.addEventListener("touchcancel", () => { touchStart = null; }, {passive:true});

  // Mouse and pen retain full drag/select behavior. Touch is excluded above.
  canvas.addEventListener("pointerdown", (event) => {
    if (event.pointerType === "touch") return;
    if (event.button !== 0) return;
    event.preventDefault();
    canvas.setPointerCapture(event.pointerId);
    const p = screenPoint(event, canvas);
    pointerStates.set(event.pointerId, {monitor:monitorId,start:p,last:p,clientX:event.clientX,clientY:event.clientY,drag:false});
    setCursorPosition(monitorId,p.x,p.y);
    sendSocket({type:"mouse",action:"move",monitor:monitorId,x:p.x,y:p.y});
  });

  canvas.addEventListener("pointermove", (event) => {
    if (event.pointerType === "touch") return;
    const p = screenPoint(event, canvas);
    setCursorPosition(monitorId,p.x,p.y);
    const state = pointerStates.get(event.pointerId);
    if (!state) {
      sendMouseMove(monitorId,p.x,p.y);
      return;
    }
    const distance = Math.hypot(event.clientX-state.clientX,event.clientY-state.clientY);
    if (!state.drag && distance >= 8) {
      state.drag = true;
      sendSocket({type:"mouse",action:"down",monitor:monitorId,x:state.start.x,y:state.start.y});
    }
    if (state.drag) sendMouseMove(monitorId,p.x,p.y);
    state.last = p;
  });

  function release(event,cancelled) {
    const state = pointerStates.get(event.pointerId);
    if (!state) return;
    const p = screenPoint(event,canvas);
    if (state.drag) {
      sendSocket({type:"mouse",action:"up",monitor:monitorId,x:p.x,y:p.y});
    } else if (!cancelled) {
      sendMouseMove(monitorId,p.x,p.y,true);
      sendSocket({type:"mouse",action:"click",monitor:monitorId,x:p.x,y:p.y});
    }
    pointerStates.delete(event.pointerId);
  }
  canvas.addEventListener("pointerup",(event)=>release(event,false));
  canvas.addEventListener("pointercancel",(event)=>release(event,true));
  canvas.addEventListener("lostpointercapture",(event)=>{
    const state=pointerStates.get(event.pointerId);
    if(state && state.drag) sendSocket({type:"mouse",action:"up",monitor:monitorId,x:state.last.x,y:state.last.y});
    pointerStates.delete(event.pointerId);
  });
}
$("zoom-in").onclick = () => { zoom = Math.min(2.5,zoom+0.25); updateZoom(); };
$("zoom-out").onclick = () => { zoom = Math.max(0.5,zoom-0.25); updateZoom(); };
$("zoom-fit").onclick = () => { zoom = 1; updateZoom(); };

$("send-text").onclick = () => {
  const value = $("typing").value;
  if (value) {
    sendSocket({type:"keyboard",action:"type",text:value});
    $("typing").value = "";
  }
};
$("typing").addEventListener("keydown",(event)=>{if(event.key==="Enter")$("send-text").click();});
$("enter-key").onclick = () => sendSocket({type:"keyboard",action:"key",key:"enter"});
$("esc-key").onclick = () => sendSocket({type:"keyboard",action:"key",key:"esc"});
$("win-key").onclick = () => sendSocket({type:"keyboard",action:"key",key:"win"});
$("ctrl-alt-del").onclick = () => sendSocket({type:"keyboard",action:"hotkey",keys:["ctrl","alt","delete"]});

$("open-target").onclick = async () => {
  try {
    await api("/api/open",{path:$("target").value});
    $("open-result").textContent = "Opened on laptop.";
  } catch (error) {
    $("open-result").textContent = error.message;
  }
};

async function browseFiles(path) {
  const query = path ? "?path=" + encodeURIComponent(path) : "";
  $("file-status").textContent = "Loading folder…";
  try {
    const response = await api("/api/files" + query);
    const data = await response.json();
    $("file-path").value = data.current;
    const list = $("file-list");
    list.replaceChildren();
    if (data.parent) {
      const up = document.createElement("button");
      up.className = "file-entry secondary";
      up.textContent = data.parent === "This PC" ? "⬆ This PC" : "⬆ .. (Parent folder)";
      up.addEventListener("click", () => browseFiles(data.parent));
      list.appendChild(up);
    }
    for (const item of data.items) {
      const row = document.createElement("div");
      row.className = "file-entry";
      const name = document.createElement("span");
      name.className = "file-name";
      name.textContent = (item.is_dir ? "📁 " : "📄 ") + item.name;
      row.appendChild(name);
      if (item.is_dir) {
        const open = document.createElement("button");
        open.className = "secondary";
        open.textContent = "Open";
        open.addEventListener("click", () => browseFiles(item.path));
        row.appendChild(open);
      } else {
        const download = document.createElement("button");
        download.className = "secondary";
        download.textContent = "Download";
        download.addEventListener("click", () => downloadFile(item.path, item.name));
        row.appendChild(download);
      }
      const rename = document.createElement("button");
      rename.className = "secondary";
      rename.textContent = "Rename";
      rename.addEventListener("click", async () => {
        const newName = prompt("Enter the new name:", item.name);
        if (!newName || newName === item.name) return;
        try {
          await api("/api/files/rename", {path:item.path,new_name:newName});
          await browseFiles(data.current);
        } catch (error) { $("file-status").textContent = error.message; }
      });
      row.appendChild(rename);
      const remove = document.createElement("button");
      remove.className = "danger small-danger";
      remove.textContent = "Delete";
      remove.addEventListener("click", async () => {
        if (!confirm("Move " + item.name + " to the Windows Recycle Bin?")) return;
        try {
          await api("/api/files/delete", {path:item.path});
          await browseFiles(data.current);
        } catch (error) { $("file-status").textContent = error.message; }
      });
      row.appendChild(remove);
      list.appendChild(row);
    }
    $("file-status").textContent = data.items.length + " item(s). Windows permissions determine which locations you can access.";
  } catch (error) { $("file-status").textContent = error.message; }
}

async function downloadFile(path, name) {
  try {
    const response = await api("/api/files/download?path=" + encodeURIComponent(path));
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = name;
    link.click();
    URL.revokeObjectURL(url);
    $("file-status").textContent = "Download started: " + name;
  } catch (error) { $("file-status").textContent = error.message; }
}

$("file-browse").addEventListener("click", () => browseFiles($("file-path").value.trim()));
$("file-upload-button").addEventListener("click", async () => {
  const chosen = $("file-upload").files[0];
  if (!chosen) { $("file-status").textContent = "Choose a file from your phone first."; return; }
  const data = new FormData();
  data.append("path", $("file-path").value.trim());
  data.append("file", chosen);
  $("file-status").textContent = "Uploading…";
  try {
    const response = await fetch("/api/files/upload", {method:"POST",headers:{"X-Control-Token":token},body:data});
    if (!response.ok) {
      const error = await response.json().catch(()=>({}));
      throw new Error(error.detail || "Upload failed");
    }
    $("file-upload").value = "";
    await browseFiles($("file-path").value.trim());
    $("file-status").textContent = "Upload complete.";
  } catch (error) { $("file-status").textContent = error.message; }
});

$("clipboard-send").addEventListener("click", async () => {
  try {
    await api("/api/clipboard", {text:$("clipboard-text").value});
    $("clipboard-status").textContent = "Text copied to the laptop clipboard.";
  } catch (error) { $("clipboard-status").textContent = error.message; }
});
$("clipboard-read").addEventListener("click", async () => {
  try {
    const response = await api("/api/clipboard");
    const data = await response.json();
    $("clipboard-text").value = data.text || "";
    $("clipboard-status").textContent = "Laptop clipboard retrieved.";
  } catch (error) { $("clipboard-status").textContent = error.message; }
});

$("disconnect").onclick = () => {
  pointerStates.clear();
  remoteCursors = {};
  if (socket) socket.close();
  socket = null;
  token = "";
  $("token").value = localStorage.getItem(SAVED_TOKEN_KEY) || "";
  $("typing").value = "";
  $("screen-grid").innerHTML = "";
  monitors = [];
  setConnected(false);
  $("stream-status").textContent = "Not connected";
};
