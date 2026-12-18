
/* AUDIO PILL controller v2 */
(function(){
  var pill = document.querySelector('.audio-pill');
  if (!pill) return;
  var a = pill.querySelector('.ap-audio');
  var b = pill.querySelector('.ap-play');
  var pi = pill.querySelector('.ap-icon-play');
  var ps = pill.querySelector('.ap-icon-pause');
  var tr = pill.querySelector('.ap-track');
  var fi = pill.querySelector('.ap-fill');
  var th = pill.querySelector('.ap-thumb');
  var cu = pill.querySelector('.ap-current');
  var du = pill.querySelector('.ap-duration');
  var rateBtn = pill.querySelector('.ap-rate');
  var closeBtn = pill.querySelector('.ap-close');
  var skipBackBtn = pill.querySelector('.ap-skip-back');
  var skipFwdBtn  = pill.querySelector('.ap-skip-fwd');
  var karaokeBtn  = pill.querySelector('.ap-karaoke');
  var hint        = pill.querySelector('.ap-resume-hint');
  var STORAGE_KEY = pill.getAttribute('data-storage-key') || 'default';
  var POS_KEY = 'audio-pill:pos:' + STORAGE_KEY;
  var KARAOKE_KEY = 'audio-pill:karaoke';
  var RATES = [1, 1.25, 1.5, 0.8];
  var rateIdx = 0, lastSaveAt = 0;
  function fmt(t){ if(!isFinite(t)) return '0:00'; var m=Math.floor(t/60), s=Math.floor(t%60); return m+':'+(s<10?'0':'')+s; }
  function expand(){ pill.setAttribute('data-state','expanded'); }
  function collapse(){ pill.setAttribute('data-state','collapsed'); }
  function setPlayIcon(playing){
    if (playing) { pi.style.display='none'; ps.style.display=''; b.setAttribute('aria-label','Pausar'); }
    else         { pi.style.display=''; ps.style.display='none'; b.setAttribute('aria-label','Reproducir'); }
  }
  function safePlay(){
    var p = a.play();
    if (p && typeof p.catch === 'function') p.catch(function(){});
  }
  function savePos(){
    if (!a.duration || !isFinite(a.duration)) return;
    var t = a.currentTime;
    if (t > a.duration - 8) { try { localStorage.removeItem(POS_KEY); } catch(e){} return; }
    if (t < 3) return;
    try { localStorage.setItem(POS_KEY, String(Math.floor(t))); } catch(e){}
  }
  function loadPos(){
    try { var v = localStorage.getItem(POS_KEY); var t = parseFloat(v); return isFinite(t) && t > 0 ? t : 0; }
    catch(e){ return 0; }
  }
  function showResumeHint(s){
    if (!hint) return;
    hint.textContent = '↻ ' + fmt(s);
    hint.classList.add('show');
    setTimeout(function(){ hint.classList.remove('show'); }, 2200);
  }
  // Los tiempos mostrados (elapsed y total) se escalan por playbackRate:
  // a 1.5× un cap de 29:32 aparece como 19:41 y el elapsed avanza en
  // segundos de escucha real; así cuadran con el reloj del oyente.
  function updateTimes(){
    var r = a.playbackRate || 1;
    if (isFinite(a.duration)) {
      pill.setAttribute('data-duration', fmt(a.duration / r));
      if (du) du.textContent = fmt(a.duration / r);
    }
    cu.textContent = fmt(a.currentTime / r);
  }
  a.addEventListener('loadedmetadata', function(){
    updateTimes();
    var saved = loadPos();
    if (saved > 0 && saved < a.duration - 8) {
      a.currentTime = saved;
      showResumeHint(saved);
    }
  });
  a.addEventListener('timeupdate', function(){
    var pct = a.duration ? (a.currentTime/a.duration)*100 : 0;
    fi.style.width = pct+'%'; th.style.left = pct+'%';
    cu.textContent = fmt(a.currentTime / (a.playbackRate || 1));
    tr.setAttribute('aria-valuenow', Math.round(pct));
    if (!a.paused) {
      var now = (typeof performance !== 'undefined' && performance.now) ? performance.now() : 0;
      if (now - lastSaveAt > 3000) { savePos(); lastSaveAt = now; }
    }
  });
  a.addEventListener('ratechange', updateTimes);
  a.addEventListener('pause', function(){ savePos(); });
  window.addEventListener('beforeunload', savePos);
  document.addEventListener('visibilitychange', function(){ if (document.hidden) savePos(); });
  a.addEventListener('play',  function(){ pill.classList.add('playing'); setPlayIcon(true); expand(); });
  a.addEventListener('pause', function(){ pill.classList.remove('playing'); setPlayIcon(false); });
  a.addEventListener('ended', function(){ pill.classList.remove('playing'); setPlayIcon(false); try { localStorage.removeItem(POS_KEY); } catch(e){} });
  b.addEventListener('click', function(e){ e.stopPropagation(); if (a.paused) safePlay(); else a.pause(); });
  closeBtn.addEventListener('click', function(e){ e.stopPropagation(); a.pause(); collapse(); });
  rateBtn.addEventListener('click', function(e){
    e.stopPropagation();
    rateIdx = (rateIdx+1) % RATES.length;
    var r = RATES[rateIdx];
    a.playbackRate = r;
    rateBtn.textContent = (r % 1 === 0 ? r.toFixed(0) : r) + '×';
    rateBtn.classList.toggle('active', r !== 1);
    rateBtn.setAttribute('aria-label', 'Velocidad: ' + rateBtn.textContent + '. Tocar para cambiar.');
  });
  function skip(secs){ if (!a.duration) return; a.currentTime = Math.max(0, Math.min(a.duration, a.currentTime + secs)); }
  if (skipBackBtn) skipBackBtn.addEventListener('click', function(e){ e.stopPropagation(); skip(-15); });
  if (skipFwdBtn)  skipFwdBtn.addEventListener('click',  function(e){ e.stopPropagation(); skip(+15); });
  function applyKaraokePref(){
    var off = false;
    try { off = localStorage.getItem(KARAOKE_KEY) === 'off'; } catch(e){}
    document.body.classList.toggle('karaoke-off', off);
    if (karaokeBtn) {
      karaokeBtn.classList.toggle('active', !off);
      karaokeBtn.setAttribute('aria-pressed', String(!off));
      karaokeBtn.setAttribute('aria-label', off ? 'Activar resaltado palabra por palabra' : 'Desactivar resaltado palabra por palabra');
    }
  }
  applyKaraokePref();
  if (karaokeBtn) karaokeBtn.addEventListener('click', function(e){
    e.stopPropagation();
    var current = document.body.classList.contains('karaoke-off');
    try { localStorage.setItem(KARAOKE_KEY, current ? 'on' : 'off'); } catch(e){}
    applyKaraokePref();
  });
  (function(){
    var dragging = false, wasPlaying = false;
    function seekAt(clientX){
      if (!a.duration) return;
      var r = tr.getBoundingClientRect();
      var pct = Math.max(0, Math.min(1, (clientX - r.left) / r.width));
      a.currentTime = pct * a.duration;
    }
    function onDown(e){
      if (!a.duration) return;
      dragging = true;
      wasPlaying = !a.paused;
      if (wasPlaying) a.pause();
      tr.classList.add('dragging');
      var x = (e.touches && e.touches[0]) ? e.touches[0].clientX : e.clientX;
      seekAt(x);
      e.preventDefault();
    }
    function onMove(e){
      if (!dragging) return;
      var x = (e.touches && e.touches[0]) ? e.touches[0].clientX : e.clientX;
      seekAt(x);
      e.preventDefault();
    }
    function onUp(){
      if (!dragging) return;
      dragging = false;
      tr.classList.remove('dragging');
      if (wasPlaying) { var p = a.play(); if (p && typeof p.catch === 'function') p.catch(function(){}); }
    }
    tr.addEventListener('mousedown', onDown);
    tr.addEventListener('touchstart', onDown, { passive: false });
    window.addEventListener('mousemove', onMove);
    window.addEventListener('touchmove', onMove, { passive: false });
    window.addEventListener('mouseup', onUp);
    window.addEventListener('touchend', onUp);
    window.addEventListener('touchcancel', onUp);
  })();
  tr.addEventListener('keydown', function(e){
    if (!a.duration) return;
    if      (e.key==='ArrowRight'){ a.currentTime = Math.min(a.duration, a.currentTime+5); e.preventDefault(); }
    else if (e.key==='ArrowLeft') { a.currentTime = Math.max(0, a.currentTime-5);          e.preventDefault(); }
  });
  document.addEventListener('keydown', function(e){
    if (e.target && /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) return;
    if (e.target && e.target.isContentEditable) return;
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    var k = e.key.toLowerCase();
    if (k === ' ' && !(/^(BUTTON|A)$/.test(e.target.tagName))) {
      if (!pill.contains(document.activeElement)) return;
      e.preventDefault();
      if (a.paused) safePlay(); else a.pause();
    } else if (k === 'j') { skip(-15); e.preventDefault(); }
      else if (k === 'l') { skip(+15); e.preventDefault(); }
      else if (k === 'k' && karaokeBtn) { karaokeBtn.click(); e.preventDefault(); }
      else if (e.key === 'Escape' && pill.getAttribute('data-state') === 'expanded') { a.pause(); collapse(); }
  });
})();
