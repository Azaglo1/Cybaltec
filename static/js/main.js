/* ============================================================
   Cybaltec — Interactions
   ============================================================ */
(function () {
  "use strict";

  /* ---------- Page loader (injected) ---------- */
  if (!document.querySelector(".page-loader")) {
    const loader = document.createElement("div");
    loader.className = "page-loader";
    loader.setAttribute("aria-hidden", "true");
    loader.innerHTML =
      '<div class="page-loader__mark"><svg viewBox="0 0 24 24" fill="none"><path d="M12 2l3 6 6 1-4.5 4.5L18 20l-6-3-6 3 1.5-6.5L3 9l6-1z" fill="currentColor"/></svg></div>';
    document.body.appendChild(loader);
  }

  /* ---------- Scroll progress bar ---------- */
  const progress = document.createElement("div");
  progress.className = "scroll-progress";
  progress.setAttribute("aria-hidden", "true");
  document.body.appendChild(progress);
  const updateProgress = () => {
    const h = document.documentElement;
    const max = h.scrollHeight - h.clientHeight;
    const pct = max > 0 ? (h.scrollTop / max) * 100 : 0;
    progress.style.width = pct + "%";
  };

  /* ---------- Sticky header state ---------- */
  const header = document.querySelector(".site-header");
  if (header) {
    const onScroll = () => {
      header.classList.toggle("is-scrolled", window.scrollY > 12);
      updateProgress();
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", updateProgress);
  } else {
    window.addEventListener("scroll", updateProgress, { passive: true });
  }

  /* ---------- Card spotlight (pointer tracking) ---------- */
  if (window.matchMedia("(pointer:fine)").matches) {
    document.querySelectorAll(".card").forEach((card) => {
      card.addEventListener("pointermove", (e) => {
        const r = card.getBoundingClientRect();
        card.style.setProperty("--mx", (e.clientX - r.left) + "px");
        card.style.setProperty("--my", (e.clientY - r.top) + "px");
      });
    });
  }

  /* ---------- Mobile Drawer ---------- */
  const drawerToggle = document.querySelector(".nav__toggle");
  const drawer = document.getElementById("mobileDrawer");
  const backdrop = document.getElementById("mobileDrawerBackdrop");
  const drawerClose = document.querySelector(".mobile-drawer__close");

  function openDrawer() {
    drawer.classList.add("open");
    backdrop.hidden = false;
    drawerToggle.setAttribute("aria-expanded", "true");
    document.body.style.overflow = "hidden";
    // Focus first focusable element
    setTimeout(() => {
      const firstFocusable = drawer.querySelector('a, button, input');
      if (firstFocusable) firstFocusable.focus();
    }, 100);
  }

  function closeDrawer() {
    drawer.classList.remove("open");
    backdrop.hidden = true;
    drawerToggle.setAttribute("aria-expanded", "false");
    document.body.style.overflow = "";
    drawerToggle.focus();
  }

  if (drawerToggle && drawer && backdrop) {
    drawerToggle.addEventListener("click", openDrawer);
    drawerClose?.addEventListener("click", closeDrawer);
    backdrop.addEventListener("click", closeDrawer);
    drawer.querySelectorAll("a").forEach((a) => a.addEventListener("click", closeDrawer));
  }

  /* ---------- Mobile Drawer: More dropdown ---------- */
  document.querySelectorAll(".mobile-drawer__section-btn").forEach((btn) => {
    const sublist = btn.nextElementSibling;
    btn.addEventListener("click", () => {
      const open = btn.parentElement.classList.toggle("is-open");
      btn.setAttribute("aria-expanded", String(open));
      sublist.hidden = !open;
    });
    sublist.querySelectorAll("a").forEach((a) =>
      a.addEventListener("click", () => {
        btn.parentElement.classList.remove("is-open");
        btn.setAttribute("aria-expanded", "false");
        sublist.hidden = true;
      })
    );
  });

  /* ---------- Mobile search toggle (desktop) ---------- */
  const searchForm = document.querySelector(".nav-search");
  const searchToggle = document.querySelector(".nav-search__toggle");
  if (searchForm && searchToggle) {
    searchToggle.addEventListener("click", () => {
      const open = searchForm.classList.toggle("is-open");
      searchToggle.setAttribute("aria-expanded", String(open));
      if (open) {
        const input = searchForm.querySelector("input[name=q]");
        if (input) input.focus();
      }
    });
    // Close search when clicking outside
    document.addEventListener("click", (e) => {
      if (!searchForm.contains(e.target)) {
        searchForm.classList.remove("is-open");
        searchToggle.setAttribute("aria-expanded", "false");
      }
    });
    // Prevent closing when clicking inside search field
    searchForm.querySelectorAll("input, button").forEach((el) => {
      el.addEventListener("click", (e) => e.stopPropagation());
    });
  }

  /* ---------- More dropdown (mobile/touch) ---------- */
  document.querySelectorAll(".nav__dropdown-btn").forEach((btn) => {
    const menu = btn.nextElementSibling;
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      const open = btn.parentElement.classList.toggle("is-open");
      btn.setAttribute("aria-expanded", String(open));
    });
    menu.querySelectorAll("a").forEach((a) =>
      a.addEventListener("click", () => {
        btn.parentElement.classList.remove("is-open");
        btn.setAttribute("aria-expanded", "false");
      })
    );
  });
  document.addEventListener("click", () => {
    document.querySelectorAll(".nav__dropdown.is-open").forEach((d) => {
      d.classList.remove("is-open");
      const b = d.querySelector(".nav__dropdown-btn");
      if (b) b.setAttribute("aria-expanded", "false");
    });
  });

  /* ---------- Scroll reveal ---------- */
  const reveals = document.querySelectorAll(".reveal");
  if ("IntersectionObserver" in window && reveals.length) {
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((e) => {
          if (e.isIntersecting) {
            e.target.classList.add("is-visible");
            io.unobserve(e.target);
          }
        });
      },
      { threshold: 0.12, rootMargin: "0px 0px -8% 0px" }
    );
    reveals.forEach((el) => io.observe(el));
  } else {
    reveals.forEach((el) => el.classList.add("is-visible"));
  }

  /* ---------- Animated counters ---------- */
  const counters = document.querySelectorAll("[data-count]");
  if (counters.length) {
    const animate = (el) => {
      const target = parseFloat(el.dataset.count);
      const suffix = el.dataset.suffix || "";
      const dur = 1400;
      const start = performance.now();
      const step = (now) => {
        const p = Math.min((now - start) / dur, 1);
        const eased = 1 - Math.pow(1 - p, 3);
        const val = target * eased;
        el.textContent = (target % 1 === 0 ? Math.round(val) : val.toFixed(1)) + suffix;
        if (p < 1) requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    };
    if ("IntersectionObserver" in window) {
      const cio = new IntersectionObserver(
        (entries) => {
          entries.forEach((e) => {
            if (e.isIntersecting) {
              animate(e.target);
              cio.unobserve(e.target);
            }
          });
        },
        { threshold: 0.5 }
      );
      counters.forEach((c) => cio.observe(c));
    } else {
      counters.forEach(animate);
    }
  }

  /* ---------- Homepage showcase slideshow ---------- */
  const slideshow = document.querySelector("[data-slideshow]");
  if (slideshow) {
    const slides = Array.from(slideshow.querySelectorAll("[data-slide]"));
    let dots = Array.from(slideshow.querySelectorAll("[data-slide-to]"));
    const dotsContainer = slideshow.querySelector(".hero__dots");
    if (dotsContainer && dots.length === 0) {
      dots = slides.map((_, index) => {
        const dot = document.createElement("button");
        dot.type = "button";
        dot.className = "hero__dot";
        dot.setAttribute("data-slide-to", String(index));
        dot.setAttribute("aria-label", `Show slide ${index + 1}`);
        dotsContainer.appendChild(dot);
        return dot;
      });
    }
    const previous = slideshow.querySelector("[data-slide-prev]");
    const next = slideshow.querySelector("[data-slide-next]");
    const toggle = slideshow.querySelector("[data-slide-toggle]");
    const texts = Array.from(document.querySelectorAll("[data-hero-slide-text]"));
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    let activeIndex = 0;
    let paused = reducedMotion.matches;
    let timer = null;

    const stopTimer = () => {
      if (timer !== null) {
        window.clearTimeout(timer);
        timer = null;
      }
    };

    const playActiveVideo = () => {
      const video = slides[activeIndex].querySelector("video");
      if (video && !paused && !document.hidden) {
        video.play().catch((error) => {
          console.warn("Homepage showcase video could not autoplay.", error);
        });
      }
    };

    const updateToggle = () => {
      toggle.setAttribute("aria-pressed", String(paused));
      toggle.setAttribute("aria-label", paused ? "Resume slideshow" : "Pause slideshow");
      toggle.innerHTML = paused
        ? '<svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="m8 5 11 7-11 7z" fill="currentColor"/></svg>'
        : '<svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M8 5v14M16 5v14" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>';
    };

    const scheduleNext = () => {
      stopTimer();
      if (paused || document.hidden || slides[activeIndex].querySelector("video")) {
        return;
      }
      timer = window.setTimeout(() => showSlide(activeIndex + 1), 6500);
    };

    function showSlide(index) {
      stopTimer();
      const currentVideo = slides[activeIndex].querySelector("video");
      if (currentVideo) {
        currentVideo.pause();
        currentVideo.currentTime = 0;
      }

      activeIndex = (index + slides.length) % slides.length;
      slides.forEach((slide, slideIndex) => {
        const isActive = slideIndex === activeIndex;
        slide.classList.toggle("is-active", isActive);
        slide.setAttribute("aria-hidden", String(!isActive));
        slide.inert = !isActive;
      });
      dots.forEach((dot, dotIndex) => {
        const isActive = dotIndex === activeIndex;
        dot.classList.toggle("is-active", isActive);
        if (isActive) {
          dot.setAttribute("aria-current", "true");
        } else {
          dot.removeAttribute("aria-current");
        }
      });
      texts.forEach((text, textIndex) => {
        text.classList.toggle("is-active", textIndex === activeIndex);
      });

      playActiveVideo();
      scheduleNext();
    }

    previous.addEventListener("click", () => showSlide(activeIndex - 1));
    next.addEventListener("click", () => showSlide(activeIndex + 1));
    dots.forEach((dot) => {
      dot.addEventListener("click", () => showSlide(Number(dot.dataset.slideTo)));
    });
    toggle.addEventListener("click", () => {
      paused = !paused;
      updateToggle();
      if (paused) {
        stopTimer();
        const video = slides[activeIndex].querySelector("video");
        if (video) video.pause();
      } else {
        playActiveVideo();
        scheduleNext();
      }
    });
    slides.forEach((slide) => {
      const video = slide.querySelector("video");
      if (video) {
        video.addEventListener("ended", () => {
          if (!paused && activeIndex === slides.indexOf(slide)) {
            showSlide(activeIndex + 1);
          }
        });
      }
    });
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) {
        stopTimer();
        const video = slides[activeIndex].querySelector("video");
        if (video) video.pause();
      } else {
        playActiveVideo();
        scheduleNext();
      }
    });

    updateToggle();
    showSlide(0);
  }

  /* ---------- Auth tabs (login / signup) ---------- */
  document.querySelectorAll("[data-tabs]").forEach((group) => {
    const tabs = group.querySelectorAll(".tab");
    const scope = group.closest(".auth-card") || group.parentElement;
    tabs.forEach((tab) => {
      tab.addEventListener("click", () => {
        tabs.forEach((t) => t.classList.remove("is-active"));
        tab.classList.add("is-active");
        const targetId = (tab.dataset.target || "").replace("#", "");
        scope.querySelectorAll('[id^="panel-"]').forEach((panel) => {
          const show = panel.id === targetId;
          panel.hidden = !show;
          panel.style.display = show ? "" : "none";
        });
      });
    });
  });

  /* ---------- Password visibility toggle ---------- */
  document.querySelectorAll("[data-toggle-pass]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const input = document.getElementById(btn.dataset.togglePass);
      if (!input) return;
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      btn.setAttribute("aria-label", show ? "Hide password" : "Show password");
      btn.classList.toggle("is-show", show);
    });
  });

  /* ---------- Form validation ---------- */
  const validators = {
    email: (v) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v),
    required: (v) => v.trim().length > 0,
    min6: (v) => v.length >= 6,
  };

  document.querySelectorAll("form[data-validate]").forEach((form) => {
    const alertBox = form.querySelector(".alert");
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      let ok = true;
      form.querySelectorAll("[data-rules]").forEach((field) => {
        const rules = field.dataset.rules.split(",").map((r) => r.trim());
        const value = field.value;
        let valid = true;
        rules.forEach((rule) => {
          if (rule in validators && !validators[rule](value)) valid = false;
        });
        const wrap = field.closest(".field");
        if (wrap) wrap.classList.toggle("has-error", !valid);
        if (!valid) ok = false;
      });

      if (alertBox) {
        alertBox.className = "alert is-visible " + (ok ? "alert--success" : "alert--error");
        alertBox.textContent = ok
          ? alertBox.dataset.success || "Success! Your request has been received."
          : "Please fix the highlighted fields and try again.";
      }
      if (ok) form.reset();
    });

    form.querySelectorAll("[data-rules]").forEach((field) => {
      field.addEventListener("input", () => {
        const wrap = field.closest(".field");
        if (wrap) wrap.classList.remove("has-error");
      });
    });
  });

  /* ---------- Current year ---------- */
  document.querySelectorAll("[data-year]").forEach((el) => {
    el.textContent = new Date().getFullYear();
  });

  /* ---------- Theme toggle ---------- */
  const themeToggle = document.querySelector(".theme-toggle");
  if (themeToggle) {
    themeToggle.addEventListener("click", () => {
      const root = document.documentElement;
      const next = root.getAttribute("data-theme") === "light" ? "dark" : "light";
      root.setAttribute("data-theme", next);
      try { localStorage.setItem("cyb-theme", next); } catch (e) {}
    });
  }

  /* ---------- Back to top ---------- */
  const toTop = document.createElement("button");
  toTop.className = "to-top";
  toTop.type = "button";
  toTop.setAttribute("aria-label", "Back to top");
  toTop.innerHTML =
    '<svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M12 19V5M6 11l6-6 6 6" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  document.body.appendChild(toTop);
  toTop.addEventListener("click", () =>
    window.scrollTo({ top: 0, behavior: "smooth" })
  );
  const onScrollTop = () => toTop.classList.toggle("is-visible", window.scrollY > 600);
  onScrollTop();
  window.addEventListener("scroll", onScrollTop, { passive: true });

  /* ---------- Custom cursor glow ---------- */
  if (window.matchMedia("(pointer:fine)").matches) {
    const glow = document.createElement("div");
    glow.className = "cursor-glow";
    glow.setAttribute("aria-hidden", "true");
    document.body.appendChild(glow);
    let raf = null;
    let gx = 0, gy = 0;
    window.addEventListener("pointermove", (e) => {
      gx = e.clientX; gy = e.clientY;
      glow.classList.add("is-active");
      if (!raf) {
        raf = requestAnimationFrame(() => {
          glow.style.transform = "translate(" + gx + "px," + gy + "px) translate(-50%,-50%)";
          raf = null;
        });
      }
    });
    document.addEventListener("pointerleave", () => glow.classList.remove("is-active"));
  }

  /* ---------- Cookie consent ---------- */
  try {
    if (!localStorage.getItem("cyb-cookie")) {
      const bar = document.createElement("div");
      bar.className = "cookie-bar";
      bar.setAttribute("role", "dialog");
      bar.setAttribute("aria-label", "Cookie consent");
      bar.innerHTML =
        '<p class="cookie-bar__text">We use cookies to enable the proper functioning and security of our website and to offer you the best experience. Read our <a href="contact.html">privacy policy</a>.</p>' +
        '<div class="cookie-bar__actions">' +
        '<button type="button" class="btn btn--ghost" data-cookie="necessary">Accept only necessary</button>' +
        '<button type="button" class="btn btn--primary" data-cookie="all">Accept all</button>' +
        "</div>";
      document.body.appendChild(bar);
      requestAnimationFrame(() => bar.classList.add("is-visible"));
      bar.querySelectorAll("[data-cookie]").forEach((b) =>
        b.addEventListener("click", () => {
          try { localStorage.setItem("cyb-cookie", b.dataset.cookie); } catch (e) {}
          bar.classList.remove("is-visible");
          setTimeout(() => bar.remove(), 500);
        })
      );
    }
  } catch (e) {}

  /* ---------- PWA Install Prompt ---------- */
  (function () {
    var installButton = document.getElementById("nav-install-btn");
    var installPrompt = null;

    if (installButton) {
      window.addEventListener("beforeinstallprompt", function (event) {
        event.preventDefault();
        installPrompt = event;
        installButton.hidden = false;
      });

      installButton.addEventListener("click", async function () {
        if (!installPrompt) {
          return;
        }
        await installPrompt.prompt();
        installPrompt = null;
        installButton.hidden = true;
      });
    }
  })();

  /* ---------- Service Worker Registration ---------- */
  if ("serviceWorker" in navigator) {
    window.addEventListener("load", function () {
      navigator.serviceWorker.register("/static/sw.js", { scope: "/" })
        .catch(function (error) {
          console.error("Service worker registration failed:", error);
        });
    });
  }

  /* ---------- Page loader ---------- */
  const hideLoader = () => {
    const loader = document.querySelector(".page-loader");
    if (loader) {
      loader.classList.add("is-done");
      setTimeout(() => loader.remove(), 700);
    }
  };
  if (document.readyState === "complete") {
    setTimeout(hideLoader, 350);
  } else {
    window.addEventListener("load", () => setTimeout(hideLoader, 350));
  }
})();