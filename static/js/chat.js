/* ==========================================================
   Sage - front-end logic for the chat page
   ========================================================== */

let activeConversationId = window.ACTIVE_CONVERSATION_ID || null;

const chatMessages = document.getElementById("chatMessages");
const emptyState = document.getElementById("emptyState");
const chatForm = document.getElementById("chatForm");
const messageInput = document.getElementById("messageInput");
const sendBtn = document.getElementById("sendBtn");
const currentTitleEl = document.getElementById("currentConversationTitle");
const conversationLists = document.querySelectorAll('[id="conversationList"]');
const newChatBtns = document.querySelectorAll('[id="newChatBtn"]');
const summarizeBtn = document.getElementById("summarizeBtn");
const suggestionsWrapper = document.getElementById("suggestionsWrapper");
const suggestionsBox = document.getElementById("suggestionsBox");
const assistantAvatarSrc = window.ASSISTANT_AVATAR_SRC || "";
const userAvatarSrc = window.USER_AVATAR_SRC || "";

// Shown before the user has typed anything, so an empty new chat isn't a
// completely blank page - these submit immediately when tapped, just like
// the AI-generated follow-up chips do.
const STARTER_SUGGESTIONS = [
  "Help me plan my day",
  "Explain a concept simply",
  "Draft a quick email",
  "Give me a writing prompt",
];

let pendingDeleteId = null;

// Self-contained fallback (no network/file dependency) so a missing or
// not-yet-deployed static file shows this instead of a broken-image icon.
const FALLBACK_AVATAR_DATA_URI =
  "data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTkyIiBoZWlnaHQ9IjE5MiIgdmlld0JveD0iMCAwIDE5MiAxOTIiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CiAgPHJlY3Qgd2lkdGg9IjE5MiIgaGVpZ2h0PSIxOTIiIHJ4PSIyOCIgZmlsbD0iIzFFM0IzNiIvPgogIDxjaXJjbGUgY3g9Ijk2IiBjeT0iNzYiIHI9IjM0IiBmaWxsPSIjRjNGNUYzIiBmaWxsLW9wYWNpdHk9IjAuODUiLz4KICA8cGF0aCBkPSJNMzAgMTY4YzYtMzggMzQtNjAgNjYtNjBzNjAgMjIgNjYgNjAiIHN0cm9rZT0iI0YzRjVGMyIgc3Ryb2tlLW9wYWNpdHk9IjAuODUiIHN0cm9rZS13aWR0aD0iMTYiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgZmlsbD0ibm9uZSIvPgo8L3N2Zz4K";

// ---------- Helpers ----------

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}

function scrollToBottom() {
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

function avatarHtml(role) {
  if (role === "user") {
    return userAvatarSrc
      ? `<img src="${userAvatarSrc}" alt="" onerror="this.onerror=null;this.src='${FALLBACK_AVATAR_DATA_URI}';">`
      : window.SageIcons.svg("person-fill");
  }
  return assistantAvatarSrc
    ? `<img src="${assistantAvatarSrc}" alt="" onerror="this.onerror=null;this.src='${FALLBACK_AVATAR_DATA_URI}';">`
    : window.SageIcons.svg("stars");
}

// Render assistant text as sanitized markdown; plain users' text stays literal.
function fillBubble(bubble, role, content) {
  if (role === "assistant" && window.marked && window.DOMPurify) {
    const rawHtml = marked.parse(content, { breaks: true });
    bubble.innerHTML = DOMPurify.sanitize(rawHtml);
    bubble.classList.add("markdown-content");
  } else {
    bubble.innerHTML = escapeHtml(content).replace(/\n/g, "<br>");
  }
}

function clearRegenerateButtons() {
  chatMessages.querySelectorAll(".regenerate-btn").forEach((btn) => btn.remove());
}

// Fallback for contexts where the async Clipboard API is missing or
// blocked - e.g. non-HTTPS origins, or some in-app/mobile webviews.
// document.execCommand is deprecated but still the only thing that
// works there, so try it before giving up.
function legacyCopy(text) {
  const textarea = document.createElement("textarea");
  textarea.value = text;
  textarea.style.position = "fixed";
  textarea.style.opacity = "0";
  textarea.style.left = "-9999px";
  document.body.appendChild(textarea);
  textarea.focus();
  textarea.select();
  let ok = false;
  try {
    ok = document.execCommand("copy");
  } catch (err) {
    ok = false;
  }
  document.body.removeChild(textarea);
  return ok;
}

async function copyToClipboard(text, btn) {
  let ok = false;
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      ok = true;
    } else {
      ok = legacyCopy(text);
    }
  } catch (err) {
    ok = legacyCopy(text);
  }

  const original = btn.innerHTML;
  if (ok) {
    btn.classList.add("copied");
    btn.innerHTML = window.SageIcons.svg("check2");
  } else {
    btn.title = "Couldn't copy - select and copy the text manually";
    btn.innerHTML = window.SageIcons.svg("exclamation-triangle");
  }
  setTimeout(() => {
    btn.classList.remove("copied");
    btn.innerHTML = original;
    btn.title = "Copy";
  }, 1300);
}

