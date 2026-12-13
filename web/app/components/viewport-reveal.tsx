"use client";

import { useEffect } from "react";

const visibleThreshold = 0.01;
const staggerInterval = 65;
const maxStaggerDelay = 320;

export function ViewportReveal() {
  useEffect(() => {
    const root = document.documentElement;
    if (!root.hasAttribute("data-viewport-reveals")) return;

    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const observed = new Set<Element>();
    const animating = new Map<Element, Animation>();
    const observer = new IntersectionObserver(entries => {
      const entering = new Map<Element, number>();
      for (const { target, boundingClientRect, isIntersecting, intersectionRatio } of entries) {
        if (!isIntersecting || intersectionRatio < visibleThreshold ||
          !observed.has(target) || target.hasAttribute("data-revealed")) continue;

        markRevealed(target);
        if (reducedMotion.matches || target.matches(":focus-within, :target")) continue;
        entering.set(target, Math.round(boundingClientRect.top));
      }

      // Items on the same row start together. Compress the sequence for long lists.
      const rows = [...new Set(entering.values())].sort((a, b) => a - b);
      const interval = Math.min(staggerInterval, maxStaggerDelay / Math.max(1, rows.length - 1));
      const delays = new Map(rows.map((top, index) => [top, index * interval]));
      for (const [target, top] of entering) {
        // Backwards fill keeps the starting opacity and offset in place during the delay.
        const animation = target.animate(
          [{ opacity: 0, translate: "0 12px" }, { opacity: 1, translate: "0 0" }],
          { duration: 360, delay: delays.get(top), easing: "cubic-bezier(0.2, 0.65, 0.3, 1)", fill: "backwards" },
        );
        animating.set(target, animation);
        animation.onfinish = animation.oncancel = () => animating.delete(target);
      }
    }, { threshold: visibleThreshold });

    function markRevealed(target: Element) {
      target.setAttribute("data-revealed", "");
      observer.unobserve(target);
    }

    const syncTargets = () => {
      const targets = new Set(document.querySelectorAll("[data-reveal]"));
      for (const target of observed) {
        if (targets.has(target)) continue;
        observer.unobserve(target);
        observed.delete(target);
        animating.get(target)?.cancel();
      }
      for (const target of targets) {
        if (observed.has(target)) continue;
        if (!target.hasAttribute("data-revealed")) observer.observe(target);
        observed.add(target);
      }
    };
    const mutations = new MutationObserver(syncTargets);

    const stop = () => {
      mutations.disconnect();
      observer.disconnect();
      observed.clear();
      for (const animation of animating.values()) animation.cancel();
    };
    const updateMotion = () => {
      if (reducedMotion.matches) {
        for (const animation of animating.values()) animation.cancel();
      }
    };
    const revealFocused = (event: FocusEvent) => {
      if (!(event.target instanceof Element)) return;
      const target = event.target.closest("[data-reveal]");
      if (target) markRevealed(target);
      for (const [target, animation] of animating) {
        if (target.contains(event.target)) animation.cancel();
      }
    };

    syncTargets();
    mutations.observe(document.body, { childList: true, subtree: true });
    root.dataset.viewportReveals = "ready";
    reducedMotion.addEventListener("change", updateMotion);
    document.addEventListener("focusin", revealFocused);
    return () => {
      stop();
      reducedMotion.removeEventListener("change", updateMotion);
      document.removeEventListener("focusin", revealFocused);
    };
  }, []);

  return null;
}
