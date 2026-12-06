// A script file a rule must never touch: it adds a line under the heading, so a page without it shows one line less.
document.addEventListener("DOMContentLoaded", function () {
  var p = document.createElement("p");
  p.textContent = "Moorings open at dawn.";
  document.querySelector("h1").insertAdjacentElement("afterend", p);
});
