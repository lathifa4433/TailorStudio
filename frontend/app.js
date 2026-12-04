const API_BASE = window.API_BASE || "";

const fabricGrid = document.getElementById("fabricGrid");
const dropzone = document.getElementById("dropzone");
const photoInput = document.getElementById("photoInput");
const dropzoneEmpty = document.getElementById("dropzoneEmpty");
const photoPreview = document.getElementById("photoPreview");
const chosenFabricWrap = document.getElementById("chosenFabricWrap");
const chosenFabric = document.getElementById("chosenFabric");
const fabricSourceMenu = document.getElementById("fabricSourceMenu");
const menuUploadFabricBtn = document.getElementById("menuUploadFabricBtn");
const menuCameraCaptureBtn = document.getElementById("menuCameraCaptureBtn");
const tryonBtn = document.getElementById("tryonBtn");
const fittingStatus = document.getElementById("fittingStatus");
const resultFrame = document.getElementById("resultFrame");
const resultActions = document.getElementById("resultActions");
const downloadPngBtn = document.getElementById("downloadPngBtn");
const downloadJpgBtn = document.getElementById("downloadJpgBtn");

const customFabricInput = document.getElementById("customFabricInput");
const customFabricError = document.getElementById("customFabricError");

const manageFabricsBtn = document.getElementById("manageFabricsBtn");
const manageFabricsModal = document.getElementById("manageFabricsModal");
const manageModalCloseBtn = document.getElementById("manageModalCloseBtn");
const manageFabricForm = document.getElementById("manageFabricForm");
const manageFormTitle = document.getElementById("manageFormTitle");
const cancelEditFabricBtn = document.getElementById("cancelEditFabricBtn");
const manageFabricName = document.getElementById("manageFabricName");
const manageFabricDesc = document.getElementById("manageFabricDesc");
const manageFabricImageInput = document.getElementById("manageFabricImageInput");
const manageImageHint = document.getElementById("manageImageHint");
const manageFabricPreview = document.getElementById("manageFabricPreview");
const manageFabricPreviewEmpty = document.getElementById("manageFabricPreviewEmpty");
const manageFabricFeedback = document.getElementById("manageFabricFeedback");
const saveManagedFabricBtn = document.getElementById("saveManagedFabricBtn");
const manageFabricsList = document.getElementById("manageFabricsList");

const cameraModal = document.getElementById("cameraModal");
const cameraCloseBtn = document.getElementById("cameraCloseBtn");
const cameraLiveWrap = document.getElementById("cameraLiveWrap");
const cameraVideo = document.getElementById("cameraVideo");
const cameraStatus = document.getElementById("cameraStatus");
const cameraCapturedWrap = document.getElementById("cameraCapturedWrap");
const cameraCapturedPreview = document.getElementById("cameraCapturedPreview");
const cameraCanvas = document.getElementById("cameraCanvas");
const cameraError = document.getElementById("cameraError");
const cameraCaptureBtn = document.getElementById("cameraCaptureBtn");
const cameraUseBtn = document.getElementById("cameraUseBtn");
const cameraRetakeBtn = document.getElementById("cameraRetakeBtn");
const cameraRetryBtn = document.getElementById("cameraRetryBtn");
const cameraCancelBtn = document.getElementById("cameraCancelBtn");

const MAX_FABRIC_BYTES = 10 * 1024 * 1024;
const ALLOWED_FABRIC_TYPES = new Set(["image/png", "image/jpeg"]);
const ALLOWED_FABRIC_EXTS = /\.(png|jpe?g)$/i;

let allFabrics = [];
let editingFabricId = null;
let manageImageFile = null;
let selectedFabric = null;
let customFabricFile = null;
let customFabricDataUrl = "";
let customFabricWasCaptured = false;
let activeFabricSource = null; // "preset" | "custom" | null
let uploadedFile = null;
let cameraStream = null;
let capturedFabricFile = null;
let capturedPreviewUrl = "";

