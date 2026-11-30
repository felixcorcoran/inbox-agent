/*
 * inbox-agent chat widget. A business adds, before </body>:
 *
 *   <script src="https://THIS-APP/widget.js" data-key="w_..." async></script>
 *
 * It shows a button; the chat itself runs in an iframe served by this app,
 * so it shares no styles, cookies or scripts with the business's page.
 */
(function () {
  var script = document.currentScript;
  if (!script) return;
  var key = script.getAttribute("data-key");
  if (!key || !/^w_[A-Za-z0-9_-]{20,100}$/.test(key)) {
    console.warn("inbox-agent: missing or invalid data-key");
    return;
  }
  var origin = new URL(script.src).origin;
  var label = script.getAttribute("data-label") || "Escríbenos";

  var button = document.createElement("button");
  button.type = "button";
  button.textContent = label;
  button.setAttribute("aria-expanded", "false");
  button.setAttribute("aria-controls", "inbox-agent-chat");
  button.style.cssText =
    "position:fixed;right:16px;bottom:16px;z-index:2147483646;min-height:48px;" +
    "padding:0 20px;border:0;border-radius:999px;background:#1c1917;color:#fff;" +
    "font:600 15px/1 system-ui,sans-serif;box-shadow:0 4px 16px rgba(0,0,0,.25);cursor:pointer";

  var frame = null;

  function toggle() {
    if (!frame) {
      frame = document.createElement("iframe");
      frame.id = "inbox-agent-chat";
      frame.title = "Chat con el negocio";
      frame.src = origin + "/w/" + encodeURIComponent(key);
      frame.style.cssText =
        "position:fixed;right:16px;bottom:76px;z-index:2147483647;border:0;" +
        "width:min(380px,calc(100vw - 32px));height:min(560px,calc(100vh - 100px));" +
        "border-radius:16px;box-shadow:0 8px 32px rgba(0,0,0,.25);background:#fff";
      document.body.appendChild(frame);
    } else {
      frame.hidden = !frame.hidden;
    }
    var open = !frame.hidden;
    button.setAttribute("aria-expanded", String(open));
    button.textContent = open ? "Cerrar" : label;
  }

  button.addEventListener("click", toggle);
  document.body.appendChild(button);
})();
