document.addEventListener("click", function (e) {
  var el = e.target.closest("[data-confirm]");
  if (el && !window.confirm(el.dataset.confirm)) {
    e.preventDefault();
  }
});

var selectAll = document.getElementById("select-all");
if (selectAll) {
  selectAll.addEventListener("change", function () {
    document.querySelectorAll("input[name=ids]").forEach(function (cb) {
      cb.checked = selectAll.checked;
    });
  });
}

document.querySelectorAll("[data-copy]").forEach(function (btn) {
  btn.addEventListener("click", function () {
    var target = document.querySelector(btn.dataset.copy);
    var original = btn.innerHTML;
    var done = function () {
      btn.innerHTML = '<i class="bi bi-check-lg"></i> Copied';
      setTimeout(function () { btn.innerHTML = original; }, 1500);
    };
    if (window.ClipboardItem && navigator.clipboard.write) {
      navigator.clipboard.write([new ClipboardItem({
        "text/html": new Blob([target.innerHTML], { type: "text/html" }),
        "text/plain": new Blob([target.innerText], { type: "text/plain" })
      })]).then(done);
    } else {
      navigator.clipboard.writeText(target.innerText).then(done);
    }
  });
});
