import { Link } from "react-router-dom";

/** In-app guide for the receptionist (replaces a printed sheet). */
export function Guide() {
  return (
    <main className="screen guide-page">
      <h1>Guía de recepción</h1>
      <p className="muted">Una recepción completa son 4 neumáticos, los daños y el informe: menos de 3 minutos.</p>

      <section>
        <h2>Antes de empezar</h2>
        <ul>
          <li>Ten a mano una moneda de 1 € (o la tarjeta RODI impresa) para medir el dibujo. Si no, puedes escribir las medidas de la galga.</li>
          <li>Escribe la matrícula y pulsa <b>Empezar recepción</b>. Todo se guarda al momento: si se cierra la página, la recepción aparece en «Seguir con una recepción abierta».</li>
          <li>En la pantalla del coche, el frontal está arriba. Cada rueda es un botón: FL delantera izquierda, FR delantera derecha, RL trasera izquierda, RR trasera derecha.</li>
        </ul>
      </section>

      <section>
        <h2>1. Neumáticos: flanco</h2>
        <ol>
          <li>Gira la rueda hasta ver la medida (ej. <b>205/55 R16 91V</b>) y la fecha DOT (4 cifras, ej. <b>3423</b> = semana 34 de 2023).</li>
          <li>Pulsa <b>Cámara en directo</b> y pon la medida dentro del rectángulo, a un palmo; luego otra foto del DOT. Evita el sol directo.</li>
          <li>Si la app no lo lee, se abre un formulario: escribe la medida y el DOT y pulsa <b>Guardar</b>.</li>
        </ol>
      </section>

      <section>
        <h2>2. Neumáticos: dibujo</h2>
        <p>Elige arriba cómo medir: <b>Moneda 1 €</b> o <b>Tarjeta</b>. La app recuerda tu elección.</p>
        <h3>Con la moneda de 1 €</h3>
        <ol>
          <li>Mete la moneda de pie en un surco, hasta que toque el fondo (no encima de un testigo de desgaste) y pegada a la pared del surco más cercana al móvil.</li>
          <li>Pon el móvil <b>a la altura del dibujo</b>, mirando en horizontal: si la foto se hace desde arriba, se ve la moneda por dentro del surco y mide de menos. Apoya el móvil en algo si hace falta.</li>
          <li>Haz la foto de frente a la cara de la moneda, a un palmo, y toca la moneda en la pantalla para enfocarla. La moneda tiene que verse redonda, no ovalada ni de canto.</li>
          <li>Haz una foto por zona con su botón: <b>interior</b>, <b>centro</b> y <b>exterior</b>. Cada zona muestra su medida.</li>
        </ol>
        <h3>Con la tarjeta RODI</h3>
        <ol>
          <li>Apoya la tarjeta impresa de canto contra el dibujo, cruzando toda la banda de rodadura.</li>
          <li>Ponte delante de la rueda, con el móvil a la altura del dibujo, a unos 40 cm, con zoom 2×. Se tienen que ver los 4 cuadros negros.</li>
          <li>Haz de 1 a 3 fotos. Verás la profundidad en interior, centro y exterior y el semáforo.</li>
        </ol>
        <ol start={4}>
          <li>Si hay que repetir, lee el motivo (movida, inclinada, moneda o tarjeta que no se ve…) y pulsa <b>Repetir foto</b>. Si no sale, pulsa <b>Introducir a mano</b> y escribe la galga (vale la coma: 2,6).</li>
        </ol>
        <table className="legend">
          <tbody>
            <tr><td><span className="light ILLEGAL">Ilegal</span></td><td>menos de 1,6 mm</td></tr>
            <tr><td><span className="light REPLACE">Sustituir</span></td><td>de 1,6 a 3 mm</td></tr>
            <tr><td><span className="light PLAN">Planificar</span></td><td>de 3 a 4 mm, o alguna zona sin medir</td></tr>
            <tr><td><span className="light OK">Correcto</span></td><td>4 mm o más</td></tr>
          </tbody>
        </table>
      </section>

      <section>
        <h2>3. Daños de carrocería</h2>
        <ol>
          <li>Pulsa <b>Grabar vuelta 360°</b> y graba el coche entero dando una vuelta despacio, a unos 2 metros, sin cortar (o <b>Subir vídeo</b> si ya lo tienes).</li>
          <li>Salen los fotogramas del vídeo. Toca uno donde veas un daño, toca el daño en la foto y elige la zona. Queda guardado con la foto y el minuto del vídeo.</li>
          <li>Sin vídeo: toca en el dibujo la zona del daño, o elígela en la lista.</li>
          <li>Elige el tipo (rayada, abolladura, picotazo…) y la gravedad. Si quieres, escribe dónde exactamente y añade una foto.</li>
          <li>Los daños «pendientes de verificar» se revisan con el cliente: pulsa <b>Confirmar</b> o <b>Borrar</b>.</li>
        </ol>
      </section>

      <section>
        <h2>4. Informe para el cliente</h2>
        <ol>
          <li>Pulsa <b>Ver informe</b>. Puedes añadir modelo, color, kilómetros y cliente (opcional).</li>
          <li><b>Compartir</b> envía el enlace (WhatsApp, correo…). El cliente lo abre sin contraseña.</li>
          <li><b>Hoja de taller</b> es la versión corta para el mecánico. Al acabar, pulsa <b>Terminar recepción</b>.</li>
        </ol>
      </section>

      <section>
        <h2>Panel del taller (PC)</h2>
        <p>En un ordenador la app abre el panel: recepciones de hoy, neumáticos a sustituir o planificar, y dónde aparecen los daños. Se actualiza solo cada 10 segundos. El botón de arriba cambia entre panel y modo recepción.</p>
      </section>

      <div className="actionbar"><Link className="btn primary" to="/m">Empezar una recepción</Link></div>
    </main>
  );
}
