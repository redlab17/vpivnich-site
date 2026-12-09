const menu = document.getElementById("mobile-menu");
const menuToggles = document.querySelectorAll("[data-menu-toggle]");

function setMenu(open) {
  if (!menu) return;
  menu.hidden = !open;
  for (const control of menuToggles) {
    control.setAttribute("aria-expanded", String(open));
  }
}

function handleActivation(control, action) {
  control.addEventListener("click", event => {
    event.preventDefault();
    action();
  });
  control.addEventListener("keydown", event => {
    if (event.key !== "Enter" && event.key !== " ") return;
    event.preventDefault();
    action();
  });
}

for (const control of menuToggles) {
  handleActivation(control, () => setMenu(menu ? menu.hidden : false));
}

if (menu) {
  menu.addEventListener("click", event => {
    if (event.target.closest("a")) setMenu(false);
  });
  document.addEventListener("click", event => {
    if (menu.hidden) return;
    if (event.target.closest("#mobile-menu") || event.target.closest("[data-menu-toggle]")) return;
    setMenu(false);
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && !menu.hidden) {
      setMenu(false);
      [...menuToggles].find(control => control.getBoundingClientRect().width)?.focus();
    }
  });
}

// Projects accordion
for (const toggle of document.querySelectorAll("[data-project-toggle]")) {
  const answer = toggle.parentElement?.querySelector(".project-answer");
  if (!answer) continue;
  handleActivation(toggle, () => {
    const opening = answer.hidden;
    toggle.setAttribute("aria-expanded", String(opening));
    answer.hidden = !opening;
  });
}

// YouTube click-to-play facade
for (const facade of document.querySelectorAll("[data-youtube-id]")) {
  const videoId = facade.getAttribute("data-youtube-id");
  if (!videoId) continue;
  handleActivation(facade, () => {
    const iframe = document.createElement("iframe");
    iframe.src = `https://www.youtube.com/embed/${videoId}?autoplay=1&rel=0`;
    iframe.title = "YouTube video player";
    iframe.allow = "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share";
    iframe.allowFullscreen = true;
    facade.replaceChildren(iframe);
  });
}

const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

// Scroll reveal animations
if (!reducedMotion && "IntersectionObserver" in window) {
  const reveal = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      entry.target.classList.remove("reveal-pending");
      entry.target.classList.add("reveal-active");
      reveal.unobserve(entry.target);
    }
  }, { rootMargin: "0px 0px -20px 0px", threshold: 0.01 });

  for (const element of document.querySelectorAll("[data-reveal]")) {
    const rect = element.getBoundingClientRect();
    if (!rect.width || rect.top < window.innerHeight - 20) continue;
    element.classList.add("reveal-pending");
    reveal.observe(element);
  }
}

// Achievement counter animation
if (!reducedMotion && "IntersectionObserver" in window) {
  const counterObserver = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      const el = entry.target;
      const target = Number(el.getAttribute("data-counter"));
      if (!Number.isFinite(target) || target <= 0) continue;
      counterObserver.unobserve(el);
      const duration = 900;
      const start = performance.now();
      const step = now => {
        const progress = Math.min((now - start) / duration, 1);
        const eased = 1 - Math.pow(1 - progress, 3);
        el.textContent = String(Math.round(target * eased));
        if (progress < 1) requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    }
  }, { threshold: 0.3 });

  for (const counter of document.querySelectorAll("[data-counter]")) {
    counterObserver.observe(counter);
  }
}