async function sendFeedback(id, value, upBtn, downBtn) {
  const alreadyActive = (value === "up" ? upBtn : downBtn).classList.contains("active");
  const newValue = alreadyActive ? null : value;
  try {
    const res = await fetch(`/api/messages/${id}/feedback`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ feedback: newValue }),
    });
    if (!res.ok) return;
  } catch (err) {
    return;
  }
  upBtn.classList.toggle("active", newValue === "up");
  downBtn.classList.toggle("active", newValue === "down");
  upBtn.innerHTML = window.SageIcons.svg(newValue === "up" ? "hand-thumbs-up-fill" : "hand-thumbs-up");
  downBtn.innerHTML = window.SageIcons.svg(newValue === "down" ? "hand-thumbs-down-fill" : "hand-thumbs-down");
}

function buildMessageActions(id, content, feedback, showRegenerate) {
  const wrap = document.createElement("div");
  wrap.className = "message-actions";

  const copyBtn = document.createElement("button");
  copyBtn.type = "button";
  copyBtn.className = "msg-action-btn copy-btn";
  copyBtn.title = "Copy";
  copyBtn.innerHTML = window.SageIcons.svg("clipboard");
  copyBtn.addEventListener("click", () => copyToClipboard(content, copyBtn));
  wrap.appendChild(copyBtn);

  if (showRegenerate) {
    const regenBtn = document.createElement("button");
    regenBtn.type = "button";
    regenBtn.className = "msg-action-btn regenerate-btn";
    regenBtn.title = "Regenerate response";
    regenBtn.innerHTML = window.SageIcons.svg("arrow-clockwise");
    regenBtn.addEventListener("click", () => regenerateResponse(id));
    wrap.appendChild(regenBtn);
  }

  const upBtn = document.createElement("button");
  upBtn.type = "button";
  const downBtn = document.createElement("button");
  downBtn.type = "button";

  upBtn.className = "msg-action-btn feedback-btn feedback-up" + (feedback === "up" ? " active" : "");
  upBtn.title = "Good response";
  upBtn.innerHTML = window.SageIcons.svg(feedback === "up" ? "hand-thumbs-up-fill" : "hand-thumbs-up");
  upBtn.addEventListener("click", () => sendFeedback(id, "up", upBtn, downBtn));

  downBtn.className = "msg-action-btn feedback-btn feedback-down" + (feedback === "down" ? " active" : "");
  downBtn.title = "Poor response";
  downBtn.innerHTML = window.SageIcons.svg(feedback === "down" ? "hand-thumbs-down-fill" : "hand-thumbs-down");
  downBtn.addEventListener("click", () => sendFeedback(id, "down", upBtn, downBtn));

  wrap.appendChild(upBtn);
  wrap.appendChild(downBtn);
  return wrap;
}

