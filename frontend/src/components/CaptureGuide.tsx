const STEPS = {
  sidewall: [
    "Gira la rueda hasta ver la medida (ej. 205/55 R16) y la fecha DOT.",
    "Encuadra solo ese trozo del flanco, a un palmo de distancia.",
    "Evita reflejos: si hay sol directo, haz sombra con el cuerpo.",
  ],
  tread: [
    "Apoya la tarjeta RODI de canto contra el dibujo, cruzando toda la banda.",
    "Ponte delante de la rueda, con el móvil a la altura del dibujo, a unos 40 cm.",
    "Usa el zoom 2× y que se vean los 4 cuadros negros. Puedes hacer hasta 3 fotos.",
  ],
  coin: [
    "Mete una moneda de 1 € de pie en el surco, hasta que toque el fondo.",
    "Ponte al lado de la rueda y haz la foto de frente a la moneda, a un palmo. Que se vea entera por encima del caucho.",
    "Una foto por zona: el surco interior, el del centro y el exterior.",
  ],
} as const;

export function CaptureGuide({ kind }: { kind: keyof typeof STEPS }) {
  return (
    <ol className="guide">
      {STEPS[kind].map((s) => <li key={s}>{s}</li>)}
    </ol>
  );
}