// ---------- fabric wall ----------
async function loadFabrics() {
  try {
    const res = await fetch(`${API_BASE}/api/fabrics`);
    const fabrics = await res.json();
    allFabrics = Array.isArray(fabrics) ? fabrics : [];
    fabricGrid.innerHTML = "";
    allFabrics.forEach((f, i) => {
      const card = document.createElement("div");
      card.className = "fabric-card";
      card.dataset.id = f.id;
      if (selectedFabric && activeFabricSource === "preset" && selectedFabric.id === f.id) {
        card.classList.add("is-selected");
      }

      const img = document.createElement("img");
      img.src = `${API_BASE}${f.image_url}`;
      img.alt = `${f.label} fabric swatch`;
      img.loading = "lazy";

      const labelRow = document.createElement("div");
      labelRow.className = "fabric-card__label";
      const titleSpan = document.createElement("span");
      titleSpan.textContent = `${String(i + 1).padStart(2, "0")} — ${f.label}`;
      const tagSpan = document.createElement("span");
      tagSpan.textContent = f.is_builtin ? "bolt" : "added";
      labelRow.appendChild(titleSpan);
      labelRow.appendChild(tagSpan);

      card.appendChild(img);
      card.appendChild(labelRow);

      if (f.description) {
        const desc = document.createElement("p");
        desc.className = "fabric-card__desc";
        desc.textContent = f.description;
        card.appendChild(desc);
      }

      card.addEventListener("click", () => selectFabric(f, card));
      fabricGrid.appendChild(card);
    });

    if (activeFabricSource === "preset" && selectedFabric) {
      const updated = allFabrics.find((f) => f.id === selectedFabric.id);
      if (updated) {
        selectedFabric = updated;
        renderChosenFabric(`${API_BASE}${updated.image_url}`, updated.label, updated.label);
      } else {
        selectedFabric = null;
        activeFabricSource = null;
        chosenFabric.innerHTML = `
          <span class="chosen-fabric__empty">
            <span class="dropzone__icon" aria-hidden="true">🧵</span>
            <strong>Choose or Capture Your Fabric</strong>
            <span class="chosen-fabric__sub">Upload a fabric image or capture it using your camera.</span>
          </span>`;
        updateTryonButton();
      }
    }

    if (manageFabricsModal && manageFabricsModal.open) {
      renderManageFabricsList();
    }
  } catch (err) {
    fabricGrid.innerHTML = `<p style="font-family: var(--mono); color: var(--text-muted);">
      Couldn't reach the fabric library. Is the backend running at ${API_BASE}?</p>`;
  }
}

function renderChosenFabric(imgSrc, nameText, altText) {
  chosenFabric.innerHTML = "";
  const img = document.createElement("img");
  img.src = imgSrc;
  img.alt = altText;
  const span = document.createElement("span");
  span.className = "chosen-fabric__name";
  span.textContent = nameText;
  const hint = document.createElement("span");
  hint.className = "chosen-fabric__change";
  hint.textContent = "Click to change or capture fabric";
  chosenFabric.appendChild(img);
  chosenFabric.appendChild(span);
  chosenFabric.appendChild(hint);
}

function selectFabric(fabric, cardEl) {
  clearCustomFabricError();
  selectedFabric = fabric;
  activeFabricSource = "preset";
  document.querySelectorAll(".fabric-card").forEach(c => c.classList.remove("is-selected"));
  cardEl.classList.add("is-selected");

  renderChosenFabric(`${API_BASE}${fabric.image_url}`, fabric.label, fabric.label);
  updateTryonButton();
  document.getElementById("try").scrollIntoView({ behavior: "smooth", block: "start" });
}

function activateCustomFabric(scrollToTry = false) {
  if (!customFabricFile || !customFabricDataUrl) return;
  selectedFabric = null;
  activeFabricSource = "custom";
  document.querySelectorAll(".fabric-card").forEach(c => c.classList.remove("is-selected"));

  const prefix = customFabricWasCaptured ? "Captured Fabric" : "Custom Fabric";
  renderChosenFabric(
    customFabricDataUrl,
    `${prefix} — ${customFabricFile.name}`,
    `${prefix}: ${customFabricFile.name}`
  );
  updateTryonButton();
  if (scrollToTry) {
    document.getElementById("try").scrollIntoView({ behavior: "smooth", block: "start" });
  }
}

// ---------- custom fabric upload ----------
function showCustomFabricError(message) {
  customFabricError.textContent = message;
  customFabricError.hidden = false;
  customFabricInput.setAttribute("aria-invalid", "true");
}

