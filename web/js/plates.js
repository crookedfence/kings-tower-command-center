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
/* Desktop city. The approved 1280x720 photograph is the only skyline.
   Past its edges the stage is a soft dark haze, not more buildings. */
window.KT_CITY = {
  src: "art/kt-scene-city-ext.webp",
  w: 1840,
  h: 1220,
  padX: 280,
  padY: 460,
  focalX: 0,
  focalY: 0,
  focalW: 1280,
  focalH: 720,
};

(function preload() {
  [1920, 2560, 3840].forEach((size) => {
    ["city", "room"].forEach((kind) => {
      const img = new Image();
      img.src = "art/" + kind + "-" + size + ".webp";
    });
  });
}());
