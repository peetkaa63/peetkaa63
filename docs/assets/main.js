(() => {
  'use strict';
  document.documentElement.classList.add('js-ready');

  if (typeof window.print === 'function') {
    document.querySelectorAll('[data-print-profile]').forEach((button) => {
      button.hidden = false;
      button.addEventListener('click', () => window.print());
    });
  }

  // Some WebKit builds skip links in sequential keyboard navigation by default.
  document.querySelectorAll('a[href]:not([tabindex])').forEach((link) => {
    link.tabIndex = 0;
  });

  const menuButton = document.querySelector('.menu-toggle');
  const menu = document.querySelector('#mobile-nav');
  const mobile = window.matchMedia('(max-width: 960px)');

  const isPlainClick = (event) => event.button === 0 &&
    !event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey;
  const focusTarget = (target) => {
    if (!target) return;
    if (!target.matches('a, button, input, select, textarea, summary, [tabindex]')) {
      target.setAttribute('tabindex', '-1');
      target.addEventListener('blur', () => target.removeAttribute('tabindex'), { once: true });
    }
    target.focus({ preventScroll: true });
  };

  // Native fragment navigation scrolls; also move keyboard focus into the section.
  document.addEventListener('click', (event) => {
    const link = event.target.closest('a[href^="#"]');
    if (!link || !isPlainClick(event) || event.defaultPrevented) return;
    let target;
    try { target = document.getElementById(decodeURIComponent(link.hash.slice(1))); } catch { return; }
    if (!target) return;
    requestAnimationFrame(() => focusTarget(target));
  });

  if (menuButton && menu) {
    menuButton.hidden = false;
    menu.hidden = true;
    let lastNavigationFocus;

    const closeMenu = (restoreFocus = false) => {
      lastNavigationFocus = undefined;
      menu.hidden = true;
      menuButton.setAttribute('aria-expanded', 'false');
      menuButton.setAttribute('aria-label', 'Открыть меню');
      if (restoreFocus) menuButton.focus();
    };

    menuButton.addEventListener('click', () => {
      const isOpen = menuButton.getAttribute('aria-expanded') === 'true';
      menu.hidden = isOpen;
      menuButton.setAttribute('aria-expanded', String(!isOpen));
      menuButton.setAttribute('aria-label', isOpen ? 'Открыть меню' : 'Закрыть меню');
    });
    menu.addEventListener('click', (event) => {
      if (isPlainClick(event) && event.target.closest('a')) closeMenu();
    });
    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && !menu.hidden) closeMenu(true);
    });
    document.addEventListener('click', (event) => {
      if (!menu.hidden && !event.target.closest('.site-header')) closeMenu();
    });
    document.addEventListener('focusin', (event) => {
      lastNavigationFocus = event.target.closest('#mobile-nav a, .desktop-nav a, .menu-toggle');
      if (!menu.hidden && !event.target.closest('.site-header')) closeMenu();
    });
    mobile.addEventListener('change', () => {
      // CSS can blur a link before matchMedia's change event is dispatched.
      const active = document.activeElement === document.body
        ? (lastNavigationFocus || document.activeElement)
        : document.activeElement;
      const fromMobileMenu = menu.contains(active);
      const fromMenuButton = active === menuButton;
      const fromDesktopMenu = active.closest('.desktop-nav');
      closeMenu();
      if (!mobile.matches && fromMobileMenu) {
        const equivalent = [...document.querySelectorAll('.desktop-nav a')]
          .find((link) => link.href === active.href);
        (equivalent || document.querySelector('.header-contact') || document.querySelector('.brand')).focus();
      } else if (!mobile.matches && fromMenuButton) {
        document.querySelector('.brand')?.focus();
      } else if (mobile.matches && fromDesktopMenu) {
        menuButton.focus();
      }
    });
  }

  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const motionButton = document.querySelector('.motion-toggle');
  let manualReducedMotion = false;
  let unsavedMotion = false;
  try { manualReducedMotion = localStorage.getItem('portfolio-reduced-motion') === 'true'; } catch {}
  const reveals = document.querySelectorAll('.reveal');
  let observer;

  const showEverything = () => {
    observer?.disconnect();
    document.documentElement.classList.remove('motion-ready');
    reveals.forEach((element) => element.classList.add('is-visible'));
  };

  const prepareReveals = () => {
    if (reducedMotion.matches || manualReducedMotion || !('IntersectionObserver' in window)) {
      showEverything();
      return;
    }
    observer?.disconnect();
    observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add('is-visible');
        observer.unobserve(entry.target);
      });
    }, { threshold: 0.08, rootMargin: '0px 0px 32px 0px' });
    document.documentElement.classList.add('motion-ready');
    reveals.forEach((element) => observer.observe(element));
  };

  // Keep keyboard navigation visible even before a section enters the viewport.
  document.addEventListener('focusin', (event) => {
    event.target.closest('.reveal')?.classList.add('is-visible');
  });
  const applyMotionPreference = () => {
    document.documentElement.classList.toggle('reduce-motion', manualReducedMotion);
    if (motionButton) {
      motionButton.hidden = reducedMotion.matches;
      motionButton.setAttribute('aria-pressed', String(manualReducedMotion));
    }
    prepareReveals();
  };
  motionButton?.addEventListener('click', () => {
    manualReducedMotion = !manualReducedMotion;
    try {
      localStorage.setItem('portfolio-reduced-motion', String(manualReducedMotion));
      unsavedMotion = false;
    } catch { unsavedMotion = true; }
    applyMotionPreference();
  });
  applyMotionPreference();
  reducedMotion.addEventListener('change', applyMotionPreference);
  const restoreMotionPreference = () => {
    if (!unsavedMotion) {
      try { manualReducedMotion = localStorage.getItem('portfolio-reduced-motion') === 'true'; } catch {}
    }
    applyMotionPreference();
  };
  window.addEventListener('pageshow', restoreMotionPreference);
  window.addEventListener('storage', (event) => {
    if (event.key === 'portfolio-reduced-motion' || event.key === null) restoreMotionPreference();
  });

  const share = document.querySelector('.case-share');
  if (share) {
    const url = document.querySelector('link[rel="canonical"]').href + '#scenario';
    const native = share.querySelector('.button');
    const manual = share.querySelector('#share-url');
    const feedback = share.querySelector('[role="status"]');
    share.querySelector('[data-copy]').dataset.copy = url;
    manual.value = url;
    manual.hidden = Boolean(window.isSecureContext && navigator.clipboard?.writeText);
    if (navigator.share) {
      native.hidden = false;
      native.addEventListener('click', async () => {
        feedback.textContent = '';
        try {
          await navigator.share({ title: document.title, url });
        } catch (error) {
          if (error.name === 'AbortError') return;
          feedback.textContent = 'Не удалось поделиться. Скопируйте ссылку вручную.';
          manual.hidden = false;
          manual.focus();
          manual.select();
        }
      });
    }
  }

  if (window.isSecureContext && navigator.clipboard?.writeText) {
    const copyButtons = [...document.querySelectorAll('[data-copy]')];
    let copyPending = false;
    copyButtons.forEach((copyButton) => {
      const feedback = document.getElementById(copyButton.dataset.feedback);
      if (!feedback) return;
      copyButton.hidden = false;
      copyButton.addEventListener('click', async () => {
        // A pending OS write cannot be cancelled. Serialize writes across controls.
        if (copyPending || copyButton.getAttribute('aria-disabled') === 'true') return;
        copyPending = true;
        const disabledStates = copyButtons.map((button) => [button, button.getAttribute('aria-disabled')]);
        copyButtons.forEach((button) => button.setAttribute('aria-disabled', 'true'));
        copyButton.setAttribute('aria-busy', 'true');
        const label = copyButton.matches('.brief-copy') ? copyButton.textContent : null;
        if (label) copyButton.textContent = 'Копирование…';
        feedback.textContent = '';
        const copiedText = copyButton.dataset.copy;
        try {
          await navigator.clipboard.writeText(copiedText);
          feedback.textContent = copyButton.dataset.copy === copiedText
            ? copyButton.dataset.success
            : 'Сообщение изменилось. Скопируйте актуальный текст.';
        } catch {
          feedback.textContent = copyButton.dataset.error || (copiedText === '@rove63'
            ? 'Скопируйте имя вручную: @rove63'
            : 'Копирование недоступно. Используйте пункты выше как шаблон.');
          const fallback = document.getElementById(copyButton.dataset.copyFallback);
          if (fallback) fallback.hidden = false;
          fallback?.focus();
          fallback?.select();
        } finally {
          copyPending = false;
          disabledStates.forEach(([button, value]) => {
            if (value === null) button.removeAttribute('aria-disabled');
            else button.setAttribute('aria-disabled', value);
          });
          copyButton.removeAttribute('aria-busy');
          if (label) copyButton.textContent = label;
        }
      });
    });
  }

  const briefBuilder = document.querySelector('.brief-builder');
  const briefCopy = document.querySelector('.brief-copy');
  const briefMessage = document.getElementById('brief-message');
  const briefType = document.getElementById('brief-type');
  if (briefBuilder && briefCopy && briefMessage && briefType) {
    const fields = [...briefBuilder.querySelectorAll('[data-brief-label]')];
    const briefDetails = briefBuilder.closest('details');
    const emptyTemplate = briefCopy.dataset.copy;
    const briefProgress = document.getElementById('brief-progress');
    const feedback = document.getElementById(briefCopy.dataset.feedback);
    const goalHint = document.getElementById('brief-goal-hint');
    const briefSelect = briefBuilder.querySelector('.brief-select');
    const briefDownload = briefBuilder.querySelector('.brief-download');
    const exportStatus = briefBuilder.querySelector('.brief-export-status');
    const defaultHint = 'Опишите, для кого нужен сервис, что сейчас не работает и какой результат вы хотите получить.';
    const hints = {
      web: 'Какие страницы или кабинеты нужны? Кто будет пользоваться сервисом и какие действия выполнять?',
      bot: 'Опишите диалог: с чего начинается, что запрашивает бот и какой ответ или действие ожидается.',
      automation: 'Что вы делаете вручную сейчас? Назовите входные данные, желаемый результат и частоту операции.',
      landing: 'Какую услугу или продукт нужно представить? Что посетитель должен сделать после просмотра?',
      corporate: 'Какие направления компании, разделы сайта и способы обращения нужно показать?',
      max: 'Какой сценарий нужен в MAX? Укажите, есть ли доступ к платформе для проверки возможностей.',
      'mini-apps': 'Какие экраны и действия нужны внутри Telegram? Что должно остаться в боте?',
      api: 'Какие клиенты и данные должен обслуживать API? Какие роли и интеграции необходимы?',
      ai: 'Какую задачу должен решать ассистент? Какие материалы и правила проверки ответа нужны?',
      integrations: 'Какие системы нужно связать, какое событие передавать и что делать при ошибке?',
      mvp: 'Какую гипотезу проверяем? Назовите один ключевой пользовательский сценарий первой версии.',
      upgrade: 'Что нужно исправить или добавить? Опишите текущий и ожидаемый результат без секретов.',
    };
    const selectDraft = () => { briefMessage.focus(); briefMessage.select(); };
    briefSelect?.addEventListener('click', () => {
      selectDraft();
      if (exportStatus) exportStatus.textContent = 'Текст выделен. Скопируйте его средствами браузера.';
    });
    if (briefDownload && typeof Blob === 'function' && typeof URL.createObjectURL === 'function' && typeof URL.revokeObjectURL === 'function') {
      briefDownload.hidden = false;
      briefDownload.addEventListener('click', () => {
        let url;
        let link;
        try {
          url = URL.createObjectURL(new Blob([briefMessage.value], { type: 'text/plain;charset=utf-8' }));
          link = document.createElement('a');
          link.href = url;
          link.download = 'brief-petr-kabanov.txt';
          link.hidden = true;
          document.body.append(link);
          link.click();
          if (exportStatus) exportStatus.textContent = 'Файл подготовлен. Проверьте загрузки браузера.';
        } catch {
          selectDraft();
          if (exportStatus) exportStatus.textContent = 'Не удалось подготовить файл. Скопируйте выделенный текст.';
        } finally {
          link?.remove();
          if (url) window.setTimeout(() => URL.revokeObjectURL(url), 30000);
        }
      });
    }
    const example = document.getElementById('brief-example');
    const task = document.getElementById('brief-goal');
    const starters = {
      studmeet: 'Нужен Telegram Mini App для знакомств внутри сообщества 18+. Участник заполняет анкету и сам решает, с кем начать общение.',
      predlozhka: 'Нужен Telegram-бот для приёма предложений. Автор отправляет материал, редактор проверяет его и сообщает о решении.',
      learn: 'Нужен API для учебной платформы. Преподаватель создаёт курс, студент может только записаться. Права нужно проверять на сервере.',
      svodka: 'Хочу сравнивать прайсы Excel по артикулам и единицам измерения. Нужен отчёт с лучшей ценой по каждой позиции и списком несовпадений.',
      testops: 'Хочу запускать генерацию тестов в фоне. Инженер должен видеть статус и получить готовый результат или описание ошибки.',
      vexlo: 'Хочу собрать услуги в каталог. Клиент выбирает услугу и оставляет заявку без регистрации, а менеджер видит её в рабочей панели.',
      zadly: 'Нужен Telegram-бот для работы с учебными материалами. Студент загружает документ, задаёт вопросы и при необходимости просит консультацию.',
      support: 'Нужен бот поддержки. Клиент выбирает сервис и описывает проблему. Оператор отвечает в закрытой группе, а клиент получает ответ в личном чате.',
      chistivo: 'Хочу принимать заказы на уборку через Telegram. Клиент выбирает дату и параметры уборки, диспетчер назначает исполнителя, а тот сдаёт работу по чек-листу.',
      'tender-hunter': 'Нужен поиск закупок для команды. Хочу сохранять фильтры по цене и ключевым словам, открывать документы и отмечать подходящие закупки.',
      'studhub-editor': 'Нужна редакционная очередь для Telegram. Автор готовит пост, редактор согласует его и видит, вышла ли публикация в назначенное время.',
    };
    const starter = document.createElement('button');
    starter.type = 'button';
    starter.className = 'brief-starter';
    starter.hidden = true;
    goalHint?.after(starter);
    let inserted = '';
    const syncStarter = () => {
      if (!task || !example) return;
      if (task.value !== inserted) inserted = '';
      starter.hidden = !inserted && (task.value !== '' || !Object.hasOwn(starters, example.value));
      starter.textContent = inserted ? 'Отменить вставку' : 'Вставить пример задачи';
    };
    // Only follow the selected case while the inserted text is still untouched.
    example?.addEventListener('change', () => {
      if (!inserted || task.value !== inserted) return;
      inserted = Object.hasOwn(starters, example.value) ? starters[example.value] : '';
      task.value = inserted;
    });
    starter.addEventListener('click', () => {
      syncStarter();
      if (starter.hidden) return;
      inserted = inserted ? '' : starters[example.value];
      task.value = inserted;
      task.dispatchEvent(new Event('input', { bubbles: true }));
      task.focus();
      task.setSelectionRange(task.value.length, task.value.length);
    });
    const updateBrief = () => {
      syncStarter();
      const lines = fields.flatMap((field) => {
        let value;
        if (field instanceof HTMLFieldSetElement) {
          value = [...field.querySelectorAll('input:checked')].map((item) => item.value).join(', ');
        } else if (field instanceof HTMLSelectElement) {
          value = field.value ? field.selectedOptions[0].textContent : '';
        } else {
          value = field.value.trim();
        }
        return value ? [`${field.dataset.briefLabel}: ${value}`] : [];
      });
      const message = lines.length
        ? `Здравствуйте, Пётр! Хочу обсудить проект.\n\n${lines.join('\n')}`
        : emptyTemplate;
      if (briefProgress) briefProgress.textContent = lines.length
        ? `Заполнено полей: ${lines.length} из ${fields.length}` : 'Пока без деталей';
      briefMessage.value = message;
      briefCopy.dataset.copy = message;
      if (feedback) feedback.textContent = '';
      if (goalHint) goalHint.textContent = Object.hasOwn(hints, briefType.value) ? hints[briefType.value] : defaultHint;
      if (exportStatus) exportStatus.textContent = '';
    };
    briefBuilder.addEventListener('input', updateBrief);
    briefBuilder.addEventListener('change', updateBrief);
    // Case links provide a default format; entered/restored values stay intact.
    const incoming = new URLSearchParams(window.location.search);
    const applyDefault = (select, key) => {
      const values = incoming.getAll(key);
      if (!select || select.value || values.length !== 1 || !values[0]) return;
      if ([...select.options].some((option) => option.value === values[0])) {
        select.value = values[0];
      }
    };
    if (window.location.hash === '#project-brief') {
      applyDefault(briefType, 'format');
      applyDefault(document.getElementById('brief-example'), 'example');
    }
    // Browsers may restore form values after deferred scripts have initialized.
    window.addEventListener('pageshow', updateBrief);
    updateBrief();
    briefBuilder.hidden = false;
    briefDetails.classList.add('brief-interactive');
    document.querySelector('.brief-instructions').hidden = true;
    briefCopy.textContent = 'Скопировать сообщение';
    briefCopy.dataset.success = 'Сообщение скопировано. Можно отправить его в Telegram.';
    const openBriefFromHash = () => {
      if (window.location.hash === '#project-brief') briefDetails.open = true;
    };
    openBriefFromHash();
    window.addEventListener('hashchange', openBriefFromHash);
    document.querySelectorAll('[data-brief-type], [data-open-brief]').forEach((link) => {
      link.addEventListener('click', (event) => {
        if (!isPlainClick(event)) return;
        // Handle this fragment here so generic navigation doesn't refocus the summary.
        event.preventDefault();
        if (link.dataset.briefType) briefType.value = link.dataset.briefType;
        briefDetails.open = true;
        updateBrief();
        if (window.location.hash !== link.hash) window.location.hash = link.hash;
        document.getElementById('project-brief').scrollIntoView({ block: 'start' });
        const goal = document.getElementById('brief-goal');
        goal.focus({ preventScroll: true });
        const bounds = goal.getBoundingClientRect();
        const headerBottom = document.querySelector('.site-header')?.getBoundingClientRect().bottom || 0;
        if (bounds.top < headerBottom || bounds.bottom > window.innerHeight) {
          goal.scrollIntoView({ block: 'center', behavior: 'instant' });
        }
      });
    });
  }

  // Search only the directory; the detailed cards and direct links remain available.
  const projectDirectory = document.querySelector('.project-directory');
  if (projectDirectory) {
    const form = projectDirectory.querySelector('.project-search');
    const input = form?.querySelector('#project-search-input');
    const select = form?.querySelector('#project-search-group');
    const reset = form?.querySelector('.project-search-reset');
    const status = form?.querySelector('.project-search-status');
    const empty = projectDirectory.querySelector('.project-search-empty');
    const groups = [...projectDirectory.querySelectorAll('.project-directory-group')];
    if (form && input && select && reset && status && empty && groups.length) {
      const normalize = (value) => value.normalize('NFKC').toLocaleLowerCase('ru')
        .replace(/ё/g, 'е')
        .replace(/\bminiapps?\b/g, 'mini app');
      const entries = groups.map((group) => {
        const heading = group.querySelector('h4');
        const option = new Option(heading.textContent, heading.id);
        select.add(option);
        return {
          group, id: heading.id,
          rows: [...group.querySelectorAll('li')].map((row) => ({
            row, text: normalize(`${heading.textContent} ${row.textContent} ${row.dataset.search || ''}`),
          })),
        };
      });
      const total = entries.reduce((sum, entry) => sum + entry.rows.length, 0);
      const render = () => {
        const tokens = normalize(input.value).split(/[\s\p{P}\p{S}]+/u).filter(Boolean);
        let count = 0;
        entries.forEach(({ group, id, rows }) => {
          let matches = 0;
          rows.forEach(({ row, text }) => {
            const visible = (!select.value || select.value === id) && tokens.every((token) => text.includes(token));
            row.hidden = !visible;
            if (visible) matches++;
          });
          group.hidden = matches === 0;
          count += matches;
        });
        empty.hidden = count !== 0;
        status.textContent = `Показано ${count} из ${total} проектов`;
        reset.disabled = !input.value && !select.value;
      };
      form.addEventListener('submit', (event) => { event.preventDefault(); render(); });
      input.addEventListener('input', render);
      select.addEventListener('change', render);
      reset.addEventListener('click', () => { input.value = ''; select.value = ''; render(); input.focus(); });
      window.addEventListener('pageshow', render);
      render();
      form.hidden = false;
    }
  }

  const viewer = document.querySelector('.project-viewer');
  const previews = [...document.querySelectorAll('.project-media')];
  if (viewer && typeof viewer.showModal === 'function' && previews.length) {
    const image = viewer.querySelector('.viewer-image');
    const title = viewer.querySelector('#viewer-title');
    const counter = viewer.querySelector('.viewer-counter');
    const imageWrap = viewer.querySelector('.viewer-image-wrap');
    const placeholder = viewer.querySelector('.viewer-placeholder');
    const feedback = viewer.querySelector('.viewer-load-feedback');
    const status = viewer.querySelector('.viewer-status');
    const retry = viewer.querySelector('.viewer-retry');
    const project = viewer.querySelector('.viewer-project');
    let selected = 0;
    let opener;
    let loadVersion = 0;
    let gesture;

    const showPreview = (index) => {
      selected = (index + previews.length) % previews.length;
      const preview = previews[selected];
      const source = preview.querySelector('img');
      const card = preview.closest('.project-card');
      const caseLink = card.querySelector('.project-case-link');
      const projectSource = caseLink || card.querySelector('.project-heading a');
      project.href = projectSource.href;
      project.querySelector('span').textContent = caseLink ? 'Разбор проекта' : 'Репозиторий проекта';
      if (caseLink) {
        project.removeAttribute('target');
        project.removeAttribute('rel');
        project.removeAttribute('aria-label');
      } else {
        project.target = '_blank';
        project.rel = 'noopener noreferrer';
        project.setAttribute('aria-label', 'Репозиторий проекта, новая вкладка');
      }
      image.hidden = true;
      placeholder.hidden = false;
      image.alt = source.alt;
      viewer.querySelector('.viewer-original').href = preview.href;
      title.textContent = preview.closest('.project-card').querySelector('.project-heading a').firstChild.textContent;
      counter.textContent = `${selected + 1} из ${previews.length}`;
      const version = ++loadVersion;
      feedback.hidden = false;
      retry.hidden = true;
      status.textContent = 'Загружаю скриншот…';
      imageWrap.setAttribute('aria-busy', 'true');
      const loadingImage = new Image();
      const failLoad = () => {
        if (version !== loadVersion) return;
        imageWrap.setAttribute('aria-busy', 'false');
        status.textContent = 'Не удалось загрузить скриншот. Повторите попытку или откройте проект.';
        retry.hidden = false;
      };
      loadingImage.onload = async () => {
        if (version !== loadVersion) return;
        image.src = loadingImage.src;
        try {
          if (image.decode) await image.decode();
        } catch {
          failLoad();
          return;
        }
        if (version !== loadVersion) return;
        image.hidden = false;
        placeholder.hidden = true;
        imageWrap.setAttribute('aria-busy', 'false');
        status.textContent = '';
        feedback.hidden = true;
      };
      loadingImage.onerror = failLoad;
      loadingImage.src = preview.href;
    };
    retry.addEventListener('click', () => {
      showPreview(selected);
      // Retry disappears while loading; keep focus on a visible dialog control.
      viewer.querySelector('.viewer-close').focus();
    });
    imageWrap.addEventListener('pointerdown', (event) => {
      gesture = event.isPrimary && ['touch', 'pen'].includes(event.pointerType)
        ? { id: event.pointerId, x: event.clientX, y: event.clientY }
        : undefined;
    });
    imageWrap.addEventListener('pointercancel', () => { gesture = undefined; });
    imageWrap.addEventListener('pointerup', (event) => {
      const start = gesture;
      gesture = undefined;
      if (!start || start.id !== event.pointerId) return;
      const dx = event.clientX - start.x;
      const dy = event.clientY - start.y;
      if (Math.abs(dx) >= 50 && Math.abs(dx) > Math.abs(dy) * 1.5) {
        showPreview(selected + (dx < 0 ? 1 : -1));
      }
    });
    previews.forEach((preview, index) => {
      preview.setAttribute('aria-haspopup', 'dialog');
      preview.setAttribute('aria-label', preview.getAttribute('aria-label').replace(' в новой вкладке', ''));
      preview.addEventListener('click', (event) => {
        // Preserve modified clicks, including opening the original image in a new tab.
        if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        opener = preview;
        showPreview(index);
        viewer.showModal();
        viewer.scrollTop = 0;
        document.documentElement.classList.add('viewer-open');
      });
    });
    viewer.querySelector('.viewer-close').addEventListener('click', () => viewer.close());
    viewer.querySelector('.viewer-prev').addEventListener('click', () => showPreview(selected - 1));
    viewer.querySelector('.viewer-next').addEventListener('click', () => showPreview(selected + 1));
    viewer.addEventListener('keydown', (event) => {
      if (event.key === 'ArrowRight' || event.key === 'ArrowLeft') {
        event.preventDefault();
        showPreview(selected + (event.key === 'ArrowRight' ? 1 : -1));
      }
    });
    viewer.addEventListener('click', (event) => {
      const bounds = viewer.getBoundingClientRect();
      if (event.target === viewer && (event.clientX < bounds.left || event.clientX > bounds.right || event.clientY < bounds.top || event.clientY > bounds.bottom)) viewer.close();
    });
    viewer.addEventListener('close', () => {
      loadVersion += 1;
      gesture = undefined;
      imageWrap.setAttribute('aria-busy', 'false');
      document.documentElement.classList.remove('viewer-open');
      opener?.focus({ preventScroll: true });
    });
  }

  const header = document.querySelector('.site-header');
  const navLinks = [...document.querySelectorAll('.desktop-nav a, .mobile-nav a')];
  const sections = [...document.querySelectorAll('main > section[id]')]
    .filter((section) => navLinks.some((link) => link.hash === `#${section.id}`));
  let scrollPending = false;
  const updateScroll = () => {
    scrollPending = false;
    const root = document.documentElement;
    const distance = root.scrollHeight - root.clientHeight;
    const threshold = (header?.offsetHeight || 88) + 100;
    let current;
    sections.forEach((section) => {
      if (section.getBoundingClientRect().top <= threshold) current = section.id;
    });
    header?.style.setProperty('--reading-progress', distance > 0 ? String(Math.min(1, Math.max(0, window.scrollY / distance))) : '0');
    navLinks.forEach((link) => {
      // Page-level selection comes from generated HTML; section tracking must not erase it.
      if (link.getAttribute('aria-current') === 'page') return;
      if (link.pathname === window.location.pathname && link.hash === `#${current}`) link.setAttribute('aria-current', 'location');
      else link.removeAttribute('aria-current');
    });
  };
  const queueScrollUpdate = () => {
    if (scrollPending) return;
    scrollPending = true;
    requestAnimationFrame(updateScroll);
  };
  window.addEventListener('scroll', queueScrollUpdate, { passive: true });
  window.addEventListener('resize', queueScrollUpdate, { passive: true });
  document.addEventListener('toggle', queueScrollUpdate, true);
  document.fonts?.ready.then(queueScrollUpdate);
  queueScrollUpdate();
})();