function clearCustomFabricError() {
  customFabricError.textContent = "";
  customFabricError.hidden = true;
  customFabricInput.removeAttribute("aria-invalid");
}

function formatBytes(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function handleCustomFabric(file, options = {}) {
  const { fromCamera = false, scrollToTry = false } = options;
  clearCustomFabricError();
  if (!file) return;

  const validType = ALLOWED_FABRIC_TYPES.has(file.type) || ALLOWED_FABRIC_EXTS.test(file.name || "");
  if (!validType) {
    showCustomFabricError("Unsupported file format. Please upload a PNG, JPG, or JPEG fabric image.");
    customFabricInput.value = "";
    return;
  }
  if (file.size === 0) {
    showCustomFabricError("The selected file is empty. Please choose a valid fabric image.");
    customFabricInput.value = "";
    return;
  }
  if (file.size > MAX_FABRIC_BYTES) {
    showCustomFabricError(`File is too large (${formatBytes(file.size)}). Maximum allowed size is 10 MB.`);
    customFabricInput.value = "";
    return;
  }

  const reader = new FileReader();
  reader.onerror = () => {
    showCustomFabricError("Could not read this file. Please try another PNG or JPG image.");
  };
  reader.onload = (e) => {
    const dataUrl = e.target.result;
    const probe = new Image();
    probe.onerror = () => {
      showCustomFabricError("This file appears to be corrupted or not a valid image.");
      customFabricInput.value = "";
    };
    probe.onload = () => {
      customFabricFile = file;
      customFabricDataUrl = dataUrl;
      customFabricWasCaptured = fromCamera;
      activateCustomFabric(scrollToTry);
    };
    probe.src = dataUrl;
  };
  reader.readAsDataURL(file);
}

function openFabricMenu(focusFirst = false) {
  fabricSourceMenu.hidden = false;
  chosenFabric.setAttribute("aria-expanded", "true");
  if (focusFirst) {
    menuUploadFabricBtn.focus();
  }
}

function closeFabricMenu(restoreFocus = false) {
  if (fabricSourceMenu.hidden) return;
  fabricSourceMenu.hidden = true;
  chosenFabric.setAttribute("aria-expanded", "false");
  if (restoreFocus) {
    chosenFabric.focus();
  }
}

chosenFabric.addEventListener("click", (e) => {
  e.stopPropagation();
  if (fabricSourceMenu.hidden) {
    openFabricMenu(e.detail === 0);
  } else {
    closeFabricMenu(false);
  }
});

chosenFabric.addEventListener("keydown", (e) => {
  if (e.key === "ArrowDown") {
    e.preventDefault();
    openFabricMenu(true);
  }
});

fabricSourceMenu.addEventListener("keydown", (e) => {
  const items = [menuUploadFabricBtn, menuCameraCaptureBtn];
  const idx = items.indexOf(document.activeElement);
  if (e.key === "Escape") {
    e.preventDefault();
    closeFabricMenu(true);
  } else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
    e.preventDefault();
    const next = e.key === "ArrowDown" ? (idx + 1) % items.length : (idx - 1 + items.length) % items.length;
    items[next].focus();
  } else if (e.key === "Tab") {
    closeFabricMenu(false);
  }
});

document.addEventListener("click", (e) => {
  if (!chosenFabricWrap.contains(e.target)) {
    closeFabricMenu(false);
  }
});

chosenFabricWrap.addEventListener("dragover", (e) => {
  e.preventDefault();
  chosenFabricWrap.classList.add("is-dragover");
});
chosenFabricWrap.addEventListener("dragleave", (e) => {
  if (!chosenFabricWrap.contains(e.relatedTarget)) {
    chosenFabricWrap.classList.remove("is-dragover");
  }
});
chosenFabricWrap.addEventListener("drop", (e) => {
  e.preventDefault();
  chosenFabricWrap.classList.remove("is-dragover");
  closeFabricMenu(false);
  if (e.dataTransfer.files.length) handleCustomFabric(e.dataTransfer.files[0]);
});

