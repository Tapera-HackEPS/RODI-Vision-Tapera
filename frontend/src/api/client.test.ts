import { ApiError, api } from "./client";

afterEach(() => vi.restoreAllMocks());

test("uploadTread posts files and orientation as multipart", async () => {
  const f = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify({ status: "ok" })));
  await api.uploadTread("i1", "FL", [new File(["x"], "t.jpg")], { orientation: "inner_left" });
  const [url, init] = f.mock.calls[0];
  expect(url).toBe("/api/inspections/i1/tyres/FL/tread");
  const body = init!.body as FormData;
  expect(body.getAll("files")).toHaveLength(1);
  expect(body.get("orientation")).toBe("inner_left");
});

test("errors carry the Spanish detail", async () => {
  vi.spyOn(globalThis, "fetch").mockResolvedValue(
    new Response(JSON.stringify({ detail: "No se reconoce la medida" }), { status: 422 }));
  await expect(api.putTyre("i1", "FL", { size_text: "x" })).rejects.toEqual(new ApiError(422, "No se reconoce la medida"));
});

test("validation error lists become a readable message", async () => {
  vi.spyOn(globalThis, "fetch").mockResolvedValue(
    new Response(JSON.stringify({ detail: [{ msg: "Value error, zona desconocida" }] }), { status: 422 }));
  await expect(api.addDamage("i1", { zone: "x", type: "dent" })).rejects.toThrow("zona desconocida");
});

test("pydantic messages are translated to Spanish", async () => {
  vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify(
    { detail: [{ type: "less_than_equal", msg: "Input should be less than or equal to 20", loc: ["body", "km"] }] }), { status: 422 }));
  await expect(api.patchInspection("i1", { km: 5 })).rejects.toThrow("El valor es demasiado alto");
});

test("a request that never answers times out with a Spanish message", async () => {
  vi.useFakeTimers();
  vi.spyOn(globalThis, "fetch").mockImplementation((_u, init) => new Promise((_res, rej) => {
    init!.signal!.addEventListener("abort", () => rej(new DOMException("aborted", "AbortError")));
  }));
  const p = api.getInspection("i1");
  const check = expect(p).rejects.toThrow("La conexión ha tardado demasiado");
  await vi.advanceTimersByTimeAsync(91_000);
  await check;
  vi.useRealTimers();
});
