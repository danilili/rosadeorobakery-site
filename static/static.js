/* Versión estática: el formulario de contacto abre el correo del visitante
   con el mensaje ya redactado (no hay servidor que lo envíe, así que no hay
   nada que un bot pueda llenar de spam).
   La dirección no aparece escrita en ningún archivo: se arma aquí por partes
   para que los recolectores de correos no la encuentren. */
(function () {
  var TO = ['info', ['rosadeorobakery', 'com'].join('.')].join(String.fromCharCode(64));

  document.addEventListener('DOMContentLoaded', function () {
    // direcciones visibles en la página: <span class="static-mail" data-u data-d>
    document.querySelectorAll('.static-mail').forEach(function (el) {
      var addr = el.getAttribute('data-u') + String.fromCharCode(64) + el.getAttribute('data-d');
      var a = document.createElement('a');
      a.href = 'mai' + 'lto:' + addr;
      a.textContent = addr;
      a.style.color = 'inherit';
      el.replaceWith(a);
    });

    var form = document.querySelector('form.wpcf7-form');
    if (!form) return;

    var f = function (name) { return form.querySelector('[name="' + name + '"]'); };
    var out = form.querySelector('.wpcf7-response-output');

    // "Request a quote" desde un producto llega con ?product=Nombre
    var product = new URLSearchParams(location.search).get('product');
    if (product && f('your-subject')) {
      f('your-subject').value = 'Quote request: ' + product;
    }

    form.addEventListener('submit', function (ev) {
      ev.preventDefault();
      var name = f('your-name').value.trim();
      var email = f('your-email').value.trim();
      var subject = f('your-subject').value.trim();
      var message = f('your-message').value.trim();

      if (!name || !email || !subject || !message || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
        show('Please fill in all fields with a valid email address.');
        return;
      }
      var body = message + '\n\n' + name + '\n' + email;
      location.href = 'mailto:' + TO +
        '?subject=' + encodeURIComponent(subject) +
        '&body=' + encodeURIComponent(body);
      show('Your email app should open with the message ready to send. ' +
           'If it does not, write to us at ' + TO + '.');
    });

    function show(text) {
      if (!out) return;
      out.textContent = text;
      out.removeAttribute('aria-hidden');
      out.classList.add('static-msg');
    }
  });
})();