customFabricInput.addEventListener("change", (e) => {
  if (e.target.files.length) handleCustomFabric(e.target.files[0]);
});
menuUploadFabricBtn.addEventListener("click", () => {
  closeFabricMenu(false);
  customFabricInput.value = "";
  customFabricInput.click();
});

// ---------- real-time fabric camera capture ----------
function stopCameraStream() {
  if (cameraStream) {
    cameraStream.getTracks().forEach((track) => track.stop());
    cameraStream = null;
  }
  cameraVideo.srcObject = null;
}

function clearCapturedPreview() {
  capturedFabricFile = null;
  if (capturedPreviewUrl) {
    URL.revokeObjectURL(capturedPreviewUrl);
    capturedPreviewUrl = "";
  }
  cameraCapturedPreview.src = "";
}

function showCameraError(message, canRetry = true) {
  cameraError.textContent = message;
  cameraError.hidden = false;
  cameraStatus.hidden = true;
  cameraCaptureBtn.hidden = true;
  cameraCaptureBtn.disabled = true;
  cameraUseBtn.hidden = true;
  cameraRetakeBtn.hidden = true;
  cameraRetryBtn.hidden = !canRetry;
}

function clearCameraError() {
  cameraError.textContent = "";
  cameraError.hidden = true;
}

function setCameraView(mode) {
  // mode: "live" | "captured"
  const isCaptured = mode === "captured";
  cameraLiveWrap.hidden = isCaptured;
  cameraCapturedWrap.hidden = !isCaptured;
  cameraCaptureBtn.hidden = isCaptured;
  cameraUseBtn.hidden = !isCaptured;
  cameraRetakeBtn.hidden = !isCaptured;
  cameraRetryBtn.hidden = true;
}

function getCameraErrorMessage(err) {
  const name = err && err.name ? err.name : "";
  if (name === "NotAllowedError" || name === "PermissionDeniedError") {
    return "Camera permission was denied. Please allow camera access in your browser settings and try again, or choose an image file instead.";
  }
  if (name === "NotFoundError" || name === "DevicesNotFoundError") {
    return "No camera was found on this device. Please connect a camera or use Choose Fabric to upload an image.";
  }
  if (name === "NotReadableError" || name === "TrackStartError") {
    return "Your camera appears to be in use by another app. Close the other app and click Try Again.";
  }
  if (name === "SecurityError") {
    return "Camera access requires HTTPS or localhost.";
  }
  return "Unable to access the device camera. Please check permissions or use Choose Fabric instead.";
}

async function startCamera() {
  stopCameraStream();
  clearCapturedPreview();
  clearCameraError();
  setCameraView("live");
  cameraCaptureBtn.disabled = true;
  cameraStatus.textContent = "Requesting camera permission…";
  cameraStatus.hidden = false;

  if (!navigator.mediaDevices || typeof navigator.mediaDevices.getUserMedia !== "function") {
    const insecure = !window.isSecureContext;
    showCameraError(
      insecure
        ? "Camera access requires a secure HTTPS connection or localhost."
        : "Your browser does not support camera capture. Please use Choose Fabric to upload an image.",
      false
    );
    return;
  }

  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 }, height: { ideal: 960 } },
      audio: false,
    });
  } catch (err) {
    if (err && (err.name === "OverconstrainedError" || err.name === "ConstraintNotSatisfiedError")) {
      try {
        stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
      } catch (fallbackErr) {
        showCameraError(getCameraErrorMessage(fallbackErr));
        return;
      }
    } else {
      showCameraError(getCameraErrorMessage(err));
      return;
    }
  }

  // If the dialog was closed while waiting for permission, stop immediately
  if (!cameraModal.open) {
    stream.getTracks().forEach((track) => track.stop());
    return;
  }

  cameraStream = stream;
  cameraVideo.srcObject = stream;

  try {
    await cameraVideo.play();
  } catch (_) {
    // autoplay may still populate frames; loadedmetadata below unlocks capture
  }

  const markReady = () => {
    if (cameraVideo.videoWidth > 0 && cameraVideo.videoHeight > 0) {
      cameraStatus.hidden = true;
      cameraCaptureBtn.disabled = false;
    }
  };

  if (cameraVideo.videoWidth > 0 && cameraVideo.videoHeight > 0) {
    markReady();
  } else {
    cameraVideo.addEventListener("loadedmetadata", markReady, { once: true });
    cameraVideo.addEventListener("loadeddata", markReady, { once: true });
    cameraVideo.addEventListener("playing", markReady, { once: true });
  }
}

