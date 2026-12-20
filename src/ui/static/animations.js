(() => {
  "use strict";

  const root = document.documentElement;

  function revealPage() {
    root.classList.remove("gsap-pending");
  }

  if (!window.gsap) {
    revealPage();
    return;
  }

  const { gsap } = window;
  const hasSplitText = Boolean(window.SplitText);

  if (hasSplitText) gsap.registerPlugin(window.SplitText);

  gsap.defaults({ ease: "power3.out", duration: 0.55 });

  const motionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
  const hoverQuery = window.matchMedia("(hover: hover) and (pointer: fine)");

  let reduceMotion = motionQuery.matches;
  let entranceDone = false;
  let lastResultsSignature = "";
  let shimmerTweens = [];
  let statusText = "";
  const splitInstances = [];

  const $ = (selector, scope = document) => scope.querySelector(selector);
  const $$ = (selector, scope = document) => Array.from(scope.querySelectorAll(selector));

  function motionAllowed() {
    return !reduceMotion;
  }

  /* ---------- Budget indicator ---------- */

  const segmented = $(".segmented");
  const indicator = $(".segment-indicator");

  function selectedSegment() {
    return $(".segment.is-selected", segmented || document);
  }

  function placeIndicator(animate) {
    if (!segmented || !indicator) return;
    const selected = selectedSegment();
    if (!selected) return;
    segmented.classList.add("has-indicator");

    const target = {
      x: selected.offsetLeft,
      y: selected.offsetTop,
      width: selected.offsetWidth,
      height: selected.offsetHeight,
      autoAlpha: 1,
    };

    if (!animate || !motionAllowed()) {
      gsap.set(indicator, target);
      return;
    }

    gsap.to(indicator, {
      ...target,
      duration: 0.38,
      ease: "power3.out",
      overwrite: "auto",
    });

    const check = selected.querySelector(".segment-check");
    if (check) {
      gsap.fromTo(
        check,
        { scale: 0.4, autoAlpha: 0 },
        { scale: 1, autoAlpha: 1, duration: 0.28, ease: "back.out(2)", overwrite: "auto" },
      );
    }
  }

  function bindBudget() {
    if (!segmented) return;
    placeIndicator(false);
    $$(".segment", segmented).forEach((button) => {
      button.addEventListener("click", () => {
        requestAnimationFrame(() => placeIndicator(true));
      });
      button.addEventListener("keydown", () => {
        requestAnimationFrame(() => placeIndicator(true));
      });
    });
    window.addEventListener("resize", () => placeIndicator(false));
  }

  /* ---------- Page entrance ---------- */

  function splitHeading(element) {
    if (!hasSplitText || !element || !motionAllowed()) return null;
    try {
      const split = new window.SplitText(element, { type: "words", wordsClass: "split-word" });
      splitInstances.push(split);
      return split;
    } catch (_err) {
      return null;
    }
  }

  function revertSplits() {
    while (splitInstances.length) {
      const split = splitInstances.pop();
      try {
        split.revert();
      } catch (_err) {
        /* The node may already have been replaced. */
      }
    }
  }

  function animateEntrance() {
    if (entranceDone) return;
    entranceDone = true;

    const topbar = $(".topbar");
    const brandMark = $(".brand-mark");
    const brandText = $(".brand-text");
    const status = $(".status-pill");
    const panel = $(".preferences");
    const fields = $$(".preferences .panel-heading, .preferences .field, .preferences .btn-primary, .preferences .advanced");

    if (!motionAllowed()) {
      revealPage();
      placeIndicator(false);
      return;
    }

    const timeline = gsap.timeline({
      defaults: { ease: "power3.out" },
      onStart: revealPage,
      onComplete: () => {
        gsap.set([topbar, brandMark, brandText, status, panel, ...fields].filter(Boolean), {
          clearProps: "transform,opacity,visibility",
        });
      },
    });

    timeline
      .from(topbar, { y: -18, autoAlpha: 0, duration: 0.55 })
      .from(brandMark, { scale: 0.6, rotation: -12, autoAlpha: 0, duration: 0.5, ease: "back.out(1.7)" }, "-=0.35")
      .from(brandText.children, { y: 8, autoAlpha: 0, duration: 0.4, stagger: 0.06 }, "-=0.3")
      .from(status, { x: 12, autoAlpha: 0, duration: 0.4 }, "-=0.3")
      .from(panel, { x: -24, autoAlpha: 0, duration: 0.6 }, "-=0.25")
      .from(fields, { y: 14, autoAlpha: 0, duration: 0.45, stagger: 0.045 }, "-=0.4");

    revealPage();
  }

  /* ---------- Results states ---------- */

  function clearResultMotion() {
    shimmerTweens.forEach((tween) => tween.kill());
    shimmerTweens = [];
    const results = document.getElementById("results");
    if (results) {
      gsap.killTweensOf([results, ...results.querySelectorAll("*")]);
    }
    revertSplits();
  }

  function animateWords(element, timeline, position) {
    const split = splitHeading(element);
    if (!split || !split.words.length) {
      if (element) timeline.from(element, { y: 12, autoAlpha: 0, duration: 0.45 }, position);
      return;
    }
    gsap.set(split.words, { display: "inline-block" });
    timeline.from(
      split.words,
      {
        yPercent: 110,
        autoAlpha: 0,
        duration: 0.55,
        stagger: 0.045,
        ease: "power3.out",
        onComplete: () => {
          const index = splitInstances.indexOf(split);
          if (index >= 0) splitInstances.splice(index, 1);
          split.revert();
        },
      },
      position,
    );
  }

  function animateInitial(results) {
    const panel = $(".empty-panel", results);
    const illustration = $(".illustration", results);
    const heading = $(".empty-copy h2", results);
    const copy = $(".empty-copy p", results);
    const timeline = gsap.timeline();

    if (panel) timeline.from(panel, { y: 18, autoAlpha: 0, duration: 0.55 }, 0.12);
    if (illustration) {
      timeline.from(illustration, { scale: 0.92, autoAlpha: 0, duration: 0.7, ease: "power3.out" }, 0.18);
    }
    animateWords(heading, timeline, 0.32);
    if (copy) timeline.from(copy, { y: 10, autoAlpha: 0, duration: 0.45 }, 0.5);
  }

  function animateLoading(results) {
    const status = $(".loading-status", results);
    const heading = $(".results-heading", results);
    const cards = $$(".skeleton-card", results);
    const timeline = gsap.timeline();

    if (status) timeline.from(status, { y: 10, autoAlpha: 0, duration: 0.35 }, 0);
    if (heading) timeline.from(heading, { autoAlpha: 0, duration: 0.35 }, 0.08);
    if (cards.length) {
      timeline.from(cards, { y: 16, autoAlpha: 0, duration: 0.45, stagger: 0.07 }, 0.12);
    }

    const blocks = $$(".skeleton, .skeleton-card", results);
    blocks.forEach((block) => {
      block.classList.add("gsap-shimmer");
    });
    $$(".skeleton-card", results).forEach((card, index) => {
      const tween = gsap.fromTo(
        card,
        { "--shimmer-x": "-120%" },
        {
          "--shimmer-x": "120%",
          duration: 1.5,
          ease: "power1.inOut",
          repeat: -1,
          delay: index * 0.12,
          repeatDelay: 0.25,
        },
      );
      shimmerTweens.push(tween);
    });
  }

  function revealCard(card, delay) {
    const rank = $(".rank", card);
    const rating = $(".rating-pill", card);
    const why = $(".why", card);
    const link = $(".zomato-link", card);
    const timeline = gsap.timeline({ delay });

    timeline.from(card, { y: 28, autoAlpha: 0, duration: 0.6, ease: "power3.out" });
    if (rank) {
      timeline.from(rank, { scale: 0.5, autoAlpha: 0, duration: 0.4, ease: "back.out(2.2)" }, 0.18);
    }
    if (rating) {
      timeline.from(rating, { scale: 0.85, autoAlpha: 0, duration: 0.35, ease: "back.out(1.8)" }, 0.24);
    }
    if (why) {
      timeline.from(why, { y: 8, autoAlpha: 0, duration: 0.4 }, 0.28);
    }
    if (link) {
      timeline.from(link, { x: -6, autoAlpha: 0, duration: 0.3 }, 0.36);
    }
    timeline.eventCallback("onComplete", () => {
      gsap.set([card, rank, rating, why, link].filter(Boolean), { clearProps: "transform,opacity,visibility" });
    });
    return timeline;
  }

  function animateCards(cards) {
    // Reveal every card on render. Cards are not left hidden while waiting for
    // a scroll event, so lower recommendations stay visible and readable.
    cards.forEach((card, index) => {
      revealCard(card, 0.12 + Math.min(index, 7) * 0.09);
    });
  }

  function animateResults(results) {
    const banner = $(".banner", results);
    const heading = $(".results-heading h2", results);
    const meta = $(".results-meta", results);
    const cards = $$(".card", results);
    const details = $(".run-details", results);
    const timeline = gsap.timeline();

    if (banner) {
      timeline.from(banner, { y: -10, autoAlpha: 0, duration: 0.45 }, 0);
    }
    animateWords(heading, timeline, 0.08);
    if (meta) timeline.from(meta, { y: 6, autoAlpha: 0, duration: 0.35 }, 0.22);
    if (details) timeline.from(details, { y: 10, autoAlpha: 0, duration: 0.4 }, 0.35 + Math.min(cards.length, 5) * 0.06);

    animateCards(cards);
    bindCardHover(cards);
  }

  function animateEmpty(results) {
    const panel = $(".empty-panel", results);
    const illustration = $(".illustration", results);
    const heading = $(".empty-copy h2", results);
    const copy = $(".empty-copy p", results);
    const suggestions = $(".suggestions", results);
    const items = $$(".suggestions li", results);
    const timeline = gsap.timeline();

    if (panel) timeline.from(panel, { y: 16, autoAlpha: 0, duration: 0.5 }, 0);
    if (illustration) {
      timeline.from(illustration, { scale: 0.94, autoAlpha: 0, duration: 0.6 }, 0.05);
    }
    animateWords(heading, timeline, 0.18);
    if (copy) timeline.from(copy, { y: 8, autoAlpha: 0, duration: 0.4 }, 0.38);
    if (suggestions) timeline.from(suggestions, { y: 12, autoAlpha: 0, duration: 0.4 }, 0.46);
    if (items.length) timeline.from(items, { x: -8, autoAlpha: 0, duration: 0.3, stagger: 0.07 }, 0.56);
  }

  function animateError(results) {
    const banner = $(".banner-error", results);
    const panel = $(".error-panel", results);
    const icon = $(".error-icon", results);
    const copy = $$(".error-panel .empty-copy, .error-panel .error-detail", results);
    const button = $("#retry-button", results);
    const timeline = gsap.timeline();

    if (banner) timeline.from(banner, { y: -8, autoAlpha: 0, duration: 0.35 }, 0);
    if (panel) timeline.from(panel, { y: 16, autoAlpha: 0, duration: 0.5 }, 0.05);
    if (icon) {
      timeline.from(icon, { scale: 0.6, autoAlpha: 0, duration: 0.45, ease: "back.out(1.8)" }, 0.12);
      timeline.to(icon, { x: -5, duration: 0.07, repeat: 5, yoyo: true, ease: "power1.inOut" }, 0.5);
      timeline.set(icon, { x: 0 });
    }
    if (copy.length) timeline.from(copy, { y: 8, autoAlpha: 0, duration: 0.4, stagger: 0.06 }, 0.25);
    if (button) timeline.from(button, { y: 8, autoAlpha: 0, duration: 0.35 }, 0.4);
  }

  function bindCardHover(cards) {
    if (!hoverQuery.matches) return;
    cards.forEach((card) => {
      if (card.classList.contains("skeleton-card") || card.dataset.hoverBound) return;
      card.dataset.hoverBound = "true";

      const linkIcon = $(".zomato-link .material-symbols-outlined", card);

      card.addEventListener("pointerenter", () => {
        if (!motionAllowed()) return;
        gsap.to(card, {
          y: -3,
          backgroundColor: "#1c1f26",
          duration: 0.28,
          ease: "power2.out",
          overwrite: "auto",
        });
      });

      card.addEventListener("pointerleave", () => {
        gsap.to(card, {
          y: 0,
          backgroundColor: "#17191f",
          duration: 0.32,
          ease: "power2.out",
          overwrite: "auto",
        });
      });

      const link = $(".zomato-link", card);
      if (link && linkIcon) {
        link.addEventListener("pointerenter", () => {
          if (!motionAllowed()) return;
          gsap.to(linkIcon, { x: 3, y: -3, duration: 0.22, ease: "power2.out", overwrite: "auto" });
        });
        link.addEventListener("pointerleave", () => {
          gsap.to(linkIcon, { x: 0, y: 0, duration: 0.22, ease: "power2.out", overwrite: "auto" });
        });
      }
    });
  }

  function onResultsRendered(view) {
    const results = document.getElementById("results");
    if (!results) return;

    const signature = `${view}|${results.innerHTML}`;
    if (signature === lastResultsSignature) return;
    lastResultsSignature = signature;

    clearResultMotion();
    if (!motionAllowed()) return;

    switch (view) {
      case "loading":
        animateLoading(results);
        break;
      case "results":
        animateResults(results);
        break;
      case "empty":
        animateEmpty(results);
        break;
      case "connection":
      case "failure":
        animateError(results);
        break;
      default:
        animateInitial(results);
    }
  }

  /* ---------- Dropdowns ---------- */

  function onListOpen(list) {
    if (!list || !motionAllowed()) return;
    gsap.killTweensOf(list);
    gsap.fromTo(
      list,
      { autoAlpha: 0, y: -8, scaleY: 0.96, transformOrigin: "top center" },
      { autoAlpha: 1, y: 0, scaleY: 1, duration: 0.24, ease: "power2.out", clearProps: "transform,opacity,visibility" },
    );
    const options = $$(".option", list).slice(0, 8);
    if (options.length) {
      gsap.fromTo(options, { autoAlpha: 0, x: -4 }, { autoAlpha: 1, x: 0, duration: 0.2, stagger: 0.018, clearProps: "transform,opacity,visibility" });
    }
  }

  function onListClose(list, done) {
    if (!list || list.hidden || !motionAllowed()) {
      done();
      return;
    }
    gsap.killTweensOf(list);
    gsap.to(list, {
      autoAlpha: 0,
      y: -6,
      duration: 0.14,
      ease: "power2.in",
      overwrite: "auto",
      onComplete: () => {
        done();
        gsap.set(list, { clearProps: "transform,opacity,visibility" });
      },
    });
  }

  function animateChevron(chevron, open) {
    if (!chevron || !motionAllowed()) return;
    if (chevron.textContent.trim() === "error") return;
    gsap.to(chevron, { rotation: open ? 180 : 0, duration: 0.25, ease: "power2.out", overwrite: "auto" });
  }

  /* ---------- Validation and notes ---------- */

  function onValidationError(field) {
    if (!field || !motionAllowed()) return;
    const input = $(".input-wrap", field) || field;
    const message = $(".field-error", field);
    gsap.killTweensOf(input);
    gsap.fromTo(
      input,
      { x: 0 },
      {
        keyframes: [
          { x: -8, duration: 0.06 },
          { x: 7, duration: 0.07 },
          { x: -5, duration: 0.07 },
          { x: 3, duration: 0.06 },
          { x: 0, duration: 0.06 },
        ],
        ease: "power1.inOut",
      },
    );
    if (message && !message.hidden) {
      gsap.fromTo(message, { y: -4, autoAlpha: 0 }, { y: 0, autoAlpha: 1, duration: 0.25, clearProps: "transform,opacity,visibility" });
    }
  }

  function onNoteShown(note) {
    if (!note || note.hidden || !motionAllowed()) return;
    gsap.fromTo(note, { y: -6, autoAlpha: 0 }, { y: 0, autoAlpha: 1, duration: 0.35, clearProps: "transform,opacity,visibility" });
  }

  /* ---------- Status pill ---------- */

  function onStatusChange() {
    const pill = document.getElementById("api-status");
    const text = document.getElementById("api-status-text");
    if (!pill || !text) return;
    const next = `${pill.className}|${text.textContent}`;
    if (next === statusText) return;
    const first = statusText === "";
    statusText = next;
    if (first || !motionAllowed()) return;

    const dot = $(".status-dot", pill);
    gsap.fromTo(pill, { scale: 0.94 }, { scale: 1, duration: 0.4, ease: "back.out(2)", clearProps: "transform" });
    gsap.fromTo(text, { autoAlpha: 0, y: 4 }, { autoAlpha: 1, y: 0, duration: 0.3, clearProps: "transform,opacity,visibility" });
    if (dot) {
      gsap.fromTo(dot, { scale: 0.2 }, { scale: 1, duration: 0.45, ease: "elastic.out(1, 0.5)", clearProps: "transform" });
    }
  }

  /* ---------- Sliders ---------- */

  function bumpValue(element) {
    if (!element || !motionAllowed()) return;
    gsap.fromTo(element, { scale: 1.18 }, { scale: 1, duration: 0.3, ease: "back.out(2.5)", overwrite: "auto", clearProps: "transform" });
  }

  /* ---------- Buttons ---------- */

  function bindButtons() {
    if (!hoverQuery.matches) return;
    document.addEventListener("pointerover", (event) => {
      const button = event.target.closest && event.target.closest(".btn");
      if (!button || button.disabled || !motionAllowed()) return;
      if (event.relatedTarget && button.contains(event.relatedTarget)) return;
      gsap.to(button, { y: -1, duration: 0.18, ease: "power2.out", overwrite: "auto" });
    });
    document.addEventListener("pointerout", (event) => {
      const button = event.target.closest && event.target.closest(".btn");
      if (!button) return;
      if (event.relatedTarget && button.contains(event.relatedTarget)) return;
      gsap.to(button, { y: 0, scale: 1, duration: 0.2, ease: "power2.out", overwrite: "auto" });
    });
    document.addEventListener("pointerdown", (event) => {
      const button = event.target.closest && event.target.closest(".btn");
      if (!button || button.disabled || !motionAllowed()) return;
      gsap.to(button, { scale: 0.97, duration: 0.1, ease: "power2.out", overwrite: "auto" });
    });
    const release = (event) => {
      const button = event.target.closest && event.target.closest(".btn");
      if (!button) return;
      gsap.to(button, { scale: 1, duration: 0.25, ease: "back.out(2)", overwrite: "auto" });
    };
    document.addEventListener("pointerup", release);
    document.addEventListener("pointercancel", release);
  }

  /* ---------- Disclosures ---------- */

  function animateDisclosure(details, open) {
    const body = details.querySelector(":scope > .disclosure-body");
    const icon = details.querySelector(":scope > .disclosure-summary .disclosure-icon");
    if (!body) {
      details.open = open;
      return;
    }

    gsap.killTweensOf([body, icon].filter(Boolean));

    if (!motionAllowed()) {
      details.open = open;
      delete details.dataset.motionOpen;
      if (icon) gsap.set(icon, { rotation: open ? 180 : 0 });
      return;
    }

    details.classList.add("is-animating");
    details.style.overflow = "hidden";

    if (open) {
      details.open = true;
      const height = body.offsetHeight;
      gsap.fromTo(
        body,
        { height: 0, autoAlpha: 0, paddingTop: 0, marginTop: 0 },
        {
          height,
          autoAlpha: 1,
          paddingTop: 16,
          marginTop: 12,
          duration: 0.36,
          ease: "power2.inOut",
          onComplete: () => {
            gsap.set(body, { clearProps: "height,opacity,visibility,paddingTop,marginTop" });
            details.style.overflow = "";
            details.classList.remove("is-animating");
            delete details.dataset.motionOpen;
          },
        },
      );
      if (icon) gsap.to(icon, { rotation: 180, duration: 0.3, ease: "power2.out" });
      return;
    }

    gsap.to(body, {
      height: 0,
      autoAlpha: 0,
      paddingTop: 0,
      marginTop: 0,
      duration: 0.28,
      ease: "power2.inOut",
      onComplete: () => {
        details.open = false;
        gsap.set(body, { clearProps: "height,opacity,visibility,paddingTop,marginTop" });
        details.style.overflow = "";
        details.classList.remove("is-animating");
        delete details.dataset.motionOpen;
      },
    });
    if (icon) gsap.to(icon, { rotation: 0, duration: 0.28, ease: "power2.out" });
  }

  function bindDisclosures() {
    document.addEventListener("click", (event) => {
      const summary = event.target.closest && event.target.closest(".disclosure-summary");
      if (!summary) return;
      const details = summary.parentElement;
      if (!details || details.tagName !== "DETAILS") return;
      if (summary.getAttribute("aria-disabled") === "true") {
        event.preventDefault();
        return;
      }
      event.preventDefault();
      const currentlyOpen = details.dataset.motionOpen !== undefined
        ? details.dataset.motionOpen === "true"
        : details.open;
      const willOpen = !currentlyOpen;
      details.dataset.motionOpen = String(willOpen);
      animateDisclosure(details, willOpen);
    });
  }

  /* ---------- Reduced motion changes ---------- */

  function handleMotionPreference() {
    reduceMotion = motionQuery.matches;
    if (reduceMotion) {
      gsap.globalTimeline.getChildren(true, true, false).forEach((tween) => tween.progress(1));
      clearResultMotion();
      revealPage();
      placeIndicator(false);
      $$("[style]").forEach((element) => {
        if (element.closest("#results") || element.matches(".topbar, .preferences, .brand-mark, .status-pill")) {
          gsap.set(element, { clearProps: "transform,opacity,visibility" });
        }
      });
    }
  }

  if (motionQuery.addEventListener) motionQuery.addEventListener("change", handleMotionPreference);

  window.ZomatoMotion = {
    onResultsRendered,
    onListOpen,
    onListClose,
    animateChevron,
    onValidationError,
    onNoteShown,
    onStatusChange,
    bumpValue,
    placeIndicator,
  };

  root.classList.add("gsap-ready");
  bindBudget();
  bindButtons();
  bindDisclosures();

  const ratingValue = document.getElementById("min-rating-value");
  const ratingInput = document.getElementById("min-rating");
  if (ratingInput && ratingValue) {
    ratingInput.addEventListener("input", () => bumpValue(ratingValue.parentElement || ratingValue));
  }
  const resultsValue = document.getElementById("num-results-value");
  const resultsInput = document.getElementById("num-results");
  if (resultsInput && resultsValue) {
    resultsInput.addEventListener("input", () => bumpValue(resultsValue));
  }

  const statusPill = document.getElementById("api-status");
  if (statusPill && window.MutationObserver) {
    const observer = new MutationObserver(() => onStatusChange());
    observer.observe(statusPill, { attributes: true, childList: true, subtree: true, characterData: true });
    onStatusChange();
  }

  const note = document.getElementById("dropdown-note");
  if (note && window.MutationObserver) {
    const observer = new MutationObserver(() => {
      if (!note.hidden) onNoteShown(note);
    });
    observer.observe(note, { attributes: true, attributeFilter: ["hidden"] });
  }

  animateEntrance();

  const results = document.getElementById("results");
  if (results) {
    const view = results.getAttribute("aria-busy") === "true" ? "loading" : "initial";
    const currentView = results.querySelector(".empty-panel .illustration-initial")
      ? "initial"
      : results.querySelector(".skeleton-card")
        ? "loading"
        : results.querySelector(".card")
          ? "results"
          : results.querySelector(".suggestions")
            ? "empty"
            : results.querySelector(".error-panel")
              ? "connection"
              : view;
    onResultsRendered(currentView);
  }
})();
