import { ApiError, api } from "./client";

afterEach(() => vi.restoreAllMocks());

test("uploadTread posts files and orientation as multipart", async () => {
  const f = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify({ status: "ok" })));
  await api.uploadTread("i1", "FL", [new File(["x"], "t.jpg")], "inner_left");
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
