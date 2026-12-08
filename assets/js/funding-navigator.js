/* Funding programs navigator: client-side filtering only. Nothing is stored or sent. */
(function () {
  "use strict";
  var app = document.getElementById("fn-app");
  if (!app) { return; }
  var boxes = Array.prototype.slice.call(app.querySelectorAll('input[name="fn-tag"]'));
  var cards = Array.prototype.slice.call(app.querySelectorAll(".fn-card"));
  var status = document.getElementById("fn-status");
  var legal = document.getElementById("fn-legal");
  var reset = document.getElementById("fn-reset");

  function apply() {
    var on = boxes.filter(function (b) { return b.checked; }).map(function (b) { return b.value; });
    var shown = 0;
    cards.forEach(function (c) {
      var tags = c.getAttribute("data-tags").split(" ");
      var show = on.length === 0 || tags.indexOf("everyone") !== -1 || on.some(function (t) { return tags.indexOf(t) !== -1; });
      c.hidden = !show;
      if (show) { shown += 1; }
    });
    status.textContent = on.length === 0
      ? "Showing all " + cards.length + " federal options. Check a box to narrow the list."
      : "Showing " + shown + " of " + cards.length + " federal options for what you checked. Options open to everyone always show.";
    legal.hidden = on.indexOf("underserved") === -1;
    reset.hidden = on.length === 0;
  }
  boxes.forEach(function (b) { b.addEventListener("change", apply); });
  reset.addEventListener("click", function () { boxes.forEach(function (b) { b.checked = false; }); apply(); });
  apply();

  var pick = document.getElementById("fn-state-pick");
  var states = Array.prototype.slice.call(app.querySelectorAll(".fn-state"));
  if (pick) {
    pick.addEventListener("change", function () {
      states.forEach(function (s) { s.hidden = pick.value !== "" && s.getAttribute("data-i") !== pick.value; });
    });
  }
})();
