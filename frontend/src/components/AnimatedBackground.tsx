import { useEffect, useRef } from "react";

/**
 * Decorative background that echoes what the dashboard models:
 * - small drifting points are mosquitoes (vectors), larger rings are people (hosts);
 * - when a vector passes close to a host a faint contact line is drawn, and a susceptible
 *   host may turn infectious (amber), then recover (teal) and later become susceptible again,
 *   a loose picture of the s → i → r cycle in the host–vector equations;
 * - along the bottom, seasonal outbreak curves scroll slowly, like the weekly case series.
 * It is purely visual, carries no data, pauses in hidden tabs and stays still when the
 * user prefers reduced motion.
 */

type HostState = "s" | "i" | "r";

interface Vector {
  x: number;
  y: number;
  vx: number;
  vy: number;
}

interface Host {
  x: number;
  y: number;
  state: HostState;
  timer: number;
  pulse: number;
}

interface Palette {
  vector: string;
  host: string;
  infected: string;
  recovered: string;
  contact: string;
  waveA: string;
  waveB: string;
  alpha: number;
}

function readPalette(): Palette {
  const dark = document.documentElement.dataset.theme === "dark";
  return dark
    ? {
        vector: "148,163,184",
        host: "148,163,184",
        infected: "245,158,11",
        recovered: "45,212,191",
        contact: "45,212,191",
        waveA: "45,212,191",
        waveB: "245,158,11",
        alpha: 1,
      }
    : {
        vector: "71,85,105",
        host: "71,85,105",
        infected: "217,119,6",
        recovered: "13,148,136",
        contact: "13,148,136",
        waveA: "13,148,136",
        waveB: "217,119,6",
        alpha: 0.85,
      };
}

/** One season: a skewed bump (slow rise in the monsoon, faster fall in winter). */
function seasonal(phase: number): number {
  const p = ((phase % 1) + 1) % 1;
  const peak = 0.62;
  const width = p < peak ? 0.16 : 0.09;
  return Math.exp(-((p - peak) ** 2) / (2 * width * width));
}

