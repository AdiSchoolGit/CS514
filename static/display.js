// Text size and contrast preferences. Loaded in <head> without defer so the
// saved choice is applied before the page paints (no flash of the wrong size).
(function () {
  var KEY = "care-overview-display";
  var CHOICES = {
    textSize: ["default", "large", "xlarge"],
    contrast: ["standard", "high"],
  };
  var ATTRIBUTES = { textSize: "data-text-size", contrast: "data-contrast" };
  var root = document.documentElement;

  function load() {
    var saved = {};
    try {
      saved = JSON.parse(window.localStorage.getItem(KEY)) || {};
    } catch (error) {
      saved = {};
    }
    var prefs = {};
    Object.keys(CHOICES).forEach(function (name) {
      prefs[name] = CHOICES[name].indexOf(saved[name]) !== -1 ? saved[name] : CHOICES[name][0];
    });
    return prefs;
  }

  function save(prefs) {
    try {
      window.localStorage.setItem(KEY, JSON.stringify(prefs));
    } catch (error) {
      // Storage can be blocked (private windows, site settings). The choice
      // still applies for this page; it just will not be remembered.
    }
  }

  function apply(prefs) {
    Object.keys(ATTRIBUTES).forEach(function (name) {
      root.setAttribute(ATTRIBUTES[name], prefs[name]);
    });
  }

  function syncButtons(prefs) {
    var buttons = document.querySelectorAll("[data-display-setting]");
    Array.prototype.forEach.call(buttons, function (button) {
      var name = button.getAttribute("data-display-setting");
      var value = button.getAttribute("data-display-value");
      button.setAttribute("aria-pressed", prefs[name] === value ? "true" : "false");
    });
  }

  var prefs = load();
  apply(prefs);

  document.addEventListener("DOMContentLoaded", function () {
    var menu = document.querySelector(".display-menu");
    if (menu) {
      menu.hidden = false; // controls are useless without JavaScript, so they start hidden
    }
    syncButtons(prefs);

    document.addEventListener("click", function (event) {
      var button = event.target.closest("[data-display-setting]");
      if (!button) {
        return;
      }
      var name = button.getAttribute("data-display-setting");
      var value = button.getAttribute("data-display-value");
      if (CHOICES[name] && CHOICES[name].indexOf(value) !== -1) {
        prefs[name] = value;
        apply(prefs);
        save(prefs);
        syncButtons(prefs);
      }
    });
  });
})();