function openCameraModal() {
  if (typeof cameraModal.showModal === "function") {
    cameraModal.showModal();
  } else {
    cameraModal.setAttribute("open", "");
  }
  startCamera();
}

function closeCameraModal() {
  stopCameraStream();
  clearCapturedPreview();
  if (cameraModal.open && typeof cameraModal.close === "function") {
    cameraModal.close();
  } else {
    cameraModal.removeAttribute("open");
  }
}

function captureFabricFrame() {
  const vw = cameraVideo.videoWidth;
  const vh = cameraVideo.videoHeight;
  if (!vw || !vh) {
    showCameraError("Camera feed is not ready yet. Please wait a moment and try again.");
    return;
  }

  cameraCanvas.width = vw;
  cameraCanvas.height = vh;
  const ctx = cameraCanvas.getContext("2d");
  ctx.drawImage(cameraVideo, 0, 0, vw, vh);

  // Stop live stream immediately once frame is captured
  stopCameraStream();

  cameraCanvas.toBlob((blob) => {
    if (!blob) {
      showCameraError("Could not capture an image frame. Please click Try Again.");
      return;
    }
    clearCapturedPreview();
    capturedFabricFile = new File([blob], "captured-fabric.jpg", { type: "image/jpeg" });
    capturedPreviewUrl = URL.createObjectURL(blob);
    cameraCapturedPreview.src = capturedPreviewUrl;
    setCameraView("captured");
  }, "image/jpeg", 0.92);
}

menuCameraCaptureBtn.addEventListener("click", () => {
  closeFabricMenu(false);
  openCameraModal();
});
cameraCloseBtn.addEventListener("click", closeCameraModal);
cameraCancelBtn.addEventListener("click", closeCameraModal);
cameraCaptureBtn.addEventListener("click", captureFabricFrame);
cameraRetakeBtn.addEventListener("click", startCamera);
cameraRetryBtn.addEventListener("click", startCamera);
cameraUseBtn.addEventListener("click", () => {
  if (!capturedFabricFile) return;
  const fileToUse = capturedFabricFile;
  closeCameraModal();
  handleCustomFabric(fileToUse, { fromCamera: true, scrollToTry: false });
});
cameraModal.addEventListener("close", () => {
  stopCameraStream();
  clearCapturedPreview();
  clearCameraError();
});
window.addEventListener("pagehide", stopCameraStream);

// ---------- fabric management (add / edit / delete) ----------
function setManageFeedback(message, isError = false) {
  if (!message) {
    manageFabricFeedback.textContent = "";
    manageFabricFeedback.hidden = true;
    manageFabricFeedback.classList.remove("is-error");
    return;
  }
  manageFabricFeedback.textContent = message;
  manageFabricFeedback.classList.toggle("is-error", isError);
  manageFabricFeedback.setAttribute("role", isError ? "alert" : "status");
  manageFabricFeedback.hidden = false;
}

function setManagePreview(src) {
  if (src) {
    manageFabricPreview.src = src;
    manageFabricPreview.hidden = false;
    manageFabricPreviewEmpty.hidden = true;
  } else {
    manageFabricPreview.src = "";
    manageFabricPreview.hidden = true;
    manageFabricPreviewEmpty.hidden = false;
  }
}

function resetManageForm(clearFeedback = true) {
  editingFabricId = null;
  manageImageFile = null;
  manageFabricForm.reset();
  manageFormTitle.textContent = "Add New Fabric";
  saveManagedFabricBtn.textContent = "Save Fabric";
  cancelEditFabricBtn.hidden = true;
  manageImageHint.textContent = "(PNG, JPG, JPEG · max 10 MB)";
  setManagePreview("");
  if (clearFeedback) setManageFeedback("");
}

