import { resolveView } from "./resolveView";

test.each([
  ["?view=dashboard", null, { coarse: true, minScreen: 390 }, "dashboard"],
  ["?view=mobile", "dashboard", { coarse: false, minScreen: 1080 }, "mobile"],
  ["", "mobile", { coarse: false, minScreen: 1080 }, "mobile"],
  ["", null, { uaMobile: true, coarse: true, minScreen: 390 }, "mobile"],
  ["", null, { coarse: false, minScreen: 1080 }, "dashboard"],
  ["", null, { coarse: true, minScreen: 900 }, "dashboard"],
  ["", null, { coarse: true, minScreen: 390 }, "mobile"],
  ["?view=bogus", "nonsense", { coarse: false, minScreen: 1080 }, "dashboard"],
] as const)("resolveView %s %s", (s, st, env, want) => {
  expect(resolveView(s, st, env)).toBe(want);
});
