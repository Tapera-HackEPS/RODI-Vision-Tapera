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
          <li>Ten a mano la tarjeta RODI para medir el dibujo. Si no la tienes, puedes escribir las medidas de la galga.</li>
          <li>Escribe la matrícula y pulsa <b>Empezar recepción</b>. Todo se guarda al momento: si se cierra la página, la recepción aparece en «Seguir con una recepción abierta».</li>
          <li>En la pantalla del coche, el frontal está arriba. Cada rueda es un botón: FL delantera izquierda, FR delantera derecha, RL trasera izquierda, RR trasera derecha.</li>
        </ul>
      </section>

      <section>
        <h2>1. Neumáticos: flanco</h2>
        <ol>
          <li>Gira la rueda hasta ver la medida (ej. <b>205/55 R16 91V</b>) y la fecha DOT (4 cifras, ej. <b>3423</b> = semana 34 de 2023).</li>
          <li>Pulsa <b>Foto del flanco</b> y encuadra solo ese trozo, a un palmo. Evita el sol directo.</li>
          <li>Si la app no lo lee, se abre un formulario: escribe la medida y el DOT y pulsa <b>Guardar</b>.</li>
        </ol>
      </section>

      <section>
        <h2>2. Neumáticos: dibujo</h2>
        <ol>
          <li>Apoya la tarjeta RODI de canto contra el dibujo, cruzando toda la banda de rodadura.</li>
          <li>Ponte delante de la rueda, con el móvil a la altura del dibujo, a unos 40 cm, con zoom 2×. Se tienen que ver los 4 cuadros negros.</li>
          <li>Haz de 1 a 3 fotos. Verás la profundidad en interior, centro y exterior y el semáforo.</li>
          <li>Si sale <b>Hay que repetir la foto</b>, lee el motivo (movida, inclinada, tarjeta cortada…) y pulsa <b>Repetir foto</b>. Si no sale, pulsa <b>Introducir a mano</b> y escribe la galga (vale la coma: 2,6).</li>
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
          <li>Da la vuelta al coche. Toca en el dibujo la zona del daño, o elígela en la lista.</li>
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