function renderMessage(role, content, time, opts) {
  opts = opts || {};
  emptyState.style.display = "none";

  const row = document.createElement("div");
  row.className = `message-row ${role}`;
  if (opts.id) row.dataset.messageId = opts.id;

  const avatar = document.createElement("div");
  avatar.className = `message-avatar ${role}`;
  avatar.innerHTML = avatarHtml(role);

  const col = document.createElement("div");
  col.className = "message-col";

  const bubble = document.createElement("div");
  bubble.className = "message-bubble";
  fillBubble(bubble, role, content);
  col.appendChild(bubble);

  if (role === "assistant" && opts.id) {
    if (opts.showRegenerate) clearRegenerateButtons();
    col.appendChild(buildMessageActions(opts.id, content, opts.feedback || null, !!opts.showRegenerate));
  } else if (time) {
    const t = document.createElement("div");
    t.className = "message-time";
    t.textContent = time;
    col.appendChild(t);
  }

  row.appendChild(avatar);
  row.appendChild(col);
  chatMessages.appendChild(row);
  scrollToBottom();
}

function showTypingIndicator() {
  const row = document.createElement("div");
  row.className = "message-row assistant typing-indicator";
  row.id = "typingIndicator";
  row.innerHTML = `
    <div class="message-avatar assistant">${avatarHtml("assistant")}</div>
    <div class="message-bubble">
      <span class="typing-dot"></span><span class="typing-dot"></span><span class="typing-dot"></span>
    </div>`;
  chatMessages.appendChild(row);
  scrollToBottom();
}

function removeTypingIndicator() {
  const el = document.getElementById("typingIndicator");
  if (el) el.remove();
}

function showStarterSuggestions() {
  suggestionsBox.innerHTML = "";
  STARTER_SUGGESTIONS.forEach((text) => {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "suggestion-chip";
    chip.textContent = text;
    chip.addEventListener("click", () => {
      if (chip.disabled) return;
      suggestionsBox.querySelectorAll(".suggestion-chip").forEach((c) => (c.disabled = true));
      messageInput.value = text;
      suggestionsWrapper.style.display = "none";
      chatForm.requestSubmit();
    });
    suggestionsBox.appendChild(chip);
  });
  suggestionsWrapper.style.display = "block";
}

async function loadSuggestions() {
  if (!activeConversationId) return;
  const requestedConversationId = activeConversationId;
  try {
    const res = await fetch(`/api/conversations/${requestedConversationId}/suggestions`);
    if (activeConversationId !== requestedConversationId) return; // stale - user switched chats

    if (!res.ok) { suggestionsWrapper.style.display = "none"; return; }
    const data = await res.json();
    if (activeConversationId !== requestedConversationId) return; // switched during json parsing

    const raw = data.suggestions || "";
    const items = raw
      .split("\n")
      .map((line) => line.replace(/^\s*[\d]+[.)]\s*/, "").replace(/^[-*]\s*/, "").trim())
      .filter(Boolean)
      .slice(0, 3);

    if (items.length === 0) {
      suggestionsWrapper.style.display = "none";
      return;
    }

    suggestionsBox.innerHTML = "";
    items.forEach((text) => {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "suggestion-chip";
      chip.textContent = text;
      chip.addEventListener("click", () => {
        if (chip.disabled) return;
        suggestionsBox.querySelectorAll(".suggestion-chip").forEach((c) => (c.disabled = true));
        messageInput.value = text;
        suggestionsWrapper.style.display = "none";
        chatForm.requestSubmit();
      });
      suggestionsBox.appendChild(chip);
    });
    suggestionsWrapper.style.display = "block";
  } catch (err) {
    suggestionsWrapper.style.display = "none";
  }
}

async function regenerateResponse(id) {
  if (!activeConversationId) return;
  const requestedConversationId = activeConversationId;
  const row = chatMessages.querySelector(`[data-message-id="${id}"]`);
  if (row) row.remove();
  suggestionsWrapper.style.display = "none";
  showTypingIndicator();

  try {
    const res = await fetch(`/api/conversations/${requestedConversationId}/regenerate`, { method: "POST" });
    const data = await res.json();
    removeTypingIndicator();

    if (activeConversationId !== requestedConversationId) return; // user switched chats mid-regenerate

    if (res.ok) {
      renderMessage("assistant", data.reply, "Just now", { id: data.message_id, showRegenerate: true });
      loadSuggestions();
    } else {
      renderMessage("assistant", data.error || "Couldn't regenerate that response.", "Just now");
    }
  } catch (err) {
    removeTypingIndicator();
    if (activeConversationId === requestedConversationId) {
      renderMessage("assistant", "Network error. Please try again.", "Just now");
    }
  }
}

