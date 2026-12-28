(() => {
  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const all = (selector, root = document) => [...root.querySelectorAll(selector)];

  function switchTheme() {
    const root = document.documentElement;
    const button = document.querySelector(".theme");
    const system = matchMedia("(prefers-color-scheme: light)");
    const shown = () => root.dataset.theme || (system.matches ? "light" : "dark");
    const other = () => (shown() === "light" ? "dark" : "light");

    function describe() {
      root.dataset.shown = shown();
      button.setAttribute("aria-label", `Switch to ${other()} theme`);
    }

    button.addEventListener("click", () => {
      root.dataset.theme = other();
      try {
        localStorage.setItem("atelier-theme", root.dataset.theme);
      } catch {
        // Private browsing can refuse storage: the choice then lasts for this page only.
      }
      describe();
    });
    system.addEventListener("change", describe);
    window.addEventListener("pageshow", (event) => {
      if (!event.persisted) return;
      try {
        const saved = localStorage.getItem("atelier-theme");
        if (saved === "light" || saved === "dark") root.dataset.theme = saved;
      } catch {
        return;
      }
      describe();
    });
    describe();
  }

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

  function playFlow() {
    const flow = document.querySelector(".flow");
    if (!flow) return;
    const steps = all(".steps li", flow);
    const track = document.createElement("div");
    const fill = document.createElement("span");
    const toggle = document.createElement("button");
    let current = 0;

    const buttons = steps.map((step, index) => {
      const title = step.querySelector("h3").textContent;
      const button = document.createElement("button");
      const dot = document.createElement("i");
      const label = document.createElement("span");
      button.type = "button";
      button.setAttribute("aria-label", `Step ${index + 1}: ${title}`);
      dot.textContent = index + 1;
      label.textContent = title;
      button.append(dot, label);
      button.addEventListener("click", () => {
        setPlaying(false);
        show(index);
      });
      return button;
    });

    function show(index) {
      current = index;
      steps.forEach((step, position) => {
        step.classList.toggle("current", position === index);
        step.classList.toggle("past", position < index);
      });
      buttons.forEach((button, position) => {
        button.classList.toggle("done", position < index);
        if (position === index) button.setAttribute("aria-current", "step");
        else button.removeAttribute("aria-current");
      });
      track.style.setProperty("--at", index);
    }

    function setPlaying(playing) {
      flow.classList.toggle("playing", playing);
      toggle.textContent = playing ? "Pause" : "Play";
    }

    track.className = "track";
    track.setAttribute("role", "group");
    track.setAttribute("aria-label", "Steps of a code change");
    fill.className = "fill";
    track.append(fill, ...buttons);
    toggle.type = "button";
    toggle.className = "play";
    toggle.addEventListener("click", () => setPlaying(!flow.classList.contains("playing")));
    flow.prepend(track);
    flow.append(toggle);
    flow.classList.add("live");

    flow.addEventListener("animationend", (event) => {
      if (event.animationName === "dwell") show((current + 1) % steps.length);
    });
    if ("IntersectionObserver" in window) {
      new IntersectionObserver(([entry]) => flow.classList.toggle("inview", entry.isIntersecting), {
        threshold: 0.4,
      }).observe(flow);
    } else {
      flow.classList.add("inview");
    }

    show(0);
    setPlaying(!reducedMotion);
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

  switchTheme();
  revealOnScroll();
  playSession();
  playFlow();
  chooseMode();
  openHookCases();
  followPointerOnSkills();
  markCurrentVersion();
})();
