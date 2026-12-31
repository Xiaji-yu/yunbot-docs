(function () {
  "use strict";

  function enhanceSearchTriggers() {
    var triggers = document.querySelectorAll(
      'label[for="__search"].md-header__button, label[for="__search"].yd-drawer-search'
    );
    Array.prototype.forEach.call(triggers, function (trigger) {
      if (trigger.dataset.ydSearchEnhanced === "true") {
        return;
      }
      trigger.dataset.ydSearchEnhanced = "true";
      trigger.setAttribute("role", "button");
      trigger.setAttribute("tabindex", "0");
      trigger.setAttribute(
        "aria-label",
        trigger.classList.contains("yd-drawer-search") ? "搜索文档" : "搜索"
      );
      trigger.addEventListener("keydown", function (event) {
        if (
          event.key === "Enter" ||
          event.key === " " ||
          event.key === "Spacebar"
        ) {
          event.preventDefault();
          trigger.click();
        }
      });
      if (trigger.classList.contains("yd-drawer-search")) {
        trigger.addEventListener("click", function () {
          var drawer = document.getElementById("__drawer");
          if (drawer) {
            drawer.checked = false;
          }
          window.setTimeout(function () {
            var input = document.querySelector(".md-search__input");
            if (input) {
              input.focus();
            }
          }, 50);
        });
      }
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", enhanceSearchTriggers);
  } else {
    enhanceSearchTriggers();
  }
})();
