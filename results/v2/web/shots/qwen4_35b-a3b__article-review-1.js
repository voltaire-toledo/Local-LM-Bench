
(function() {
  "use strict";

  // Enhance table rows with keyboard navigation
  var table = document.querySelector("table");
  if (!table) return;

  var rows = table.querySelectorAll("tbody tr");
  rows.forEach(function(row) {
    row.setAttribute("tabindex", "0");
    row.setAttribute("role", "row");
  });

  // Allow Enter/Space on focused row to toggle a highlight
  rows.forEach(function(row) {
    row.addEventListener("keydown", function(e) {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        row.classList.toggle("row-highlight");
      }
    });
  });

  // Add highlight style dynamically
  var style = document.createElement("style");
  style.textContent = ".row-highlight { outline: 2px solid var(--accent); outline-offset: -2px; }";
  document.head.appendChild(style);
})();
