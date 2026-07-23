(function () {
  "use strict";

  var chatDiv = document.getElementById("chat");
  if (!chatDiv) return;
  var room = chatDiv.dataset.room;
  var messages = document.getElementById("messages");
  var form = document.getElementById("chat-form");
  var input = document.getElementById("chat-input");
  var errorBox = document.getElementById("chat-error");

  var socket = io();

  socket.on("connect", function () {
    socket.emit("join", { room: room });
  });

  function appendMessage(who, text) {
    var li = document.createElement("li");
    li.className = "msg";
    var whoSpan = document.createElement("span");
    whoSpan.className = "who";
    whoSpan.textContent = who + ":";
    var textSpan = document.createElement("span");
    textSpan.className = "text";
    // 서버가 이미 검증한 텍스트지만, DOM에 넣을 때도 textContent만 사용해
    // innerHTML을 통한 XSS 가능성을 원천 차단한다 (심층 방어).
    textSpan.textContent = text;
    li.appendChild(whoSpan);
    li.appendChild(textSpan);
    messages.appendChild(li);
    messages.scrollTop = messages.scrollHeight;
  }

  socket.on("receive_message", function (data) {
    if (data.room !== room) return;
    appendMessage(data.sender, data.content);
  });

  socket.on("chat_error", function (data) {
    errorBox.textContent = data.error;
    errorBox.style.display = "block";
    setTimeout(function () {
      errorBox.style.display = "none";
    }, 4000);
  });

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    var content = input.value.trim();
    if (!content) return;
    socket.emit("send_message", { room: room, content: content });
    input.value = "";
  });
})();
