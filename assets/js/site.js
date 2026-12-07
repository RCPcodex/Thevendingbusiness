/* Tiny helpers: placeholder newsletter form, mobile menu label. */
(function () {
  document.querySelectorAll("form.js-placeholder-form").forEach(function (form) {
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var msg = form.querySelector(".form-msg");
      if (msg) {
        msg.textContent = "This form is a placeholder. No email was sent or stored — an email provider has not been chosen yet.";
        msg.classList.add("is-visible");
      }
    });
  });

  var toggle = document.querySelector(".nav-toggle");
  var btn = document.querySelector(".menu-btn");
  if (toggle && btn) {
    var sync = function () {
      btn.setAttribute("aria-expanded", toggle.checked ? "true" : "false");
    };
    toggle.addEventListener("change", sync);
    sync();
  }
})();
