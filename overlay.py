"""
=============================================================================
PROYECTO: ScrappingTiktok
ARCHIVO: overlay.py
DESCRIPCIÓN:
    Overlay visual para el operador, encapsulado en SHADOW DOM (mode='closed').

    Componentes inyectados (tipo "Angular Material"):
      - Badge:   contador flotante pequeño, arriba a la derecha (para esperas
                 cortas como scrolls y retención de videos).
      - Toast:   notificación inferior con barra de progreso (para esperas
                 largas como calentamiento, recargas y limpiezas de memoria).

    Seguridad:
      - Solo AÑADE nodos nuevos al <body>; NUNCA modifica el DOM original
        de TikTok (evita romper el React de la página).
      - Shadow DOM 'closed': el JS de TikTok no puede ver el interior del
        overlay ni hay colisiones de CSS.
      - pointer-events: none: el overlay nunca intercepta clicks/scroll.
      - No sale a la red: no altera el fingerprint de detección antibot.

    Se re-inyecta automáticamente en CADA navegación/recarga gracias a
    'add_init_script' (la página se recarga seguido por higiene de RAM).
=============================================================================
"""

import config

# El JS se inyecta como init-script: se ejecuta en cada frame principal y
# recrea los componentes tras cada recarga. Las funciones se exponen en
# window.__overlay* para ser invocadas desde Python con 'pagina.evaluate'.
JS_OVERLAY = r"""
(() => {
  if (window.top !== window) return;
  if (window.__overlayListo) return;
  window.__overlayListo = true;

  const RAICES = {};
  let temporizadorContador = null;

  const CSS =
    '.badge{position:fixed;top:16px;right:16px;z-index:2147483647;' +
    'display:flex;align-items:center;gap:8px;padding:8px 14px;border-radius:999px;' +
    'background:rgba(18,18,24,.92);color:#fff;border:1px solid rgba(255,255,255,.18);' +
    'box-shadow:0 6px 20px rgba(0,0,0,.45);pointer-events:none;user-select:none;' +
    'font-family:Roboto,"Segoe UI",system-ui,sans-serif;font-size:13px;font-weight:500;' +
    'letter-spacing:.2px;opacity:0;transform:translateY(-8px);' +
    'transition:opacity .25s ease,transform .25s ease;backdrop-filter:blur(6px);}' +
    '.badge.visible{opacity:1;transform:translateY(0);}' +
    '.badge .punto{width:9px;height:9px;border-radius:50%;background:#00F2FE;' +
    'box-shadow:0 0 8px #00F2FE;animation:latido 1.2s ease-in-out infinite;flex:none;}' +
    '.badge .num{font-variant-numeric:tabular-nums;color:#00F2FE;font-weight:700;margin-left:2px;}' +
    '@keyframes latido{0%,100%{opacity:1;transform:scale(1)}50%{opacity:.45;transform:scale(.8)}}' +
    '.toast{position:fixed;left:50%;bottom:28px;transform:translateX(-50%) translateY(20px);' +
    'z-index:2147483647;min-width:320px;max-width:520px;border-radius:14px;' +
    'background:rgba(24,24,32,.96);color:#fff;padding:14px 16px;' +
    'box-shadow:0 12px 40px rgba(0,0,0,.55);border:1px solid rgba(255,255,255,.12);' +
    'font-family:Roboto,"Segoe UI",system-ui,sans-serif;opacity:0;pointer-events:none;' +
    'user-select:none;transition:opacity .3s ease,transform .3s ease;backdrop-filter:blur(8px);}' +
    '.toast.visible{opacity:1;transform:translateX(-50%) translateY(0);}' +
    '.toast .t-titulo{font-size:14px;font-weight:600;display:flex;align-items:center;gap:8px;}' +
    '.toast .t-sub{font-size:12.5px;color:rgba(255,255,255,.75);line-height:1.4;margin-top:4px;}' +
    '.toast .t-barra{height:3px;border-radius:2px;margin-top:12px;background:rgba(255,255,255,.15);overflow:hidden;}' +
    '.toast .t-barra>div{height:100%;width:100%;transform-origin:left;background:#00F2FE;}' +
    '.tipo-ok .t-barra>div{background:#34d399;}.tipo-alerta .t-barra>div{background:#fbbf24;}' +
    '.tipo-error .t-barra>div{background:#f87171;}' +
    '@keyframes progreso{from{transform:scaleX(1)}to{transform:scaleX(0)}}';

  function raiz(nombre) {
    if (RAICES[nombre]) return RAICES[nombre];
    const cont = document.createElement('div');
    cont.id = '__scrap_' + nombre;
    cont.style.cssText =
      'all:initial;position:fixed;top:0;left:0;width:0;height:0;z-index:2147483647;';
    const shadow = cont.attachShadow({ mode: 'closed' });
    const style = document.createElement('style');
    style.textContent = CSS;
    shadow.appendChild(style);
    document.body.appendChild(cont);
    RAICES[nombre] = shadow;
    return shadow;
  }

  function badgeDOM() {
    const s = raiz('badge');
    if (!s.querySelector('#badge')) {
      const b = document.createElement('div');
      b.id = 'badge';
      b.className = 'badge';
      const punto = document.createElement('span');
      punto.className = 'punto';
      const texto = document.createElement('span');
      texto.id = 'badgeTexto';
      const num = document.createElement('span');
      num.id = 'badgeNum';
      num.className = 'num';
      b.appendChild(punto);
      b.appendChild(texto);
      b.appendChild(num);
      s.appendChild(b);
    }
    return s;
  }

  window.__overlayContador = function (mensaje, segundos) {
    const s = badgeDOM();
    if (temporizadorContador) { clearInterval(temporizadorContador); temporizadorContador = null; }
    let restante = Math.max(0, Math.floor(segundos));
    s.querySelector('#badgeTexto').textContent = mensaje;
    s.querySelector('#badgeNum').textContent = restante + 's';
    s.querySelector('#badge').classList.add('visible');
    temporizadorContador = setInterval(() => {
      restante -= 1;
      if (restante <= 0) {
        clearInterval(temporizadorContador);
        temporizadorContador = null;
        s.querySelector('#badgeNum').textContent = '\u2713';
        s.querySelector('#badge').classList.remove('visible');
      } else {
        s.querySelector('#badgeNum').textContent = restante + 's';
      }
    }, 1000);
  };

  window.__overlayBadge = function (texto) {
    const s = badgeDOM();
    s.querySelector('#badgeTexto').textContent = texto;
    s.querySelector('#badgeNum').textContent = '';
    s.querySelector('#badge').classList.add('visible');
  };

  window.__overlayOcultarBadge = function () {
    const s = badgeDOM();
    s.querySelector('#badge').classList.remove('visible');
    if (temporizadorContador) { clearInterval(temporizadorContador); temporizadorContador = null; }
  };

  const ICONOS = { info: '\u2139\ufe0f', ok: '\u2705', alerta: '\u23f3', error: '\u26a0\ufe0f' };

  window.__overlayToast = function (titulo, subtitulo, tipo, duracion) {
    const s = raiz('toast');
    if (!s.querySelector('#toast')) {
      const t = document.createElement('div');
      t.id = 'toast';
      t.className = 'toast';
      t.innerHTML =
        '<div class="t-titulo"><span class="t-ico"></span><span class="t-txt"></span></div>' +
        '<div class="t-sub"></div><div class="t-barra"><div></div></div>';
      s.appendChild(t);
    }
    const t = s.querySelector('#toast');
    t.className = 'toast visible tipo-' + (tipo || 'info');
    s.querySelector('.t-ico').textContent = ICONOS[tipo] || ICONOS.info;
    s.querySelector('.t-txt').textContent = titulo;
    const sub = s.querySelector('.t-sub');
    sub.textContent = subtitulo || '';
    sub.style.display = subtitulo ? 'block' : 'none';
    const barra = s.querySelector('.t-barra>div');
    barra.style.animationName = 'progreso';
    barra.style.animationDuration = (duracion || 5) + 's';
    barra.style.animationTimingFunction = 'linear';
    barra.style.animationFillMode = 'forwards';
    if (window.__toastTemporizador) clearTimeout(window.__toastTemporizador);
    window.__toastTemporizador = setTimeout(function () {
      t.classList.remove('visible');
    }, (duracion || 5) * 1000);
  };

  window.__overlayOcultarToast = function () {
    const s = raiz('toast');
    const t = s.querySelector('#toast');
    if (t) t.classList.remove('visible');
    if (window.__toastTemporizador) { clearTimeout(window.__toastTemporizador); window.__toastTemporizador = null; }
  };
})();
"""


