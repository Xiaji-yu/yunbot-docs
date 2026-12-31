(function () {
  "use strict";

  function enhanceSearchTrigger() {
    var trigger = document.querySelector(
      'label.md-header__button[for="__search"]'
    );
    if (!trigger || trigger.dataset.ydSearchEnhanced === "true") {
      return;
    }
    trigger.dataset.ydSearchEnhanced = "true";
    trigger.setAttribute("role", "button");
    trigger.setAttribute("tabindex", "0");
    trigger.setAttribute("aria-label", "搜索");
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
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", enhanceSearchTrigger);
  } else {
    enhanceSearchTrigger();
  }
})();
