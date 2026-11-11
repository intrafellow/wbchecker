export function initLottie(container) {
  if (!container) return null;
  if (!window.lottie || typeof window.lottie.loadAnimation !== 'function') {
    container.innerHTML = `
      <div class="spinner">
        <div></div><div></div><div></div><div></div>
      </div>
    `;
    return null;
  }
  const anim = window.lottie.loadAnimation({
    container,
    renderer: 'svg',
    loop: true,
    autoplay: true,
    animationData: {
      v: "5.7.6",
      fr: 60,
      ip: 0,
      op: 120,
      w: 200,
      h: 200,
      nm: "neon-ring",
      ddd: 0,
      assets: [],
      layers: [
        {
          ddd: 0, ind: 1, ty: 4, nm: "ring", sr: 1,
          ks: {
            o: { a: 0, k: 100 },
            r: { a: 1, k: [{ t: 0, s: 0 }, { t: 120, s: 360 }] },
            p: { a: 0, k: [100, 100, 0] },
            a: { a: 0, k: [0, 0, 0] },
            s: { a: 0, k: [100, 100, 100] }
          },
          shapes: [
            {
              ty: "gr",
              it: [
                { ty: "st", c: { a: 0, k: [0.63, 0, 1, 1] }, o: { a: 0, k: 100 }, w: { a: 0, k: 8 }, lc: 2, lj: 2 },
                { ty: "el", p: { a: 0, k: [0, 0] }, s: { a: 0, k: [120, 120] } },
                { ty: "tr", p: { a: 0, k: [0, 0] }, a: { a: 0, k: [0, 0] }, s: { a: 0, k: [100, 100] }, r: { a: 0, k: 0 }, o: { a: 0, k: 100 } }
              ],
              nm: "ring"
            }
          ]
        }
      ]
    }
  });

  return anim;
}
