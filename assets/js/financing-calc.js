/* Machine financing calculator. Runs entirely in the browser; nothing is stored or sent. */
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var el = {
    price: $("fc-price"), down: $("fc-down"), apr: $("fc-apr"), months: $("fc-months"), sales: $("fc-sales"),
    error: $("fc-error"), reset: $("fc-reset"),
    financed: $("fc-financed"), payment: $("fc-payment"), interest: $("fc-interest"), total: $("fc-total"),
    needMonth: $("fc-need-month"), needWeek: $("fc-need-week"),
    compare: $("fc-compare"), profit: $("fc-profit"), payment2: $("fc-payment2"), left: $("fc-left"), verdict: $("fc-verdict")
  };
  if (!el.price) { return; }
  var DEFAULTS = { price: "5000", down: "1000", apr: "9", months: "36", sales: "" };

  function money(n) {
    var neg = n < 0;
    var s = Math.abs(n).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    return (neg ? "-$" : "$") + s;
  }
  function num(input) {
    var v = parseFloat(input.value);
    return isFinite(v) ? v : NaN;
  }

  /* Standard amortization. APR is a yearly rate, applied monthly. A 0% rate is price / months. */
  function monthlyPayment(principal, aprPercent, months) {
    if (principal <= 0) { return 0; }
    var r = aprPercent / 100 / 12;
    if (r === 0) { return principal / months; }
    return principal * r / (1 - Math.pow(1 + r, -months));
  }

  function showError(msg) {
    el.error.textContent = msg;
    el.error.hidden = !msg;
  }
  function blank() {
    [el.financed, el.payment, el.interest, el.total, el.needMonth, el.needWeek].forEach(function (e) { e.textContent = "$0.00"; });
    el.compare.hidden = true;
  }

  function run() {
    var price = num(el.price), down = num(el.down), apr = num(el.apr), months = num(el.months);
    var sales = num(el.sales);
    if (isNaN(down)) { down = 0; }
    if (isNaN(apr)) { apr = 0; }
    if (isNaN(price) || price < 0) { showError("Enter the machine price."); blank(); return; }
    if (isNaN(months) || months < 1 || Math.floor(months) !== months) { showError("Enter the term as a whole number of months, 1 or more."); blank(); return; }
    if (down < 0 || apr < 0) { showError("Down payment and interest rate cannot be negative."); blank(); return; }
    if (down > price) { showError("The down payment is more than the price, so nothing would be financed."); blank(); return; }
    showError("");

    var financed = price - down;
    var payment = monthlyPayment(financed, apr, months);
    var totalPaidToLender = payment * months;
    var interest = Math.max(0, totalPaidToLender - financed);
    var total = down + totalPaidToLender;

    el.financed.textContent = money(financed);
    el.payment.textContent = money(payment);
    el.interest.textContent = money(interest);
    el.total.textContent = money(total);

    /* One-third rule of thumb: about 1/3 of sales ends up as profit, so sales needed = payment x 3. */
    var needMonth = payment * 3;
    var needWeek = needMonth * 12 / 52;
    el.needMonth.textContent = money(needMonth);
    el.needWeek.textContent = money(needWeek);

    if (!isNaN(sales) && sales > 0) {
      var monthlySales = sales * 52 / 12;
      var profit = monthlySales / 3;
      var left = profit - payment;
      el.profit.textContent = money(profit);
      el.payment2.textContent = money(payment);
      el.left.textContent = money(left);
      el.verdict.textContent = left >= 0
        ? "At about " + money(monthlySales) + " in sales a month, the one-third rule of thumb leaves roughly " + money(left) + " a month after the payment, before your own time, fuel, insurance, taxes and any slow months. A rule of thumb, not a promise."
        : "At about " + money(monthlySales) + " in sales a month, the one-third rule of thumb does not cover the payment: it comes up about " + money(-left) + " a month short. A rule of thumb, not a promise.";
      el.compare.hidden = false;
    } else {
      el.compare.hidden = true;
    }
  }

  [el.price, el.down, el.apr, el.months, el.sales].forEach(function (i) {
    i.addEventListener("input", run);
    i.addEventListener("change", run);
  });
  el.reset.addEventListener("click", function () {
    el.price.value = DEFAULTS.price; el.down.value = DEFAULTS.down; el.apr.value = DEFAULTS.apr;
    el.months.value = DEFAULTS.months; el.sales.value = DEFAULTS.sales;
    run();
  });
  document.getElementById("fc-form").addEventListener("submit", function (e) { e.preventDefault(); });
  run();
})();
