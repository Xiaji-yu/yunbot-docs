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

  function pad2(value) {
    return (value < 10 ? "0" : "") + value;
  }

  function findHeading(link) {
    var href = link.getAttribute("href");
    if (!href || href.charAt(0) !== "#") {
      return null;
    }
    var id = href.slice(1);
    try {
      id = decodeURIComponent(id);
    } catch (error) {
      id = href.slice(1);
    }
    return document.getElementById(id);
  }

  // Blog style TOC: flat 01/02… numbers across h2 and h3, a gliding 2px
  // indicator on the left rail and a short flash when a link is clicked.
  function enhanceDocToc() {
    var nav = document.querySelector(".yd-doc .md-nav--secondary");
    if (!nav || nav.dataset.ydTocEnhanced === "true") {
      return;
    }
    var list = nav.querySelector('[data-md-component="toc"]');
    if (!list) {
      return;
    }
    var links = Array.prototype.slice.call(
      list.querySelectorAll("a.md-nav__link")
    );
    if (!links.length) {
      return;
    }
    nav.dataset.ydTocEnhanced = "true";

    links.forEach(function (link, index) {
      var label = document.createElement("span");
      label.className = "yd-toc-label";
      var ellipsis = link.querySelector(".md-ellipsis");
      var source = ellipsis || link;
      while (source.firstChild) {
        label.appendChild(source.firstChild);
      }
      if (ellipsis && ellipsis.parentNode) {
        ellipsis.parentNode.removeChild(ellipsis);
      }
      var number = document.createElement("span");
      number.className = "yd-toc-number";
      number.textContent = pad2(index + 1);
      link.appendChild(number);
      link.appendChild(label);
      link.addEventListener("click", function () {
        link.classList.add("yd-toc-flash");
        window.setTimeout(function () {
          link.classList.remove("yd-toc-flash");
        }, 1200);
      });
    });

    var progress = document.createElement("div");
    progress.className = "yd-toc-progress";
    nav.appendChild(progress);

    var pending = false;

    function update() {
      pending = false;
      var active = null;
      for (var index = 0; index < links.length; index += 1) {
        var heading = findHeading(links[index]);
        if (!heading) {
          continue;
        }
        if (heading.getBoundingClientRect().top <= window.innerHeight * 0.2) {
          active = links[index];
        } else {
          break;
        }
      }
      links.forEach(function (link) {
        if (link === active) {
          link.classList.add("yd-toc-active");
        } else {
          link.classList.remove("yd-toc-active");
        }
      });
      if (active) {
        progress.style.transform = "translateY(" + active.offsetTop + "px)";
        progress.classList.add("is-visible");
      } else {
        progress.classList.remove("is-visible");
      }
    }

    function request() {
      if (!pending) {
        pending = true;
        window.requestAnimationFrame(update);
      }
    }

    window.addEventListener("scroll", request, { passive: true });
    window.addEventListener("resize", request);
    update();
  }

  function init() {
    enhanceSearchTriggers();
    enhanceDocToc();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
