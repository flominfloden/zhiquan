/* ============================================================
   RINGFALL 官网交互（原生 JS，无依赖）
   1. 入场动画（IntersectionObserver，尊重减少动效偏好）
   2. 订阅表单校验与提交状态
   3. 页脚年份自动更新
   ============================================================ */
(function () {
  'use strict';

  var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* ---------- 1. 入场动画 ---------- */
  var revealItems = document.querySelectorAll('.reveal');
  if (!reduceMotion && 'IntersectionObserver' in window) {
    var io = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add('is-in');
            io.unobserve(entry.target);
          }
        });
      },
      { rootMargin: '0px 0px -12% 0px', threshold: 0.08 }
    );
    revealItems.forEach(function (el, i) {
      el.style.transitionDelay = Math.min(i % 4, 3) * 70 + 'ms';
      io.observe(el);
    });
  } else {
    revealItems.forEach(function (el) {
      el.classList.add('is-in');
    });
  }

  /* ---------- 2. 订阅表单 ---------- */
  var form = document.getElementById('subForm');
  if (form) {
    var input = form.querySelector('#email');
    var errEl = form.querySelector('#emailErr');
    var btn = form.querySelector('button[type="submit"]');
    var endpoint = form.getAttribute('data-endpoint') || '';
    var EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

    var setError = function (msg) {
      errEl.textContent = msg || '';
      input.setAttribute('aria-invalid', msg ? 'true' : 'false');
    };

    input.addEventListener('input', function () {
      if (errEl.textContent) setError('');
    });

    form.addEventListener('submit', function (event) {
      event.preventDefault();
      var value = input.value.trim();

      if (!value) {
        setError('请填写邮箱地址。');
        input.focus();
        return;
      }
      if (!EMAIL_RE.test(value)) {
        setError('邮箱格式看起来不对，检查一下 @ 后面。');
        input.focus();
        return;
      }

      setError('');
      btn.disabled = true;
      btn.textContent = '提交中';

      var done = function (ok) {
        btn.disabled = false;
        btn.textContent = '订阅';
        if (ok) {
          setError('');
          errEl.style.color = '';
          errEl.textContent = '已加入名单：' + value + '。下次开测会先通知你。';
          errEl.style.color = 'var(--bone)';
          form.reset();
        } else {
          errEl.style.color = '';
          setError('提交失败，稍后再试一次。');
        }
      };

      if (!endpoint) {
        // 尚未接后端：本地演示模式，保留用户看到完整反馈
        window.setTimeout(function () {
          done(true);
        }, 500);
        return;
      }

      fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({ email: value })
      })
        .then(function (res) {
          done(res.ok);
        })
        .catch(function () {
          done(false);
        });
    });
  }

  /* ---------- 3. 页脚年份 ---------- */
  var yearEl = document.getElementById('year');
  if (yearEl) yearEl.textContent = String(new Date().getFullYear());
})();
