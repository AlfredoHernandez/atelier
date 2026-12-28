(() => {
  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const all = (selector, root = document) => [...root.querySelectorAll(selector)];

  function revealOnScroll() {
    const targets = all("[data-reveal]");
    if (reducedMotion || !("IntersectionObserver" in window)) {
      targets.forEach((target) => target.classList.add("seen"));
      return;
    }
    targets.forEach((target) => {
      const siblings = all(":scope > [data-reveal]", target.parentElement);
      target.style.setProperty("--order", Math.min(siblings.indexOf(target), 6));
    });
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          entry.target.classList.add("seen");
          observer.unobserve(entry.target);
        });
      },
      { rootMargin: "0px 0px -8% 0px" },
    );
    targets.forEach((target) => observer.observe(target));
  }

  function playSession() {
    const session = document.querySelector(".session");
    if (!session || reducedMotion) return;
    const prompt = session.querySelector("[data-type]");
    const text = prompt.textContent;
    const steps = all("li", session);
    let typed = 0;

    session.classList.add("playing");
    prompt.textContent = "";
    prompt.classList.add("caret");

    function showStep(index) {
      if (index === steps.length) return;
      steps[index].classList.add("done");
      setTimeout(showStep, 420, index + 1);
    }

    function type() {
      typed += 1;
      prompt.textContent = text.slice(0, typed);
      if (typed < text.length) {
        setTimeout(type, 28);
        return;
      }
      prompt.classList.remove("caret");
      setTimeout(showStep, 350, 0);
    }

    setTimeout(type, 600);
  }

  function chooseMode() {
    const buttons = all(".modes button");
    const steps = document.querySelector(".steps");
    buttons.forEach((button) => {
      button.addEventListener("click", () => {
        buttons.forEach((other) => other.setAttribute("aria-pressed", String(other === button)));
        steps.dataset.mode = button.dataset.mode;
      });
    });
  }

  function openHookCases() {
    const cases = all(".cases li");
    if (!cases.length) return;
    const open = (chosen) => {
      cases.forEach((item) => {
        const isOpen = item === chosen && !item.classList.contains("open");
        item.classList.toggle("open", isOpen);
        item.querySelector("button").setAttribute("aria-expanded", String(isOpen));
      });
    };
    cases.forEach((item) => item.querySelector("button").addEventListener("click", () => open(item)));
    open(cases[0]);
  }

  function copyCommands() {
    const button = document.querySelector(".copy");
    if (!button || !navigator.clipboard) return;
    const commands = all(".terminal code")[0]
      .textContent.split("\n")
      .filter((line) => line && !line.startsWith("#"))
      .join("\n");
    button.hidden = false;
    button.addEventListener("click", async () => {
      await navigator.clipboard.writeText(commands);
      button.textContent = "Copied";
      setTimeout(() => (button.textContent = "Copy"), 1600);
    });
  }

  function followPointerOnSkills() {
    all(".skills li").forEach((card) => {
      card.addEventListener("pointermove", (event) => {
        const box = card.getBoundingClientRect();
        card.style.setProperty("--x", `${event.clientX - box.left}px`);
        card.style.setProperty("--y", `${event.clientY - box.top}px`);
      });
    });
  }

  function markCurrentVersion() {
    const links = all(".versions a");
    if (!links.length || !("IntersectionObserver" in window)) return;
    const linkOf = new Map(links.map((link) => [link.getAttribute("href").slice(1), link]));
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          links.forEach((link) => link.classList.remove("current"));
          linkOf.get(entry.target.id).classList.add("current");
        });
      },
      { rootMargin: "-15% 0px -75% 0px" },
    );
    all(".release").forEach((release) => observer.observe(release));
  }

  revealOnScroll();
  playSession();
  chooseMode();
  openHookCases();
  copyCommands();
  followPointerOnSkills();
  markCurrentVersion();
})();
