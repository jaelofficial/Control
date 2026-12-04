let token = "";
let lastPoint = null;
let cursor = {x:0.5,y:0.5};
const $ = (id) => document.getElementById(id);
async function api(path, body) {
  const response = await fetch(path, {method: body ? "POST" : "GET", headers: {"X-Control-Token": token, ...(body ? {"Content-Type":"application/json"} : {})}, body: body ? JSON.stringify(body) : undefined});
  if (!response.ok) throw new Error((await response.json()).detail || "Request failed");
  return response;
}
function setConnected(connected) {
  $("connection").textContent = connected ? "Connected" : "Offline";
  $("connection").classList.toggle("online", connected);
  $("login").hidden = connected;
  $("remote").hidden = !connected;
}
$("connect").addEventListener("click", async () => {
  token = $("token").value.trim();
  try { await api("/api/screen"); setConnected(true); $("login-error").textContent = ""; refreshScreen(); }
  catch (error) { $("login-error").textContent = error.message; }
});
async function refreshScreen() {
  if (!token || $("remote").hidden) return;
  try {
    const response = await api("/api/screen");
    const blob = await response.blob();
    const old = $("screen").dataset.url;
    const url = URL.createObjectURL(blob);
    $("screen").src = url; $("screen").dataset.url = url;
    if (old) URL.revokeObjectURL(old);
    $("screen-hint").hidden = true;
  } catch (_) { setConnected(false); return; }
  setTimeout(refreshScreen, 350);
}
async function sendMouse(action, x=.5, y=.5, amount=0) {
  try { await api("/api/mouse", {action,x,y,amount}); } catch(e) { console.error(e); }
}
document.querySelectorAll("[data-mouse]").forEach(button => button.addEventListener("click", () => sendMouse(button.dataset.mouse)));
$("scroll-up").onclick = () => sendMouse("scroll",.5,.5,4);
$("scroll-down").onclick = () => sendMouse("scroll",.5,.5,-4);
const pad = $("touchpad");
pad.addEventListener("pointerdown", e => { lastPoint={x:e.clientX,y:e.clientY}; pad.setPointerCapture(e.pointerId); });
pad.addEventListener("pointermove", e => {
  if (!lastPoint) return;
  const dx=e.clientX-lastPoint.x, dy=e.clientY-lastPoint.y;
  lastPoint={x:e.clientX,y:e.clientY};
  cursor.x=Math.max(0,Math.min(1,cursor.x+dx/220));
  cursor.y=Math.max(0,Math.min(1,cursor.y+dy/150));
  sendMouse("move",cursor.x,cursor.y);
});
pad.addEventListener("pointerup", () => { lastPoint=null; });
$("send-text").onclick = async () => { const text=$("typing").value; if(text){await api("/api/keyboard",{action:"type",text});$("typing").value="";} };
$("enter-key").onclick = () => api("/api/keyboard",{action:"key",key:"enter"});
$("esc-key").onclick = () => api("/api/keyboard",{action:"key",key:"esc"});
$("win-key").onclick = () => api("/api/keyboard",{action:"key",key:"win"});
$("ctrl-alt-del").onclick = () => api("/api/keyboard",{action:"hotkey",keys:["ctrl","alt","delete"]});
$("open-target").onclick = async () => {
  try { await api("/api/open",{path:$("target").value}); alert("Opened on laptop"); }
  catch(e) { alert(e.message); }
};
$("disconnect").onclick = () => { token=""; cursor={x:.5,y:.5}; $("token").value=""; $("screen").removeAttribute("src"); setConnected(false); };