function startEditingFabric(fabric) {
  editingFabricId = fabric.id;
  manageImageFile = null;
  manageFabricImageInput.value = "";
  manageFabricName.value = fabric.label || "";
  manageFabricDesc.value = fabric.description || "";
  manageFormTitle.textContent = `Edit Fabric — ${fabric.label}`;
  saveManagedFabricBtn.textContent = "Save Changes";
  cancelEditFabricBtn.hidden = false;
  manageImageHint.textContent = "(optional when editing — leave blank to keep current image)";
  setManagePreview(`${API_BASE}${fabric.image_url}`);
  setManageFeedback("");
  manageFabricName.focus();
}

function renderManageFabricsList() {
  manageFabricsList.innerHTML = "";
  allFabrics.forEach((f) => {
    const li = document.createElement("li");
    li.className = "manage-item";
    li.dataset.id = f.id;

    const img = document.createElement("img");
    img.className = "manage-item__thumb";
    img.src = `${API_BASE}${f.image_url}`;
    img.alt = f.label;

    const info = document.createElement("div");
    info.className = "manage-item__info";
    const top = document.createElement("div");
    top.className = "manage-item__top";
    const nameEl = document.createElement("span");
    nameEl.className = "manage-item__name";
    nameEl.textContent = f.label;
    const tag = document.createElement("span");
    tag.className = f.is_builtin ? "manage-item__tag" : "manage-item__tag manage-item__tag--owner";
    tag.textContent = f.is_builtin ? "Predefined" : "Owner Added";
    top.appendChild(nameEl);
    top.appendChild(tag);
    info.appendChild(top);

    if (f.description) {
      const descEl = document.createElement("p");
      descEl.className = "manage-item__desc";
      descEl.textContent = f.description;
      info.appendChild(descEl);
    }

    const actions = document.createElement("div");
    actions.className = "manage-item__actions";

    const editBtn = document.createElement("button");
    editBtn.type = "button";
    editBtn.className = "btn btn--ghost manage-item__btn";
    editBtn.textContent = "Edit";
    editBtn.setAttribute("aria-label", `Edit ${f.label}`);
    editBtn.addEventListener("click", () => startEditingFabric(f));
    actions.appendChild(editBtn);

    if (f.is_builtin) {
      const protectedBadge = document.createElement("span");
      protectedBadge.className = "manage-item__protected";
      protectedBadge.textContent = "Protected";
      actions.appendChild(protectedBadge);
    } else {
      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "btn btn--ghost manage-item__btn manage-item__btn--danger";
      delBtn.textContent = "Delete";
      delBtn.setAttribute("aria-label", `Delete ${f.label}`);
      delBtn.addEventListener("click", () => {
        delBtn.hidden = true;
        const confirmBtn = document.createElement("button");
        confirmBtn.type = "button";
        confirmBtn.className = "btn btn--primary manage-item__btn";
        confirmBtn.textContent = "Confirm Delete";
        const cancelBtn = document.createElement("button");
        cancelBtn.type = "button";
        cancelBtn.className = "btn btn--ghost manage-item__btn";
        cancelBtn.textContent = "Cancel";

        cancelBtn.addEventListener("click", () => {
          confirmBtn.remove();
          cancelBtn.remove();
          delBtn.hidden = false;
        });

        confirmBtn.addEventListener("click", async () => {
          confirmBtn.disabled = true;
          cancelBtn.disabled = true;
          try {
            const res = await fetch(`${API_BASE}/api/fabrics/${encodeURIComponent(f.id)}`, { method: "DELETE" });
            const data = await res.json();
            if (!res.ok) throw new Error(data.error || "Could not delete fabric.");
            if (editingFabricId === f.id) resetManageForm(false);
            setManageFeedback(`Deleted "${f.label}".`);
            await loadFabrics();
            await setHeroSwatch();
          } catch (err) {
            setManageFeedback(err.message, true);
            confirmBtn.remove();
            cancelBtn.remove();
            delBtn.hidden = false;
          }
        });

        actions.appendChild(confirmBtn);
        actions.appendChild(cancelBtn);
      });
      actions.appendChild(delBtn);
    }

    li.appendChild(img);
    li.appendChild(info);
    li.appendChild(actions);
    manageFabricsList.appendChild(li);
  });
}

