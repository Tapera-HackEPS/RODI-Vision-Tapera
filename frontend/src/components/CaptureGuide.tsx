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
    "Mete una moneda de 1 € de pie en el surco hasta el fondo, pegada a la pared del surco que tienes más cerca.",
    "Pon el móvil a la altura del dibujo (no desde arriba): que casi no se vea la parte de arriba de los tacos. Apóyalo en algo si hace falta.",
    "Foto de frente a la moneda, a un palmo, nítida (toca la moneda en la pantalla para enfocar). Una foto por zona.",
  ],
} as const;

export function CaptureGuide({ kind }: { kind: keyof typeof STEPS }) {
  return (
    <ol className="guide">
      {STEPS[kind].map((s) => <li key={s}>{s}</li>)}
    </ol>
  );
}