export function AnimatedBackground() {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;

    const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
    let palette = readPalette();
    let width = 0;
    let height = 0;
    let vectors: Vector[] = [];
    let hosts: Host[] = [];
    let frame = 0;
    let last = performance.now();
    let t = 0;

    const seed = () => {
      const area = width * height;
      const nHosts = Math.max(8, Math.min(26, Math.round(area / 70000)));
      const nVectors = Math.max(18, Math.min(70, Math.round(area / 26000)));
      hosts = Array.from({ length: nHosts }, () => ({
        x: Math.random() * width,
        y: Math.random() * height * 0.78,
        state: Math.random() < 0.12 ? "i" : "s",
        timer: Math.random() * 6,
        pulse: 0,
      }));
      vectors = Array.from({ length: nVectors }, () => {
        const a = Math.random() * Math.PI * 2;
        const s = 12 + Math.random() * 18;
        return {
          x: Math.random() * width,
          y: Math.random() * height,
          vx: Math.cos(a) * s,
          vy: Math.sin(a) * s,
        };
      });
    };

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
      width = window.innerWidth;
      height = window.innerHeight;
      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      seed();
    };

    const step = (dt: number) => {
      t += dt;
      for (const v of vectors) {
        // Random walk with a gentle speed limit.
        v.vx += (Math.random() - 0.5) * 30 * dt;
        v.vy += (Math.random() - 0.5) * 30 * dt;
        const sp = Math.hypot(v.vx, v.vy);
        const max = 30;
        if (sp > max) {
          v.vx *= max / sp;
          v.vy *= max / sp;
        }
        v.x += v.vx * dt;
        v.y += v.vy * dt;
        if (v.x < -20) v.x = width + 20;
        if (v.x > width + 20) v.x = -20;
        if (v.y < -20) v.y = height + 20;
        if (v.y > height + 20) v.y = -20;
      }
      for (const h of hosts) {
        h.timer -= dt;
        h.pulse = Math.max(0, h.pulse - dt * 0.8);
        if (h.state === "i" && h.timer <= 0) {
          h.state = "r";
          h.timer = 10 + Math.random() * 8;
        } else if (h.state === "r" && h.timer <= 0) {
          h.state = "s";
        }
      }
    };

    const draw = () => {
      ctx.clearRect(0, 0, width, height);
      const A = palette.alpha;
      const reach = 70;

      // Contacts between vectors and hosts.
      for (const h of hosts) {
        for (const v of vectors) {
          const d = Math.hypot(v.x - h.x, v.y - h.y);
          if (d < reach) {
            const k = 1 - d / reach;
            ctx.strokeStyle = `rgba(${palette.contact},${0.16 * k * A})`;
            ctx.lineWidth = 1;
            ctx.beginPath();
            ctx.moveTo(h.x, h.y);
            ctx.lineTo(v.x, v.y);
            ctx.stroke();
            if (!reduce && h.state === "s" && d < 18 && Math.random() < 0.004) {
              h.state = "i";
              h.timer = 5 + Math.random() * 5;
              h.pulse = 1;
            }
          }
        }
      }

      // Hosts.
      for (const h of hosts) {
        const col = h.state === "i" ? palette.infected : h.state === "r" ? palette.recovered : palette.host;
        const a = h.state === "s" ? 0.22 : 0.42;
        ctx.strokeStyle = `rgba(${col},${a * A})`;
        ctx.lineWidth = 1.2;
        ctx.beginPath();
        ctx.arc(h.x, h.y, 6, 0, Math.PI * 2);
        ctx.stroke();
        ctx.fillStyle = `rgba(${col},${a * 0.5 * A})`;
        ctx.beginPath();
        ctx.arc(h.x, h.y, 2, 0, Math.PI * 2);
        ctx.fill();
        if (h.pulse > 0) {
          ctx.strokeStyle = `rgba(${palette.infected},${0.35 * h.pulse * A})`;
          ctx.beginPath();
          ctx.arc(h.x, h.y, 6 + (1 - h.pulse) * 26, 0, Math.PI * 2);
          ctx.stroke();
        }
      }

      // Vectors.
      ctx.fillStyle = `rgba(${palette.vector},${0.38 * A})`;
      for (const v of vectors) {
        ctx.beginPath();
        ctx.arc(v.x, v.y, 1.3, 0, Math.PI * 2);
        ctx.fill();
      }

      // Seasonal outbreak waves along the bottom.
      const base = height * 0.985;
      const amp = Math.min(150, height * 0.17);
      const period = Math.max(420, width * 0.55);
      const waves: [string, number, number, number][] = [
        [palette.waveA, 1, 0, 0.2],
        [palette.waveB, 0.62, 0.33, 0.14],
      ];
      for (const [col, scale, offset, a] of waves) {
        const shift = (t * 14) / period + offset;
        const grad = ctx.createLinearGradient(0, base - amp * scale, 0, base);
        grad.addColorStop(0, `rgba(${col},${a * 0.55 * A})`);
        grad.addColorStop(1, `rgba(${col},0)`);
        ctx.beginPath();
        ctx.moveTo(0, base);
        for (let x = 0; x <= width + 8; x += 8) {
          ctx.lineTo(x, base - amp * scale * seasonal(x / period + shift));
        }
        ctx.lineTo(width, base);
        ctx.closePath();
        ctx.fillStyle = grad;
        ctx.fill();
        ctx.beginPath();
        for (let x = 0; x <= width + 8; x += 8) {
          const y = base - amp * scale * seasonal(x / period + shift);
          if (x === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.strokeStyle = `rgba(${col},${a * A})`;
        ctx.lineWidth = 1.2;
        ctx.stroke();
      }
    };

    const loop = (now: number) => {
      const dt = Math.min(0.05, (now - last) / 1000);
      last = now;
      step(dt);
      draw();
      frame = requestAnimationFrame(loop);
    };

    resize();
    if (reduce) {
      draw();
    } else {
      frame = requestAnimationFrame(loop);
    }

    const onResize = () => {
      resize();
      if (reduce) draw();
    };
    const onVisibility = () => {
      if (reduce) return;
      if (document.hidden) {
        cancelAnimationFrame(frame);
      } else {
        last = performance.now();
        frame = requestAnimationFrame(loop);
      }
    };
    const themeObserver = new MutationObserver(() => {
      palette = readPalette();
      if (reduce) draw();
    });
    themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    window.addEventListener("resize", onResize);
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      cancelAnimationFrame(frame);
      themeObserver.disconnect();
      window.removeEventListener("resize", onResize);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, []);

  return (
    <canvas
      ref={ref}
      aria-hidden="true"
      className="pointer-events-none fixed inset-0"
      style={{ zIndex: -1 }}
    />
  );
}