function handleManageImageSelection(file) {
  setManageFeedback("");
  if (!file) {
    manageImageFile = null;
    if (!editingFabricId) setManagePreview("");
    return;
  }

  const validType = ALLOWED_FABRIC_TYPES.has(file.type) || ALLOWED_FABRIC_EXTS.test(file.name || "");
  if (!validType) {
    setManageFeedback("Unsupported image format. Please select a PNG, JPG, or JPEG image.", true);
    manageFabricImageInput.value = "";
    manageImageFile = null;
    return;
  }
  if (file.size === 0) {
    setManageFeedback("The selected image file is empty.", true);
    manageFabricImageInput.value = "";
    manageImageFile = null;
    return;
  }
  if (file.size > MAX_FABRIC_BYTES) {
    setManageFeedback(`Image is too large (${formatBytes(file.size)}). Maximum allowed size is 10 MB.`, true);
    manageFabricImageInput.value = "";
    manageImageFile = null;
    return;
  }

  const reader = new FileReader();
  reader.onerror = () => setManageFeedback("Could not read the selected image.", true);
  reader.onload = (e) => {
    const dataUrl = e.target.result;
    const probe = new Image();
    probe.onerror = () => {
      setManageFeedback("Selected file appears corrupted or is not a valid image.", true);
      manageFabricImageInput.value = "";
      manageImageFile = null;
    };
    probe.onload = () => {
      manageImageFile = file;
      setManagePreview(dataUrl);
    };
    probe.src = dataUrl;
  };
  reader.readAsDataURL(file);
}

manageFabricsBtn.addEventListener("click", async () => {
  resetManageForm(true);
  await loadFabrics();
  renderManageFabricsList();
  if (typeof manageFabricsModal.showModal === "function") {
    manageFabricsModal.showModal();
  } else {
    manageFabricsModal.setAttribute("open", "");
  }
});

manageModalCloseBtn.addEventListener("click", () => {
  if (manageFabricsModal.open && typeof manageFabricsModal.close === "function") {
    manageFabricsModal.close();
  } else {
    manageFabricsModal.removeAttribute("open");
  }
});

cancelEditFabricBtn.addEventListener("click", () => resetManageForm(true));

manageFabricImageInput.addEventListener("change", (e) => {
  handleManageImageSelection(e.target.files[0]);
});

manageFabricForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  setManageFeedback("");

  const label = manageFabricName.value.trim();
  const description = manageFabricDesc.value.trim();
  if (!label) {
    setManageFeedback("Please enter a fabric name.", true);
    manageFabricName.focus();
    return;
  }
  if (!editingFabricId && !manageImageFile) {
    setManageFeedback("Please choose a fabric image to upload.", true);
    manageFabricImageInput.focus();
    return;
  }

  const fd = new FormData();
  fd.append("label", label);
  fd.append("description", description);
  if (manageImageFile) {
    fd.append("image", manageImageFile);
  }

  saveManagedFabricBtn.disabled = true;
  try {
    const url = editingFabricId
      ? `${API_BASE}/api/fabrics/${encodeURIComponent(editingFabricId)}`
      : `${API_BASE}/api/fabrics`;
    const method = editingFabricId ? "PUT" : "POST";
    const res = await fetch(url, { method, body: fd });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Could not save fabric.");

    const actionWord = editingFabricId ? "Updated" : "Added";
    resetManageForm(false);
    setManageFeedback(`${actionWord} "${data.label}".`);
    await loadFabrics();
    await setHeroSwatch();
  } catch (err) {
    setManageFeedback(err.message, true);
  } finally {
    saveManagedFabricBtn.disabled = false;
  }
});

// ---------- photo upload ----------
dropzone.addEventListener("click", () => photoInput.click());
dropzone.addEventListener("dragover", (e) => { e.preventDefault(); dropzone.style.borderColor = "var(--rust)"; });
dropzone.addEventListener("dragleave", () => { dropzone.style.borderColor = ""; });
dropzone.addEventListener("drop", (e) => {
  e.preventDefault();
  dropzone.style.borderColor = "";
  if (e.dataTransfer.files.length) handlePhoto(e.dataTransfer.files[0]);
});
photoInput.addEventListener("change", (e) => {
  if (e.target.files.length) handlePhoto(e.target.files[0]);
});

