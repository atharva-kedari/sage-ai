/* ==========================================================
   Sage - behavior shared by every page.
   Currently: adds a show/hide "eye" toggle to every password
   input on the page (login, register, settings, reset-password),
   so nobody has to trust a hidden field is what they think it is.
   ========================================================== */

(function () {
  function addToggle(input) {
    // Already wrapped (e.g. script ran twice) - skip.
    if (input.parentElement && input.parentElement.classList.contains("password-field-wrapper")) {
      return;
    }

    const wrapper = document.createElement("div");
    wrapper.className = "password-field-wrapper";
    input.parentNode.insertBefore(wrapper, input);
    wrapper.appendChild(input);

    const toggleBtn = document.createElement("button");
    toggleBtn.type = "button";
    toggleBtn.className = "password-toggle-btn";
    toggleBtn.setAttribute("aria-label", "Show password");
    toggleBtn.setAttribute("tabindex", "-1"); // keep tab order on the fields themselves
    toggleBtn.innerHTML = window.SageIcons.svg("eye");

    toggleBtn.addEventListener("click", () => {
      const showing = input.type === "text";
      input.type = showing ? "password" : "text";
      toggleBtn.innerHTML = window.SageIcons.svg(showing ? "eye" : "eye-slash");
      toggleBtn.setAttribute("aria-label", showing ? "Show password" : "Hide password");
    });

    wrapper.appendChild(toggleBtn);
  }

  document.querySelectorAll('input[type="password"]').forEach(addToggle);
})();
/* ==========================================================
   Auto-dismiss system/flash messages after a few seconds,
   so they don't sit on screen forever. Uses Bootstrap's own
   Alert component so the existing fade-out animation and the
   manual close (x) button both keep working normally.
   ========================================================== */
(function () {
  const DISMISS_AFTER_MS = 5000; // change this to show messages longer/shorter

  document.querySelectorAll(".js-auto-dismiss").forEach((el) => {
    setTimeout(() => {
      const alert = bootstrap.Alert.getOrCreateInstance(el);
      alert.close();
    }, DISMISS_AFTER_MS);
  });
})();