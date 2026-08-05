/* ==========================================================
   Sage - settings page: logo picker, preview & crop
   ========================================================== */

(function () {
  const cfgEl = document.getElementById("logoConfig");
  if (!cfgEl) return; // not on settings page

  const MAX_BYTES = parseInt(cfgEl.dataset.maxBytes, 10) || 2 * 1024 * 1024;
  const ALLOWED_EXT = cfgEl.dataset.allowedExt.split(",");

  const logoInput = document.getElementById("logoInput");
  const logoPreview = document.getElementById("logoPreview");
  const chooseBtn = document.getElementById("chooseLogoBtn");
  const adjustBtn = document.getElementById("adjustLogoBtn");
  const removeBtn = document.getElementById("removeLogoBtn");
  const fileNameEl = document.getElementById("logoFileName");
  const errorEl = document.getElementById("logoError");

  const cropModalEl = document.getElementById("cropModal");
  const cropImage = document.getElementById("cropImage");
  const cropZoom = document.getElementById("cropZoom");
  const applyCropBtn = document.getElementById("applyCropBtn");
  const cropModal = new bootstrap.Modal(cropModalEl);

  const form = logoInput.closest("form");
  const saveBtn = document.getElementById("profileSaveBtn");
  const saveSpinner = document.getElementById("profileSaveSpinner");

  const originalLogoSrc = logoPreview.src;

  let cropper = null;
  let pendingBlob = null;      // cropped/confirmed image, ready to upload
  let pendingFilename = null;
  let pendingExt = null;       // real extension of pendingBlob's bytes (svg/png/jpg/...)
  let rawObjectUrl = null;     // object URL for the raw picked file (pre-crop)

  chooseBtn.addEventListener("click", () => logoInput.click());

  removeBtn.addEventListener("click", () => resetSelection());

  logoInput.addEventListener("change", () => {
    const file = logoInput.files[0];
    if (!file) return;
    handleFile(file);
  });

  function showError(msg) {
    errorEl.textContent = msg;
    errorEl.classList.remove("d-none");
  }

  function clearError() {
    errorEl.textContent = "";
    errorEl.classList.add("d-none");
  }

  function resetSelection() {
    logoInput.value = "";
    pendingBlob = null;
    pendingFilename = null;
    pendingExt = null;
    clearError();
    logoPreview.src = originalLogoSrc;
    fileNameEl.textContent = "No file chosen";
    adjustBtn.classList.add("d-none");
    removeBtn.classList.add("d-none");
  }

  function handleFile(file) {
    clearError();
    const ext = file.name.split(".").pop().toLowerCase();

    if (!ALLOWED_EXT.includes(ext)) {
      showError("That file type isn't supported. Use PNG, JPG, SVG, or WEBP.");
      logoInput.value = "";
      return;
    }
    if (file.size > MAX_BYTES) {
      const limitMb = (MAX_BYTES / (1024 * 1024)).toFixed(0);
      showError(`That file is too big (${(file.size / (1024 * 1024)).toFixed(1)}MB). Max is ${limitMb}MB.`);
      logoInput.value = "";
      return;
    }

    fileNameEl.textContent = file.name;
    pendingFilename = file.name;
    pendingBlob = file; // default: use the file as-is unless the user adjusts it
    pendingExt = ext;   // real extension of the bytes we're about to upload

    if (rawObjectUrl) URL.revokeObjectURL(rawObjectUrl);
    rawObjectUrl = URL.createObjectURL(file);
    logoPreview.src = rawObjectUrl;
    removeBtn.classList.remove("d-none");
    adjustBtn.classList.remove("d-none");
  }

  adjustBtn.addEventListener("click", () => {
    cropImage.src = rawObjectUrl;
    cropModal.show();
  });

  cropModalEl.addEventListener("shown.bs.modal", () => {
    if (cropper) cropper.destroy();
    cropper = new Cropper(cropImage, {
      aspectRatio: 1,
      viewMode: 1,
      background: false,
      autoCropArea: 1,
      zoomOnWheel: true,
      ready() {
        cropZoom.value = 0;
      },
    });
  });

  cropZoom.addEventListener("input", () => {
    if (!cropper) return;
    // Map the 0-3 slider onto relative zoom steps Cropper understands.
    cropper.zoomTo(1 + parseFloat(cropZoom.value));
  });

  cropModalEl.addEventListener("hidden.bs.modal", () => {
    if (cropper) {
      cropper.destroy();
      cropper = null;
    }
  });

  applyCropBtn.addEventListener("click", () => {
    if (!cropper) return;
    const canvas = cropper.getCroppedCanvas({
      width: 512,
      height: 512,
      imageSmoothingQuality: "high",
    });
    canvas.toBlob((blob) => {
      if (!blob) {
        showError("Could not process that image. Try a different photo.");
        return;
      }
      pendingBlob = blob;
      pendingExt = "png"; // cropper always re-encodes to PNG
      logoPreview.src = canvas.toDataURL("image/png");
      cropModal.hide();
    }, "image/png");
  });

  // Intercept submit so the (possibly cropped) image is what actually
  // gets uploaded, and so we can show a loading state + inline errors
  // instead of a full page reload on failure.
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearError();
    saveBtn.disabled = true;
    saveSpinner.classList.remove("d-none");

    try {
      const formData = new FormData(form);
      if (pendingBlob) {
        formData.delete("logo");
        // Name the upload after the extension that actually matches the
        // bytes being sent: the original file's extension unless the
        // crop tool re-encoded it to PNG. Previously this always forced
        // "logo.png" even for uncropped JPEG/WEBP photos, which made the
        // server's magic-byte check reject them as invalid.
        const uploadName = `logo.${pendingExt}`;
        formData.append("logo", pendingBlob, uploadName);
      }

      const res = await fetch(form.action, {
        method: "POST",
        body: formData,
        headers: { "X-Requested-With": "XMLHttpRequest" },
      });

      if (res.ok) {
        window.location.reload();
        return;
      }

      if (res.status === 413) {
        showError("That photo is too large for the server to accept. Try a smaller file.");
      } else {
        let message = "Something went wrong saving your changes. Please try again.";
        try {
          const data = await res.json();
          if (data && data.error) message = data.error;
        } catch (_) { /* non-JSON error response, fall back to default message */ }
        showError(message);
      }
    } catch (err) {
      showError("Couldn't reach the server. Check your connection and try again.");
    } finally {
      saveBtn.disabled = false;
      saveSpinner.classList.add("d-none");
    }
  });
})();
