function toggleSection(section) {
  const body = document.getElementById(`${section}-body`);
  const toggle = document.getElementById(`${section}-toggle`);
  body.classList.toggle("collapsed");
  toggle.classList.toggle("collapsed");
}
window.toggleSection = toggleSection;

const vaultList = document.getElementById("vault-list");
const vaultStatus = document.getElementById("vaults-status");
const uploadVault = document.getElementById("upload-vault");
const askVault = document.getElementById("ask-vault");
const askRole = document.getElementById("ask-role");
const uploadStatus = document.getElementById("upload-status");
const askStatus = document.getElementById("ask-status");
const answer = document.getElementById("answer");
const refsContainer = document.getElementById("refs-container");
const documentsSection = document.getElementById("documents-section");
const documentsList = document.getElementById("documents-list");
const documentsHeader = document.getElementById("documents-header");
const documentsStatus = document.getElementById("documents-status");
const copyButton = document.getElementById("copy-answer");
const clearQuestionBtn = document.getElementById("clear-question");
const questionInput = document.getElementById("question");
const brandLogo = document.getElementById("brand-logo");

const setStatus = (el, text, isError = false) => {
  el.textContent = text;
  if (isError) el.classList.add("error");
  else el.classList.remove("error");
};

if (brandLogo) {
  brandLogo.addEventListener("error", () => {
    brandLogo.style.display = "none";
  });
}

if (clearQuestionBtn) {
  clearQuestionBtn.onclick = () => {
    questionInput.value = "";
    questionInput.focus();
  };
}

async function loadVaults(preferredVaultId = null) {
  setStatus(vaultStatus, "Loading...");
  try {
    const res = await fetch("/api/vaults", { cache: "no-store" });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      setStatus(vaultStatus, data.detail || "Failed to load vaults", true);
      return;
    }
    renderVaults(data.vaults || [], preferredVaultId);
    setStatus(vaultStatus, "Loaded");
  } catch {
    setStatus(vaultStatus, "Failed to load vaults", true);
  }
}

function renderVaults(items, preferredVaultId = null) {
  vaultList.innerHTML = "";
  uploadVault.innerHTML = "";
  askVault.innerHTML = "";

  if (!items.length) {
    vaultList.innerHTML = "<div style='color: hsl(var(--muted-foreground)); font-size: 0.875rem;'>No vaults yet</div>";
    return;
  }

  items.forEach(({ id, label }) => {
    const pill = document.createElement("span");
    pill.className = "pill";
    pill.style.cursor = "pointer";
    pill.title = "Click to view documents";

    const labelEl = document.createElement("span");
    labelEl.textContent = label || id;

    const del = document.createElement("button");
    del.className = "delete";
    del.title = "Delete vault";
    del.textContent = "x";
    del.onclick = async (e) => {
      e.stopPropagation();
      if (!confirm(`Delete vault "${label || id}"?`)) return;
      setStatus(vaultStatus, "Deleting...");
      try {
        await fetch(`/api/vaults/${encodeURIComponent(id)}`, { method: "DELETE" });
        await loadVaults();
        setStatus(vaultStatus, "Deleted");
      } catch {
        setStatus(vaultStatus, "Delete failed", true);
      }
    };

    pill.onclick = (e) => {
      if (e.target !== del && !del.contains(e.target)) {
        loadDocuments(id, label || id);
      }
    };

    pill.appendChild(labelEl);
    pill.appendChild(del);
    vaultList.appendChild(pill);

    const opt1 = document.createElement("option");
    opt1.value = id;
    opt1.textContent = label || id;
    uploadVault.appendChild(opt1.cloneNode(true));
    askVault.appendChild(opt1);
  });

  if (preferredVaultId) {
    uploadVault.value = preferredVaultId;
    askVault.value = preferredVaultId;
  }
}