def instalar_overlay(contexto):
    """Registra el init-script en el contexto de Playwright.
    Se re-ejecuta en cada navegación/recarga automáticamente.
    """
    if not config.OVERLAY_ACTIVO:
        return
    try:
        contexto.add_init_script(JS_OVERLAY)
    except Exception:
        pass


def contador_badge(pagina, mensaje, segundos):
    """Badge flotante con cuenta regresiva automática (el JS la maneja sola)."""
    if not config.OVERLAY_ACTIVO:
        return
    try:
        pagina.evaluate(
            "(a) => window.__overlayContador(a[0], a[1])",
            [mensaje, int(segundos)],
        )
    except Exception:
        pass


def actualizar_badge(pagina, texto):
    """Badge estático sin cuenta regresiva."""
    if not config.OVERLAY_ACTIVO:
        return
    try:
        pagina.evaluate("(t) => window.__overlayBadge(t)", texto)
    except Exception:
        pass


def ocultar_badge(pagina):
    if not config.OVERLAY_ACTIVO:
        return
    try:
        pagina.evaluate("() => window.__overlayOcultarBadge()")
    except Exception:
        pass


def mostrar_toast(
    pagina,
    titulo,
    subtitulo="",
    tipo="info",
    duracion=None,
):
    """Toast inferior con barra de progreso. Se oculta solo tras 'duracion' s."""
    if not config.OVERLAY_ACTIVO:
        return
    if duracion is None:
        duracion = config.OVERLAY_DURACION_TOAST
    try:
        pagina.evaluate(
            "(a) => window.__overlayToast(a[0], a[1], a[2], a[3])",
            [titulo, subtitulo, tipo, duracion],
        )
    except Exception:
        pass


def ocultar_toast(pagina):
    if not config.OVERLAY_ACTIVO:
        return
    try:
        pagina.evaluate("() => window.__overlayOcultarToast()")
    except Exception:
        pass
