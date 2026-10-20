import assert from "node:assert/strict";
import test from "node:test";
import { generatedImageKey, pickBestResultImages, type ImageCandidate } from "./image-selection.js";

const thumbnail = "https://cdn.example/rc_gen_image/abc123.jpeg~tplv-cthumb_lwm3.png?signature=thumb";
const original = "https://cdn.example/rc_gen_image/abc123.jpeg~tplv-cgen_wm0.png?signature=full";

test("generatedImageKey identifies all variants of one generated image", () => {
  assert.equal(generatedImageKey(thumbnail), "abc123");
  assert.equal(generatedImageKey(original), "abc123");
});

test("pickBestResultImages keeps only the highest-resolution variant", () => {
  const images: ImageCandidate[] = [
    { src: thumbnail, w: 384, h: 384, order: 0 },
    { src: original, w: 2048, h: 2048, order: 1 },
  ];

  assert.deepEqual(pickBestResultImages(images), [
    { src: original, w: 2048, h: 2048, order: 0 },
  ]);
});

test("pickBestResultImages preserves first-seen order across multiple results", () => {
  const images: ImageCandidate[] = [
    { src: "https://cdn.example/rc_gen_image/first.jpeg~thumb", w: 384, h: 384, order: 0 },
    { src: "https://cdn.example/rc_gen_image/second.jpeg~thumb", w: 384, h: 384, order: 1 },
    { src: "https://cdn.example/rc_gen_image/second.jpeg~full", w: 2048, h: 2048, order: 2 },
    { src: "https://cdn.example/rc_gen_image/first.jpeg~full", w: 2048, h: 2048, order: 3 },
  ];

  assert.deepEqual(
    pickBestResultImages(images).map((image) => [generatedImageKey(image.src), image.w]),
    [
      ["first", 2048],
      ["second", 2048],
    ],
  );
});
