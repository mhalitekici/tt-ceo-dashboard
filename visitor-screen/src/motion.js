(() => {
  'use strict';

  const { gsap, DrawSVGPlugin, MotionPathPlugin } = window;
  if (!gsap || !DrawSVGPlugin || !MotionPathPlugin) return;

  gsap.registerPlugin(DrawSVGPlugin, MotionPathPlugin);

  const root = document.documentElement;
  const preference = matchMedia('(prefers-reduced-motion: reduce)');
  const requested = new URLSearchParams(location.search).get('motion');
  const all = (selector, scope = document) => [...scope.querySelectorAll(selector)];
  const loop = (repeatDelay = 0) => gsap.timeline({ paused: true, repeat: -1, repeatDelay });

  const master = gsap.timeline({ paused: true });
  const field = loop();
  const fiber = loop(1.2);
  const technology = loop(.22);
  const glyphs = loop(.55);
  const identity = loop(4.4);
  const prestige = loop(3.2);
  const band = loop(2.1);

  function pulse(timeline, target, at, duration, strength = 1) {
    timeline.to(target, {
      keyframes: { opacity: [0, strength, 0], easeEach: 'sine.inOut' }, duration
    }, at);
  }

  function sendLight(timeline, paths, at, duration, stagger = 0) {
    timeline.fromTo(paths, { drawSVG: '0% 0%', opacity: 0 }, {
      drawSVG: '0% 26%', opacity: .98, duration: duration * .29,
      stagger, ease: 'sine.out', immediateRender: false
    }, at);
    timeline.to(paths, {
      drawSVG: '100% 100%', opacity: .22, duration: duration * .71, stagger, ease: 'none'
    }, at + duration * .29);
  }

  function packet(timeline, dot, path, at, duration, strength = 1) {
    timeline.fromTo(dot, { opacity: 0 }, {
      opacity: strength, duration: .15, ease: 'sine.out', immediateRender: false
    }, at);
    timeline.fromTo(dot, { x: 0, y: 0 }, {
      motionPath: { path, align: path, alignOrigin: [.5, .5] },
      duration, ease: 'none', immediateRender: false
    }, at);
    timeline.to(dot, { opacity: 0, duration: .19, ease: 'sine.in' }, at + duration - .12);
  }

  function sweepText(timeline, target, at, duration) {
    timeline.fromTo(target, { backgroundPosition: '100% 50%' }, {
      backgroundPosition: '0% 50%', duration, ease: 'sine.inOut', immediateRender: false
    }, at);
  }

  master.fromTo('.welcome h1', { clipPath: 'inset(-16% 100% -37% -3%)', x: -12 }, {
    clipPath: 'inset(-16% -3% -37% -3%)', clearProps: 'clipPath', x: 0, duration: 1.09, ease: 'power3.out'
  }, .03);
  master.fromTo('.brand-message', { clipPath: 'inset(-16% 100% -37% -3%)' }, {
    clipPath: 'inset(-16% -3% -37% -3%)', clearProps: 'clipPath', duration: .96, ease: 'power3.inOut'
  }, .26);
  master.fromTo('.brand-rail', { scaleX: .09 }, {
    scaleX: 1, duration: 1.05, ease: 'power2.inOut', stagger: .07
  }, .25);

  const prepareCounters = all('[data-count-to]').map((number, index) => {
    const display = number.querySelector('.metric-display');
    const label = number.dataset.countTo;
    const target = Number(label.replaceAll('.', '').replace(',', '.'));
    const places = label.split(',')[1]?.length ?? 0;
    const format = new Intl.NumberFormat('tr-TR', {
      useGrouping: label.includes('.'), minimumFractionDigits: places, maximumFractionDigits: places
    });
    const counter = { current: target * .16 };
    master.to(counter, {
      current: target, duration: 1.58 + (index % 3) * .14, ease: 'power2.out',
      onUpdate: () => {
        const next = format.format(counter.current);
        if (display.textContent !== next) display.textContent = next;
      },
      onComplete: () => { display.textContent = label; }
    }, .09 + index * .064);
    return () => { display.textContent = format.format(counter.current); };
  });

  const planes = [
    ['.field-blue', [18, -4, -24, -5, 18], [-3, 3, 9, 0, -3]],
    ['.field-lagoon', [17, 3, -23, -9, 17], [15, -3, -19, -5, 15]],
    ['.field-ice', [-3, -17, -3, 14, -3], [-8, 4, 9, 2, -8]],
    ['.fiber-color', [24, -4, -28, -7, 24], [-5, 3, 9, -2, -5]],
    ['.archive-color', [14, 2, -23, -2, 14], [-2, 5, -10, 3, -2]],
    ['.brand-band-color', [11, -14, -21, -6, 11], [0, 0, 0, 0, 0]]
  ];
  for (const [plane, x, y] of planes) {
    field.set(plane, { xPercent: x[0], yPercent: y[0] }, 0);
    field.to(plane, {
      keyframes: { xPercent: x, yPercent: y, easeEach: 'sine.inOut' }, duration: 24
    }, 0);
  }

  const filaments = all('.cable-current');
  const filamentDots = all('.cable-packet');
  const cableTips = all('.cable-flare');
  for (const [index, path] of filaments.entries()) {
    const at = .18 + index * .215;
    const duration = 1.5;
    sendLight(fiber, path, at, duration);
    packet(fiber, filamentDots[index], path, at, duration, .94);
    pulse(fiber, cableTips[index], at + duration - .14, .94, index === 2 ? 1 : .78);
  }

  const feedPaths = all('.signal-route');
  const feedLines = all('.signal-light');
  const feedDots = all('.signal-pulse');
  const hubs = all('.map-hub');
  for (const [index, path] of feedPaths.entries()) {
    const at = 1.69 + index * .375;
    const duration = 1.29 + index * .18;
    sendLight(fiber, feedLines[index], at, duration);
    packet(fiber, feedDots[index], path, at, duration);
    pulse(fiber, hubs[index], at + duration - .12, 1.42, .92);
  }

  const branches = all('.map-sweep');
  const branchDots = all('.map-packet');
  for (const [index, path] of branches.entries()) {
    const at = 2.96 + index * .235;
    const duration = index < 3 ? 3 : 1.88;
    sendLight(fiber, path, at, duration);
    packet(fiber, branchDots[index], path, at, duration, .88);
  }

  const provinces = all('[data-province]').sort((a, b) => Number(a.dataset.province) - Number(b.dataset.province));
  fiber.to(provinces, {
    keyframes: {
      fill: ['#0d4675', '#2082ae', '#1aa8bd', '#0d4675'],
      stroke: ['#78cdef', '#a0f8ff', '#e1ffff', '#78cdef'],
      easeEach: 'sine.inOut'
    },
    duration: 1.48, stagger: .038
  }, 3.05);
  fiber.to(all('.province-flash'), {
    keyframes: { opacity: [0, .93, .78, 0], easeEach: 'sine.inOut' }, duration: 1.18, stagger: .038
  }, 3.12);
  fiber.to(provinces, {
    keyframes: { fill: ['#0d4675', '#1d739e', '#0d4675'], stroke: ['#78cdef', '#c0f5ff', '#78cdef'], easeEach: 'sine.inOut' },
    duration: 1.4
  }, 7.65);
  pulse(fiber, '.map-bloom', 6.3, 2.8, .99);

  const iconTiming = {
    mobile: { rise: .41, hold: .33, step: .19 },
    router: { rise: .44, hold: .28, step: .21 },
    landline: { rise: .21, hold: .26, step: .145 },
    screen: { rise: .57, hold: .46, step: .23 },
    phone: { rise: .42, hold: .26, step: .14 },
    'play-screen': { rise: .45, hold: .35 },
    'connected-home': { rise: .41, hold: .24, step: .22 },
    archive: { rise: .46, hold: .37, step: .16 }
  };

  function animateIcon(timeline, icon, at) {
    const name = icon.dataset.glyph;
    if (name === 'people') {
      const color = icon.closest('.corporate') ? '#ffefa9' : '#0a8ab0';
      timeline.to(all('.person-piece', icon), {
        scale: 1.15, y: -.5, color, transformOrigin: '50% 66%',
        duration: .59, stagger: { each: .255, repeat: 1, yoyo: true }, ease: 'sine.inOut'
      }, at);
      return;
    }

    const marks = all('.icon-effect', icon);
    const travel = { speed: 1.42, 'fiber-terminal': 1.24, globe: 1.76 }[name];
    if (travel) {
      sendLight(timeline, marks, at, travel, .16);
    } else {
      const { rise, hold, step = 0 } = iconTiming[name];
      timeline.fromTo(marks, { drawSVG: '0% 0%', opacity: 0 }, {
        drawSVG: '0% 100%', opacity: .97, duration: rise, stagger: step, ease: 'sine.out', immediateRender: false
      }, at);
      timeline.to(marks, { opacity: 0, duration: .46, stagger: step, ease: 'sine.inOut' }, at + rise + hold);
    }

    if (name === 'speed') {
      timeline.to(icon.querySelector('.speed-needle'), {
        rotation: 26, svgOrigin: '12 16', duration: .55, repeat: 1, yoyo: true, ease: 'power2.inOut'
      }, at + .1);
    }

    if (name === 'fiber-terminal') {
      all('.icon-packet', icon).forEach((dot, index) => packet(timeline, dot, marks[index], at + index * .21, .87));
    }

    if (name === 'screen') {
      pulse(timeline, icon.querySelector('.tv-play'), at + .54, 1.07, .83);
    }
  }

  const iconGroups = [
    ['.subscriber [data-glyph]', .22, .55],
    ['.fiber [data-glyph]', .62, 1.06],
    ['.corporate [data-glyph]', 2.37, .89]
  ];
  for (const [selector, start, gap] of iconGroups) {
    for (const [index, icon] of all(selector).entries()) animateIcon(glyphs, icon, start + index * gap);
  }

  technology.fromTo('.monitor-sheen', { x: 0, opacity: .21 }, {
    x: 390, opacity: .68, duration: 2.02, ease: 'sine.inOut'
  }, 0);
  technology.to('.monitor-sheen', { opacity: 0, duration: .31 }, 1.83);
  technology.to('.monitor-mark', {
    x: index => [-15, 25, 17][index], y: index => [10, -5, 3][index],
    scale: index => [1.16, .87, 1.22][index], transformOrigin: '50% 50%',
    duration: 1.55, stagger: { each: .18, repeat: 1, yoyo: true }, ease: 'sine.inOut'
  }, .13);
  pulse(technology, '.monitor-source', .26, 2.04, .9);
  pulse(technology, '.monitor-source', 2.55, 2.1, .97);

  const badgeIcons = all('.technology-ports [data-glyph]');
  const portHalos = all('.port-halo');
  all('.tech-stream').forEach((stream, index) => {
    const track = stream.querySelector('.tech-flow-track');
    const trace = stream.querySelector('.tech-flow-current');
    const dots = all('.tech-packet', stream);
    for (const [round, offset] of [.41, 2.76].entries()) {
      const at = offset + index * .35;
      const duration = 1.26 + index * .095;
      sendLight(technology, trace, at, duration);
      packet(technology, dots[round], track, at, duration);
      pulse(technology, portHalos[index], at + duration - .04, .66, .94);
      animateIcon(technology, badgeIcons[index], at + duration);
    }
  });

  identity.to('.masthead-plane-ice', { x: -145, y: 10, duration: 5.2, repeat: 1, yoyo: true, ease: 'sine.inOut' }, 0);
  identity.to('.masthead-plane-blue', { x: -237, y: 24, duration: 5.8, repeat: 1, yoyo: true, ease: 'sine.inOut' }, .33);
  identity.to('.masthead-plane-cyan', { x: -183, y: -29, duration: 5.55, repeat: 1, yoyo: true, ease: 'sine.inOut' }, .61);
  identity.to('.masthead-glint', { opacity: .89, duration: 2.5, repeat: 1, yoyo: true, ease: 'sine.inOut' }, 1.33);
  sweepText(identity, '.welcome h1', 3.52, 2.4);

  identity.fromTo('.chapter-title', { '--rule-shine': '-30%', '--rule-alpha': 0 }, {
    '--rule-shine': '126%', '--rule-alpha': .87,
    ease: 'power1.inOut', duration: 1.71, stagger: .71, immediateRender: false
  }, 6.05);

  prestige.to('.archive-edge-blue', { x: -39, y: -31, duration: 5.3, repeat: 1, yoyo: true, ease: 'sine.inOut' }, 0);
  prestige.to('.archive-edge-gold', { x: -11, y: 26, duration: 5.1, repeat: 1, yoyo: true, ease: 'sine.inOut' }, .78);
  sweepText(prestige, ['.heritage-copy .metric-display', '.heritage-copy p'], 2.26, 2.34);
  sweepText(prestige, ['.heritage-copy .metric-display', '.heritage-copy p'], 7.48, 2.15);

  band.fromTo('.brand-rail i', { xPercent: -115 }, {
    xPercent: 236, duration: 3.2, stagger: .35, ease: 'sine.inOut', immediateRender: false
  }, .21);
  band.fromTo('.band-facets', { x: 0 }, {
    x: '-116vw', duration: 5.1, ease: 'sine.inOut', immediateRender: false
  }, 0);
  pulse(band, '.band-facets', 0, 5.05, .36);
  sweepText(band, '.brand-message', 1.55, 2.53);

  const ambient = [field, fiber, technology, glyphs, identity, prestige, band];
  function updateMotion() {
    const still = requested === 'static' || preference.matches;
    const paused = requested === 'paused';
    const running = !still && !paused && !document.hidden;

    root.dataset.motion = still ? 'static' : paused ? 'paused' : 'active';
    for (const sequence of ambient) {
      if (still || paused) sequence.pause(0);
      else sequence.paused(!running);
    }
    if (!running) master.progress(1).pause();
    return running;
  }

  preference.addEventListener('change', updateMotion);
  document.addEventListener('visibilitychange', updateMotion);
  if (updateMotion()) {
    for (const prepare of prepareCounters) prepare();
    master.play();
  }
})();
