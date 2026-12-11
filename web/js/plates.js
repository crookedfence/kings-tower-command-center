/* Pick a pre-upscaled plate. Swapping the src is the only work on resize. */
function ktPlate(kind, devicePx) {
  const steps = [1920, 2560, 3840];
  let pick = 3840;
  for (let i = 0; i < steps.length; i += 1) {
    if (steps[i] >= devicePx) { pick = steps[i]; break; }
  }
  return "art/" + kind + "-" + pick + ".webp";
}
window.ktPlate = ktPlate;
window.KT_PORTRAIT = {
  src: "art/kt-scene-portrait.jpg",
  w: 1280,
  h: 2773.3333,
  bandX: 0,
  bandY: 1180,
};
window.KT_WIDE = {
  src: "art/kt-scene-wide.jpg",
  w: 1680,
  h: 720,
  bandX: 200,
  bandY: 0,
};

(function preload() {
  [1920, 2560, 3840].forEach((size) => {
    ["city", "room"].forEach((kind) => {
      const img = new Image();
      img.src = "art/" + kind + "-" + size + ".webp";
    });
  });
}());