async function loadConversation(id) {
  activeConversationId = id;
  chatMessages.innerHTML = "";
  suggestionsWrapper.style.display = "none";

  document.querySelectorAll(".conversation-item").forEach((item) => {
    item.classList.toggle("active", parseInt(item.dataset.id) === id);
    if (parseInt(item.dataset.id) === id) {
      currentTitleEl.textContent = item.dataset.title;
    }
  });

  const res = await fetch(`/api/conversations/${id}/messages`);
  if (activeConversationId !== id) return; // user switched to another chat while this was loading

  if (!res.ok) {
    emptyState.style.display = "block";
    console.error("Failed to load conversation", id, res.status);
    return;
  }
  const messages = await res.json();
  if (activeConversationId !== id) return; // switched again during json parsing

  if (messages.length === 0) {
    emptyState.style.display = "block";
  } else {
    emptyState.style.display = "none";
    const lastAssistantIdx = messages.map((m) => m.role).lastIndexOf("assistant");
    messages.forEach((m, idx) => {
      renderMessage(m.role, m.content, m.created_at, {
        id: m.id,
        feedback: m.feedback,
        showRegenerate: idx === lastAssistantIdx,
      });
    });
    if (lastAssistantIdx === messages.length - 1) loadSuggestions();
  }

  summarizeBtn.disabled = false;

  closeMobileSidebar();

  history.replaceState(null, "", `/chat/${id}`);
}

// Closes the mobile off-canvas sidebar, if it's open. Needed after every
// sidebar action (new chat, switching chats) - otherwise on mobile the
// panel just stays covering the screen and it looks like the tap did
// nothing at all.
function closeMobileSidebar() {
  const offcanvasEl = document.getElementById("sidebarOffcanvas");
  const offcanvas = bootstrap.Offcanvas.getInstance(offcanvasEl);
  if (offcanvas) offcanvas.hide();
}

function startNewChat() {
  activeConversationId = null;
  chatMessages.innerHTML = "";
  emptyState.style.display = "block";
  currentTitleEl.textContent = "New Chat";
  summarizeBtn.disabled = true;
  document.querySelectorAll(".conversation-item").forEach((item) => item.classList.remove("active"));
  history.replaceState(null, "", "/chat");
  showStarterSuggestions();
  closeMobileSidebar();
  messageInput.focus();
}

function addConversationToSidebar(id, title) {
  document.querySelectorAll(".conversation-item").forEach((el) => el.classList.remove("active"));

  conversationLists.forEach((list) => {
    const emptyMsg = list.querySelector("p.text-muted");
    if (emptyMsg) emptyMsg.remove();

    const item = document.createElement("div");
    item.className = "conversation-item d-flex align-items-center justify-content-between px-3 py-2 active";
    item.dataset.id = id;
    item.dataset.title = title;
    item.innerHTML = `
      <span class="conv-title text-truncate" title="${escapeHtml(title)}">
        ${window.SageIcons.svg("chat-left-text", "me-1")}${escapeHtml(title)}
      </span>
      <div class="conv-actions">
        
    <button class="btn btn-sm btn-link text-muted p-0 me-2 rename-btn" title="Rename">${window.SageIcons.svg("pencil")}</button>
    <button class="btn btn-sm btn-link text-danger p-0 delete-btn" title="Delete">${window.SageIcons.svg("trash")}</button>
      </div>`;
    list.prepend(item);
    attachConversationItemEvents(item);
  });
}

// ---------- Sending messages ----------

chatForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const text = messageInput.value.trim();
  if (!text) return;

  suggestionsWrapper.style.display = "none";
  renderMessage("user", text, "Just now");
  messageInput.value = "";
  messageInput.style.height = "auto";
  sendBtn.disabled = true;
  showTypingIndicator();

  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ conversation_id: activeConversationId, message: text }),
    });
    const data = await res.json();
    removeTypingIndicator();

    if (res.ok) {
      renderMessage("assistant", data.reply, "Just now", { id: data.message_id, showRegenerate: true });

      const isNew = activeConversationId === null;
      activeConversationId = data.conversation_id;

      if (isNew) {
        const title = text.slice(0, 40) + (text.length > 40 ? "..." : "");
        currentTitleEl.textContent = title;
        addConversationToSidebar(activeConversationId, title);
        history.replaceState(null, "", `/chat/${activeConversationId}`);
      }
      summarizeBtn.disabled = false;
      loadSuggestions();
    } else {
      renderMessage("assistant", "Error: " + (data.error || "Something went wrong."));
    }
  } catch (err) {
    removeTypingIndicator();
    renderMessage("assistant", "Network error. Please try again.");
  } finally {
    sendBtn.disabled = false;
  }
});

// Auto-grow textarea, Enter to send / Shift+Enter for newline
messageInput.addEventListener("input", () => {
  messageInput.style.height = "auto";
  messageInput.style.height = Math.min(messageInput.scrollHeight, 140) + "px";
});
messageInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    chatForm.requestSubmit();
  }
});

// ---------- Sidebar: new chat / rename / delete ----------

newChatBtns.forEach((btn) => btn.addEventListener("click", startNewChat));

function attachConversationItemEvents(item) {
  const id = parseInt(item.dataset.id);

  item.querySelector(".conv-title").addEventListener("click", () => loadConversation(id));

  const renameBtn = item.querySelector(".rename-btn");
  renameBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    const modalEl = document.getElementById("renameModal");
    const modal = new bootstrap.Modal(modalEl);
    const input = document.getElementById("renameInput");
    input.value = item.dataset.title;
    document.getElementById("renameSaveBtn").onclick = async () => {
      const newTitle = input.value.trim();
      if (!newTitle) return;
      await fetch(`/api/conversations/${id}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: newTitle }),
      });
      document.querySelectorAll(`.conversation-item[data-id="${id}"]`).forEach((el) => {
        el.dataset.title = newTitle;
        el.querySelector(".conv-title").innerHTML = `${window.SageIcons.svg("chat-left-text", "me-1")}${escapeHtml(newTitle)}`;
      });
      if (id === activeConversationId) currentTitleEl.textContent = newTitle;
      modal.hide();
    };
    modal.show();
  });

  const deleteBtn = item.querySelector(".delete-btn");
  deleteBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    // A custom modal instead of window.confirm(): native confirm() dialogs
    // are unreliable (silently no-op in some cases) inside installed/
    // standalone mobile PWAs, which is how this app is meant to be used
    // on a phone.
    pendingDeleteId = id;
    const modal = new bootstrap.Modal(document.getElementById("deleteConfirmModal"));
    modal.show();
  });
}

document.getElementById("deleteConfirmBtn").addEventListener("click", async () => {
  const id = pendingDeleteId;
  if (id == null) return;
  const modalEl = document.getElementById("deleteConfirmModal");
  const modal = bootstrap.Modal.getInstance(modalEl) || new bootstrap.Modal(modalEl);

  await fetch(`/api/conversations/${id}`, { method: "DELETE" });
  document.querySelectorAll(`.conversation-item[data-id="${id}"]`).forEach((el) => el.remove());
  if (id === activeConversationId) startNewChat();

  pendingDeleteId = null;
  modal.hide();
});

document.querySelectorAll(".conversation-item").forEach(attachConversationItemEvents);

// ---------- AI Summary ----------

summarizeBtn.addEventListener("click", async () => {
  // Guard kept even though the button is disabled with no active
  // conversation - belt-and-suspenders in case a stray click event
  // slips through before the disabled state is applied.
  if (!activeConversationId) return;

  const modal = new bootstrap.Modal(document.getElementById("summaryModal"));
  const body = document.getElementById("summaryModalBody");
  body.textContent = "Generating summary...";
  modal.show();

  const res = await fetch(`/api/conversations/${activeConversationId}/summarize`, { method: "POST" });
  const data = await res.json();
  body.textContent = data.summary || "No summary available.";
});

// ---------- Init ----------

if (activeConversationId) {
  summarizeBtn.disabled = false;
  loadConversation(activeConversationId);
} else {
  summarizeBtn.disabled = true;
  showStarterSuggestions();
}
