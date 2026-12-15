SCRIPT = """(function () {
  'use strict';
  var link = document.querySelector('a[data-paynow-save]');
  if (!link || /Android/i.test(navigator.userAgent) || !navigator.canShare || !window.fetch || !window.File) { return; }
  if (!window.matchMedia || !window.matchMedia('(pointer: coarse)').matches) { return; }
  var name = link.getAttribute('download') || 'paynow-qr.png';
  var file = null;
  fetch(link.href, {credentials: 'same-origin'}).then(function (response) {
    if (!response.ok) { throw new Error('bad status'); }
    return response.blob();
  }).then(function (blob) {
    var candidate = new File([blob], name, {type: 'image/png'});
    if (navigator.canShare({files: [candidate]})) { file = candidate; }
  }).catch(function () {});
  link.addEventListener('click', function (event) {
    if (!file) { return; }
    event.preventDefault();
    navigator.share({files: [file]}).catch(function (err) {
      if (err && err.name === 'AbortError') { return; }
      window.location.href = link.href;
    });
  });
})();
"""
