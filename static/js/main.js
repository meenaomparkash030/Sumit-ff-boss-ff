function copyUpi(ev) {
  const el = document.getElementById("upi-id");
  if (!el) return;
  const text = el.textContent.trim();
  const btn = ev && ev.currentTarget ? ev.currentTarget : (ev && ev.target) || null;
  const oldText = btn ? btn.textContent : null;

  const done = () => {
    if (btn) {
      btn.textContent = "Copied!";
      setTimeout(() => { btn.textContent = oldText; }, 1500);
    }
  };

  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(done).catch(() => {
      fallbackCopy(el);
      done();
    });
  } else {
    fallbackCopy(el);
    done();
  }
}

function fallbackCopy(el) {
  const range = document.createRange();
  range.selectNodeContents(el);
  const sel = window.getSelection();
  sel.removeAllRanges();
  sel.addRange(range);
  try { document.execCommand("copy"); } catch (_) {}
}
