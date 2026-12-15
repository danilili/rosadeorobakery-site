/* Versión estática: el formulario de contacto abre el correo del visitante
   con el mensaje ya redactado (no hay servidor que lo envíe). */
(function () {
  var TO = 'info@rosadeorobakery.com';

  document.addEventListener('DOMContentLoaded', function () {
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
