# rosadeorobakery.com (sitio estático)

Copia estática del sitio de Rosa De Oro Bakery, generada a partir del WordPress/Elementor
original. Se publica tal cual con GitHub Pages (sin build; `.nojekyll` desactiva Jekyll).

## Estructura

- `index.html`, `shop/`, `product/…`, `product-category/…`, `who-we-are/`, `contact-01/`,
  `privacy-policy/`: páginas, con las mismas URLs que el sitio original.
- `wp-content/`, `wp-includes/`: CSS, JS, fuentes e imágenes del tema original.
- `static/static.css`: oculta lo que dependía de WooCommerce (carrito, cuenta, wishlist,
  comparar, reseñas, precios en $0.00).
- `static/static.js`: el formulario de contacto abre el correo del visitante con el mensaje
  redactado hacia `info@rosadeorobakery.com` (no hay servidor).
- `tools/mirror.py`: script con el que se hizo la copia (solo sirve mientras el WordPress
  original siga en línea).

## Ver en local

    python3 -m http.server 4173

## Editar

Los textos se editan directamente en el HTML de cada página. La cabecera y el pie están
repetidos en cada archivo, así que un cambio ahí hay que aplicarlo en todos (buscar y reemplazar).
