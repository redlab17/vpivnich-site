const menu = document.getElementById("mobile-menu");
const menuToggles = document.querySelectorAll("[data-menu-toggle]");

function setMenu(open) {
  menu.hidden = !open;
  for (const control of menuToggles) {
    control.setAttribute("aria-expanded", String(open));
  }
}

function handleActivation(control, action) {
  control.addEventListener("click", action);
  control.addEventListener("keydown", event => {
    if (event.key !== "Enter" && event.key !== " ") return;
    event.preventDefault();
    action();
  });
}

for (const control of menuToggles) {
  handleActivation(control, () => setMenu(menu.hidden));
}
menu.addEventListener("click", event => {
  if (event.target.closest("a")) setMenu(false);
});
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && !menu.hidden) {
    setMenu(false);
    [...menuToggles].find(control => control.getBoundingClientRect().width)?.focus();
  }
});

for (const toggle of document.querySelectorAll("[data-project-toggle]")) {
  const answer = toggle.parentElement.querySelector(".project-answer");
  handleActivation(toggle, () => {
    toggle.setAttribute("aria-expanded", String(answer.hidden));
    answer.hidden = !answer.hidden;
  });
}

if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches && "IntersectionObserver" in window) {
  const reveal = new IntersectionObserver(entries => {
    for (const event of entries) {
      if (!event.isIntersecting) continue;
      event.target.classList.remove("reveal-pending");
      event.target.classList.add("reveal-active");
      reveal.unobserve(event.target);
    }
  }, { rootMargin: "0px 0px -35px 0px" });
  for (const element of document.querySelectorAll("[data-reveal]")) {
    if (!element.getBoundingClientRect().width || element.getBoundingClientRect().top < innerHeight - 35) continue;
    element.classList.add("reveal-pending");
    reveal.observe(element);
  }
}
