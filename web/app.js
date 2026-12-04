let token = "";
let socket = null;
let screenWidth = 0;
let screenHeight = 0;
let zoom = 1;
let pressed = false;
let lastFrameUrl = null;
const $ = (id) => document.getElementById(id);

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

function updateZoom() {
  $("screen").style.width = `${zoom * 100}%`;
  $("zoom-level").textContent = `${Math.round(zoom * 100)}%`;
}

function connectSocket() {
  const scheme = location.protocol === "https:" ? "wss:" : "ws:";
  socket = new WebSocket(`${scheme}//${location.host}/ws/remote`);
  socket.binaryType = "blob";

  socket.addEventListener("open", () => {
    $("stream-status").textContent = "Authenticating…";
    socket.send(JSON.stringify({type:"auth", token}));
  });

  socket.addEventListener("message", async (event) => {
    if (typeof event.data === "string") {
      try {
        const message = JSON.parse(event.data);
        if (message.type === "ready") {
          screenWidth = message.width;
          screenHeight = message.height;
          $("screen-dimensions").textContent = `${screenWidth} × ${screenHeight}`;
          $("stream-status").textContent = "Live screen";
        } else if (message.type === "error") {
          $("stream-status").textContent = message.message;
        }
      } catch (_) {}
      return;
    }

    try {
      const bitmap = await createImageBitmap(event.data);
      const canvas = $("screen");
      if (canvas.width !== bitmap.width || canvas.height !== bitmap.height) {
        canvas.width = bitmap.width;
        canvas.height = bitmap.height;
      }
      const context = canvas.getContext("2d", {alpha:false});
      context.drawImage(bitmap, 0, 0);
      bitmap.close();
      $("screen-hint").hidden = true;
      $("stream-status").textContent = "Live screen · approx. 10 FPS";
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
    // Validate the token before showing the remote controls.
    await api("/api/screen");
    setConnected(true);
    $("login-error").textContent = "";
    connectSocket();
  } catch (error) {
    $("login-error").textContent = error.message;
  }
});

function screenPoint(event) {
  const rect = $("screen").getBoundingClientRect();
  return {
    x: Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width)),
    y: Math.max(0, Math.min(1, (event.clientY - rect.top) / rect.height))
  };
}

const screen = $("screen");
screen.addEventListener("contextmenu", (event) => {
  event.preventDefault();
  const point = screenPoint(event);
  sendSocket({type:"mouse", action:"right_click", ...point});
});

screen.addEventListener("pointerdown", (event) => {
  event.preventDefault();
  screen.setPointerCapture(event.pointerId);
  pressed = true;
  const point = screenPoint(event);
  sendSocket({type:"mouse", action:"down", ...point});
});

screen.addEventListener("pointermove", (event) => {
  if (!pressed) return;
  const point = screenPoint(event);
  sendSocket({type:"mouse", action:"move", ...point});
});

function releasePointer(event) {
  if (!pressed) return;
  pressed = false;
  const point = screenPoint(event);
  sendSocket({type:"mouse", action:"up", ...point});
}
screen.addEventListener("pointerup", releasePointer);
screen.addEventListener("pointercancel", releasePointer);
screen.addEventListener("lostpointercapture", () => {
  if (pressed) {
    pressed = false;
    sendSocket({type:"mouse", action:"up", x:0.5, y:0.5});
  }
});

$("zoom-in").onclick = () => { zoom = Math.min(2.5, zoom + 0.25); updateZoom(); };
$("zoom-out").onclick = () => { zoom = Math.max(0.5, zoom - 0.25); updateZoom(); };
$("zoom-fit").onclick = () => { zoom = 1; updateZoom(); };

$("send-text").onclick = () => {
  const text = $("typing").value;
  if (text) {
    sendSocket({type:"keyboard", action:"type", text});
    $("typing").value = "";
  }
};
$("typing").addEventListener("keydown", (event) => {
  if (event.key === "Enter") $("send-text").click();
});
$("enter-key").onclick = () => sendSocket({type:"keyboard", action:"key", key:"enter"});
$("esc-key").onclick = () => sendSocket({type:"keyboard", action:"key", key:"esc"});
$("win-key").onclick = () => sendSocket({type:"keyboard", action:"key", key:"win"});
$("ctrl-alt-del").onclick = () => sendSocket({type:"keyboard", action:"hotkey", keys:["ctrl","alt","delete"]});

$("open-target").onclick = async () => {
  try {
    await api("/api/open", {path:$("target").value});
    $("open-result").textContent = "Opened on laptop.";
  } catch (error) {
    $("open-result").textContent = error.message;
  }
};

$("disconnect").onclick = () => {
  pressed = false;
  if (socket) socket.close();
  socket = null;
  token = "";
  $("token").value = "";
  $("typing").value = "";
  $("screen").width = 0;
  $("screen").height = 0;
  setConnected(false);
  $("stream-status").textContent = "Not connected";
};