async function loadDocuments(vaultId, label) {
  documentsSection.style.display = "block";
  documentsHeader.textContent = `Documents in "${label}"`;
  documentsList.innerHTML = "";
  setStatus(documentsStatus, "Loading...");
  try {
    const res = await fetch(`/api/vaults/${encodeURIComponent(vaultId)}/documents`);
    const data = await res.json();
    const docs = data.documents || [];
    if (!docs.length) {
      documentsList.innerHTML = "<div style='color: hsl(var(--muted-foreground)); font-size: 0.875rem;'>No documents in this vault yet</div>";
      setStatus(documentsStatus, "No documents found");
      return;
    }

    docs.forEach((doc) => {
      const p = document.createElement("span");
      p.className = "pill";
      p.textContent = doc.display_name || doc.name || "Unknown";
      documentsList.appendChild(p);
    });
    setStatus(documentsStatus, `Found ${docs.length} document${docs.length !== 1 ? "s" : ""}`);
  } catch {
    setStatus(documentsStatus, "Failed to load documents", true);
  }
}

document.getElementById("create-vault").onclick = async () => {
  const name = document.getElementById("new-vault").value.trim();
  if (!name) return;
  setStatus(vaultStatus, "Creating...");
  try {
    const res = await fetch("/api/vaults", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({ name }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      setStatus(vaultStatus, data.detail || "Create failed", true);
      return;
    }
    document.getElementById("new-vault").value = "";
    const createdVaultId = data?.vault?.id || name;
    await loadVaults(createdVaultId);
    setStatus(vaultStatus, "Created");
  } catch {
    setStatus(vaultStatus, "Create failed", true);
  }
};

document.getElementById("upload-form").onsubmit = async (e) => {
  e.preventDefault();
  setStatus(uploadStatus, "Uploading...");

  const formData = new FormData();
  formData.append("vault_id", uploadVault.value);

  const selected = document.getElementById("file-input").files;
  if (!selected.length) {
    setStatus(uploadStatus, "Select at least one file", true);
    return;
  }
  Array.from(selected).forEach((file) => formData.append("files", file));

  try {
    const res = await fetch("/api/upload", { method: "POST", body: formData });
    const data = await res.json();
    if (!res.ok) {
      setStatus(uploadStatus, data.detail || "Upload failed", true);
      return;
    }
    setStatus(uploadStatus, `Uploaded ${data.files?.length || 0} file(s)`);
    document.getElementById("file-input").value = "";
  } catch {
    setStatus(uploadStatus, "Upload failed", true);
  }
};

copyButton.onclick = async () => {
  const answerText = answer.textContent;
  if (!answerText) return;
  try {
    await navigator.clipboard.writeText(answerText);
    const t = copyButton.title;
    copyButton.title = "Copied";
    setTimeout(() => {
      copyButton.title = t;
    }, 1200);
  } catch {
    const textArea = document.createElement("textarea");
    textArea.value = answerText;
    textArea.style.position = "fixed";
    textArea.style.opacity = "0";
    document.body.appendChild(textArea);
    textArea.select();
    document.execCommand("copy");
    document.body.removeChild(textArea);
  }
};

document.getElementById("ask-form").onsubmit = async (e) => {
  e.preventDefault();
  answer.textContent = "";
  refsContainer.innerHTML = "";
  copyButton.style.display = "none";
  setStatus(askStatus, "Thinking...");

  const payload = {
    vault_id: askVault.value,
    role: askRole.value,
    query: questionInput.value.trim(),
  };

  try {
    const res = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      setStatus(askStatus, data.detail || "Request failed", true);
      return;
    }

    answer.textContent = data.answer || "(no text returned)";
    if (data.answer) copyButton.style.display = "inline-flex";

    const refs = document.createElement("div");
    refs.className = "references";
    [
      `rehydrated: ${data.rehydrated}`,
      `tokens: ${data.tokens_rehydrated}`,
      `chunks: ${data.chunks_used}`,
    ].forEach((item) => {
      const pill = document.createElement("span");
      pill.className = "pill";
      pill.textContent = item;
      refs.appendChild(pill);
    });
    refsContainer.appendChild(refs);

    setStatus(askStatus, "Complete");
  } catch {
    setStatus(askStatus, "Request failed", true);
  }
};

loadVaults();