function handlePhoto(file) {
  if (!file.type.startsWith("image/")) return;
  uploadedFile = file;
  const reader = new FileReader();
  reader.onload = (e) => {
    photoPreview.src = e.target.result;
    photoPreview.hidden = false;
    dropzoneEmpty.hidden = true;
  };
  reader.readAsDataURL(file);
  updateTryonButton();
}

function hasChosenFabric() {
  return (activeFabricSource === "custom" && !!customFabricFile) ||
         (activeFabricSource === "preset" && !!selectedFabric);
}

function updateTryonButton() {
  tryonBtn.disabled = !(uploadedFile && hasChosenFabric());
}

function slugifyLabel(text) {
  return (text || "result")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "") || "result";
}

function setDownloadLinks(resultFilename, fabric) {
  const slug = slugifyLabel(fabric && (fabric.label || fabric.id));
  const encodedFile = encodeURIComponent(resultFilename);
  const encodedFabric = encodeURIComponent(fabric && fabric.id ? fabric.id : "");

  downloadPngBtn.href = `${API_BASE}/api/download/${encodedFile}?format=png&fabric=${encodedFabric}`;
  downloadPngBtn.download = `tailorstudio-${slug}-tryon.png`;

  downloadJpgBtn.href = `${API_BASE}/api/download/${encodedFile}?format=jpg&fabric=${encodedFabric}`;
  downloadJpgBtn.download = `tailorstudio-${slug}-tryon.jpg`;

  resultActions.hidden = false;
}

function clearDownloadLinks() {
  resultActions.hidden = true;
  downloadPngBtn.href = "#";
  downloadJpgBtn.href = "#";
}

// ---------- run try-on ----------
tryonBtn.addEventListener("click", async () => {
  if (!uploadedFile || !hasChosenFabric()) return;
  const usingCustom = activeFabricSource === "custom" && !!customFabricFile;
  const fabricMeta = usingCustom
    ? {
        id: customFabricWasCaptured ? "captured-fabric" : "custom-fabric",
        label: customFabricWasCaptured ? "Captured Fabric" : "Custom Fabric",
      }
    : selectedFabric;

  tryonBtn.disabled = true;
  clearDownloadLinks();
  fittingStatus.textContent = `Draping ${fabricMeta.label} onto your photo…`;
  resultFrame.innerHTML = `<p class="result-frame__empty">Working on it…</p>`;

  const formData = new FormData();
  formData.append("photo", uploadedFile);
  if (usingCustom) {
    formData.append("custom_fabric", customFabricFile);
  } else {
    formData.append("fabric_id", selectedFabric.id);
  }

  try {
    const res = await fetch(`${API_BASE}/api/tryon`, { method: "POST", body: formData });
    const data = await res.json();
    if (!res.ok || data.error) throw new Error(data.error || "Something went wrong");

    const resultFilename = data.result_filename || (data.result_url ? data.result_url.split("/").pop() : "");
    resultFrame.innerHTML = "";
    const resultImg = document.createElement("img");
    resultImg.src = `${API_BASE}${data.result_url}`;
    resultImg.alt = `Preview wearing ${fabricMeta.label}`;
    resultFrame.appendChild(resultImg);

    fittingStatus.textContent = `Done — previewing ${fabricMeta.label}.`;
    if (resultFilename) {
      setDownloadLinks(resultFilename, fabricMeta);
    }
  } catch (err) {
    clearDownloadLinks();
    resultFrame.innerHTML = `<p class="result-frame__empty">Couldn't generate a preview: ${err.message}</p>`;
    fittingStatus.textContent = "";
  } finally {
    updateTryonButton();
  }
});

async function setHeroSwatch() {
  try {
    const res = await fetch(`${API_BASE}/api/fabrics`);
    const fabrics = await res.json();
    const pick = fabrics.find(f => f.id === "fabric_04_blue_check") || fabrics[0];
    if (pick) {
      const img = document.getElementById("heroSwatch");
      img.src = `${API_BASE}${pick.image_url}`;
      document.querySelector(".swatch-tag").textContent =
        `${pick.id.slice(7, 9)} — ${pick.label}`;
    }
  } catch (_) { /* header stays as placeholder if backend isn't up yet */ }
}

loadFabrics();
setHeroSwatch();
