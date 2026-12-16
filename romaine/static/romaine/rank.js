// Ranking page: drag by the ≡ handle (SortableJS) or tap ▲▼.
// Without JavaScript the ▲▼ buttons still work as plain form posts.
(function () {
  var list = document.getElementById("ranking");
  if (!list) return;
  var live = document.getElementById("rank-live");
  var orderForm = document.getElementById("rank-order-form");
  var resetForm = document.getElementById("rank-reset-form");
  var csrf = orderForm.querySelector("[name=csrfmiddlewaretoken]").value;
  var calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function cards() { return Array.prototype.slice.call(list.children); }

  function refreshButtons() {
    var all = cards();
    all.forEach(function (li, i) {
      li.querySelector("[value=up]").disabled = i === 0;
      li.querySelector("[value=down]").disabled = i === all.length - 1;
    });
  }

  function announce(li) {
    var i = cards().indexOf(li), last = cards().length - 1;
    var where = i === 0 ? "most important" : i === last ? "least important" : "in the middle";
    live.textContent = li.dataset.label + " is now " + where + ".";
  }

  function save() {
    var body = new URLSearchParams();
    cards().forEach(function (li) { body.append("order", li.dataset.priority); });
    fetch(orderForm.action, {
      method: "POST", body: body, credentials: "same-origin",
      headers: { "X-CSRFToken": csrf },
    }).then(function (r) { return r.ok ? r.json() : null; }).then(function (data) {
      if (!data) return;
      var note = list.querySelector("[data-sugar-note]");
      note.textContent = data.sugar_note;
      note.hidden = !data.sugar_note;
      resetForm.hidden = !data.changed;
    });
  }

  function changed(li) { refreshButtons(); announce(li); save(); }

  // ▲▼: move one step with a short slide so you can see what moved.
  function step(li, dir) {
    var other = dir < 0 ? li.previousElementSibling : li.nextElementSibling;
    if (!other) return;
    var before = new Map(cards().map(function (c) { return [c, c.getBoundingClientRect().top]; }));
    list.insertBefore(dir < 0 ? li : other, dir < 0 ? other : li);
    if (!calm && li.animate) {
      cards().forEach(function (c) {
        var dy = before.get(c) - c.getBoundingClientRect().top;
        if (dy) c.animate([{ transform: "translateY(" + dy + "px)" }, { transform: "none" }],
                          { duration: 220, easing: "ease-out" });
      });
    }
    changed(li);
    var keep = li.querySelector(dir < 0 ? "[value=up]" : "[value=down]");
    (keep.disabled ? li.querySelector(dir < 0 ? "[value=down]" : "[value=up]") : keep).focus();
  }

  list.addEventListener("click", function (e) {
    var btn = e.target.closest("button[name=direction]");
    if (!btn) return;
    e.preventDefault();
    step(btn.closest("li"), btn.value === "up" ? -1 : 1);
  });

  if (window.Sortable) {
    Sortable.create(list, {
      handle: ".handle", animation: calm ? 0 : 180,
      chosenClass: "is-chosen", ghostClass: "is-ghost",
      onEnd: function (evt) { if (evt.oldIndex !== evt.newIndex) changed(evt.item); },
    });
  }
})();
