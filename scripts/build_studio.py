"""Generate the standalone Pages routes from shared homepage components and content."""
from html import escape
from pathlib import Path
import re

from services import SERVICES

DOCS = Path(__file__).resolve().parents[1] / "docs"
HOME = (DOCS / "index.html").read_text(encoding="utf-8")
BASE = re.search(r'rel="canonical" href="([^"]+)"', HOME)[1]
TELEGRAM = "https://t.me/rove63"


def fragment(start, end):
    first = HOME.index(start)
    return HOME[first:HOME.index(end, first)]


def render_page(slug, title, description, body, *, gallery=False):
    header = HOME[:HOME.index('<main')]
    # The homepage graph describes the site root, not generated standalone pages.
    header = re.sub(r'  <script id="homepage-structured-data" type="application/ld\+json">.*?</script>\n', "", header, flags=re.S)
    header = header.replace('href="#top"', 'href="./index.html"').replace("в начало", "главная")
    for section in ("services", "projects", "about", "contact"):
        path = "contacts" if section == "contact" else section
        header = header.replace(f'href="#{section}"', f'href="./{path}.html"')
    # Static current-page state is available before JavaScript, in both menus.
    header = header.replace(f'href="./{slug}.html"', f'href="./{slug}.html" aria-current="page"')
    url = BASE + slug + ".html"
    heading = escape(title) if title.startswith("Пётр Кабанов") else escape(title) + " | Пётр Кабанов"
    header = re.sub(r"<title>.*?</title>", f"<title>{heading}</title>", header)
    for key, value in [("og:title", heading), ("og:description", escape(description)),
                       ("description", escape(description)), ("og:url", url)]:
        header = re.sub(f'"{key}" content="[^"]+"', f'"{key}" content="{value}"', header)
    header = header.replace(f'rel="canonical" href="{BASE}"', f'rel="canonical" href="{url}"')
    if slug.startswith("product-"):
        import json
        metadata = {"@context": "https://schema.org", "@type": "WebPage", "name": title,
                    "description": description, "url": url, "inLanguage": "ru",
                    "isPartOf": {"@type": "WebSite", "name": "Пётр Кабанов", "url": BASE}}
        data = json.dumps(metadata, ensure_ascii=False).replace("<", r"\u003c")
        header = header.replace("</head>", f'  <script type="application/ld+json">{data}</script>\n</head>')
    footer = fragment("<footer", "</footer>") + "</footer>"
    dialog = fragment("<dialog", "</dialog>") + "</dialog>" if gallery else ""
    html = f"""{header}<main class="inner container" id="main">
    <p class="eyebrow" id="top"><a href="./index.html">← Главная</a> / Пётр Кабанов</p>
    <h1>{escape(title)}</h1>
    <p class="intro">{escape(description)}</p>
    {body}
  </main>
  {footer}
  {dialog}
</body>
</html>
"""
    return "\n".join(line.rstrip() for line in html.splitlines()) + "\n"


def page(slug, title, description, body, *, gallery=False):
    (DOCS / f"{slug}.html").write_text(
        render_page(slug, title, description, body, gallery=gallery), encoding="utf-8")


EXAMPLES = {
    "vexlo": ("products.html#vexlo", "Vexlo"),
    "zadly": ("products.html#zadly", "Zadly"),
    "learn": ("projects/commit-to-learn.html", "Commit to Learn"),
    "post": ("projects/predlozhka-fu.html", "Предложка ФУ · Telegram"),
    "meet": ("projects/studhubmeet.html", "StudMeet"),
    "qa": ("projects/testops-copilot.html", "TestOps Copilot"),
}


SERVICE_GROUPS = (
    ("sites", "Сайты и веб-приложения", "Представить услугу, принимать заявки и работать с данными.", ("landing", "corporate", "web")),
    ("messengers", "Боты и Mini Apps", "Перенести общение и пользовательские сценарии в мессенджер.", ("telegram", "mini-apps", "max")),
    ("automation", "Автоматизация и AI", "Связать системы, обработать данные и сократить ручные операции.", ("automation", "integrations", "ai")),
    ("engineering", "Развитие продуктов", "Запустить первую версию, разработать API или улучшить существующий сервис.", ("mvp", "api", "upgrade")),
)


def grouped_services(cards):
    """Render every catalogue entry once; fail on missing or duplicate membership."""
    slugs = [slug for _, _, _, members in SERVICE_GROUPS for slug in members]
    if len(slugs) != len(set(slugs)) or set(slugs) != set(cards):
        raise ValueError("Every service must belong to exactly one group")
    links, groups = [], []
    for number, (key, title, description, members) in enumerate(SERVICE_GROUPS, 1):
        links.append(f'<a href="#service-group-{key}"><span class="service-route-number">{number:02} /</span><strong>{escape(title)}</strong><small>{escape(description)}</small><span class="service-route-arrow" aria-hidden="true">↓</span></a>')
        groups.append(f'''<section class="service-catalogue-group" id="service-group-{key}" aria-labelledby="service-group-{key}-title">
      <div class="service-group-heading"><p class="eyebrow">{number:02} / Направление</p><h2 id="service-group-{key}-title">{escape(title)}</h2><p>{escape(description)}</p></div>
      <div class="tiles service-catalogue-grid">{chr(10).join(cards[slug] for slug in members)}</div>
    </section>''')
    return '''<nav class="service-route-index" aria-label="Выбрать направление">''' + "\n".join(links) + '''</nav>
    <section class="service-estimate" aria-labelledby="service-estimate-title"><div><p class="eyebrow">Стоимость и сроки</p><h2 id="service-estimate-title">Сначала задача, потом оценка.</h2><p>Фиксированная цена без требований может ввести в заблуждение. Опишите ожидаемый результат, сроки и интеграции — уточним объём, критерии готовности и стоимость до начала работ.</p></div><div class="service-estimate-actions"><a class="button button-primary" href="./brief.html#project-brief">Подготовить бриф →</a><a href="https://t.me/rove63">Написать в Telegram ↗</a></div></section>
    <div class="service-catalogue">''' + "\n".join(groups) + '</div>'


def service_catalogue():
    cards = {}
    for number, item in enumerate(SERVICES, 1):
        path, example = EXAMPLES[item.example]
        fmt = "bot" if item.slug == "telegram" else item.slug
        price = ""
        if item.approved_from_rub is not None:
            if type(item.approved_from_rub) is not int or item.approved_from_rub <= 0:
                raise ValueError(item.slug)
            price = f"<p>От {item.approved_from_rub:,} ₽</p>".replace(",", " ")
        cards[item.slug] = f"""<article class="tile" id="{item.slug}">
      <p class="eyebrow">{number:02} / <a href="./{path}">{example} ↗</a></p>
      <h3>{escape(item.title)}</h3>
      <p>{escape(item.task)}</p>
      <p><strong>Возможный состав.</strong> {escape(item.scope)}</p>
      <p><strong>Этапы.</strong> {escape(item.steps)}</p>
      <p><strong>Результат.</strong> {escape(item.result)}</p>
      {price}
      <details><summary>{escape(item.question)}</summary><p>{escape(item.answer)}</p></details>
      <div class="route-links"><a class="button button-primary" href="./brief.html?format={fmt}#project-brief">Обсудить проект →</a><a href="{TELEGRAM}">Telegram ↗</a></div>
    </article>"""
    return grouped_services(cards)


PRODUCTS = [
    ("vexlo", "Vexlo", "MVP · веб-приложение", "Студии и сервисные команды",
     "Клиент находит услугу по категории и оставляет заявку без регистрации. Менеджер разбирает обращения в панели управления.",
     "Next.js и React → Prisma → PostgreSQL. Уведомления поступают в Telegram.", "corporate"),
    ("zadly", "Zadly", "MVP · AI в Telegram", "Студенты и консультанты",
     "Студент задаёт вопросы по документу, продолжает диалог с учётом контекста и может запросить консультацию специалиста.",
     "Telegram-бот принимает текст и документы. Обработка материалов и заявки на консультации разделены.", "ai"),
    ("support", "StudHubSupport", "Закрытый пилот · поддержка", "Пользователи и операторы StudHub",
     "Пользователь выбирает сервис и открывает обращение. Оператор берёт его в работу, отвечает и закрывает тему.",
     "Telegram-бот связывает личный диалог с отдельной темой в закрытой группе операторов. Внутренние заметки остаются в группе.", "telegram"),
    ("chistivo", "Чистиво", "MVP · сервис заказа услуг", "Клиенты, диспетчеры и исполнители",
     "Клиент выбирает параметры уборки и оформляет заявку в Telegram. Диспетчер назначает исполнителя, который отмечает этапы работы в кабинете.",
     "Telegram-бот и Mini App, веб-кабинеты сотрудников и PostgreSQL. Оплата и выплаты подтверждаются вручную.", "mini-apps"),
    ("tender-hunter", "Tender Hunter", "Командная разработка · веб-приложение", "Разработчики и команды, ищущие IT-заказы",
     "Поиск закупок по профилю, сохранённые фильтры, избранное и изучение документов. Доступность источников зависит от подключения; внешний AI-анализ не заявляется как готовая функция.",
     "React и TypeScript → FastAPI → PostgreSQL; Celery и Redis для фоновых задач.", "web"),
    ("studhub-editor", "StudHub · редакция", "Внутренний инструмент · автоматизация", "Редакторы Telegram-каналов",
     "Редактор согласовывает карточки публикаций и правки, просматривает очередь и проверяет подтверждение доставки. Система отделяет одобрение материала от факта публикации.",
     "Python: модули согласования и публикации, отдельная пересылка и проверки редакционных пакетов.", "automation"),
]


PRODUCT_FLOWS = {
    "vexlo": ("Каталог услуг", "Выбор услуги", "Заявка", "Обработка менеджером"),
    "zadly": ("Документ или вопрос", "Диалог с AI", "Уточнение", "Запрос консультации"),
    "support": ("Выбор сервиса", "Обращение", "Ответ оператора", "Закрытие темы"),
    "chistivo": ("Параметры уборки", "Заявка", "Назначение", "Проверка результата"),
    "tender-hunter": ("Поиск закупок", "Фильтрация", "Документы", "Избранное"),
    "studhub-editor": ("Карточка поста", "Согласование", "Очередь", "Подтверждение доставки"),
}


PRODUCT_VISUALS = {
    "vexlo": ("SERVICE PLATFORM", "<rect x=\"48\" y=\"34\" width=\"216\" height=\"132\" rx=\"14\" fill=\"#121a35\" stroke=\"currentColor\"/><path d=\"M48 61h216\" stroke=\"currentColor\"/><circle cx=\"64\" cy=\"48\" r=\"3\" fill=\"currentColor\"/><circle cx=\"75\" cy=\"48\" r=\"3\" fill=\"currentColor\" opacity=\".55\"/><rect x=\"62\" y=\"76\" width=\"80\" height=\"70\" rx=\"8\" fill=\"currentColor\" opacity=\".18\"/><rect x=\"154\" y=\"76\" width=\"94\" height=\"30\" rx=\"7\" stroke=\"currentColor\"/><rect x=\"154\" y=\"116\" width=\"94\" height=\"30\" rx=\"7\" fill=\"currentColor\" opacity=\".35\"/><path d=\"M88 101h28m-14-14v28\" stroke=\"currentColor\" stroke-width=\"3\" stroke-linecap=\"round\"/>"),
    "zadly": ("DOCUMENT INTELLIGENCE", "<rect x=\"87\" y=\"20\" width=\"104\" height=\"160\" rx=\"14\" fill=\"#1e1533\" stroke=\"currentColor\"/><path d=\"M105 55h68M105 66h42M105 77h55\" stroke=\"currentColor\" opacity=\".7\" stroke-linecap=\"round\"/><rect x=\"103\" y=\"94\" width=\"72\" height=\"31\" rx=\"8\" fill=\"currentColor\" opacity=\".22\"/><rect x=\"126\" y=\"137\" width=\"48\" height=\"18\" rx=\"6\" fill=\"currentColor\" opacity=\".5\"/><path d=\"M221 58l7 16 17 7-17 7-7 16-7-16-17-7 17-7z\" fill=\"currentColor\"/><path d=\"M248 35l4 9 9 4-9 4-4 9-4-9-9-4 9-4z\" fill=\"currentColor\" opacity=\".65\"/>"),
    "support": ("SUPPORT WORKFLOW", "<rect x=\"31\" y=\"43\" width=\"133\" height=\"84\" rx=\"14\" fill=\"#102730\" stroke=\"currentColor\"/><path d=\"M57 127v15l20-15\" fill=\"#102730\" stroke=\"currentColor\" stroke-linejoin=\"round\"/><path d=\"M51 67h91M51 83h66M51 99h79\" stroke=\"currentColor\" stroke-linecap=\"round\" opacity=\".65\"/><rect x=\"156\" y=\"92\" width=\"125\" height=\"75\" rx=\"14\" fill=\"#122d35\" stroke=\"currentColor\"/><path d=\"M258 167v12l-15-12\" fill=\"#122d35\" stroke=\"currentColor\" stroke-linejoin=\"round\"/><circle cx=\"219\" cy=\"128\" r=\"17\" fill=\"currentColor\" opacity=\".23\"/><path d=\"M211 128l6 6 11-13\" stroke=\"currentColor\" stroke-width=\"3\" fill=\"none\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/>"),
    "chistivo": ("SERVICE OPERATIONS", "<rect x=\"52\" y=\"29\" width=\"208\" height=\"143\" rx=\"14\" fill=\"#102a24\" stroke=\"currentColor\"/><path d=\"M52 59h208\" stroke=\"currentColor\"/><rect x=\"66\" y=\"73\" width=\"80\" height=\"84\" rx=\"7\" fill=\"currentColor\" opacity=\".15\"/><path d=\"M83 112l23-21 23 21v29H83z\" stroke=\"currentColor\" fill=\"none\" stroke-linejoin=\"round\" stroke-width=\"2\"/><rect x=\"157\" y=\"73\" width=\"88\" height=\"23\" rx=\"6\" fill=\"currentColor\" opacity=\".3\"/><rect x=\"157\" y=\"106\" width=\"88\" height=\"23\" rx=\"6\" stroke=\"currentColor\"/><path d=\"M164 143h70\" stroke=\"currentColor\" opacity=\".55\"/><circle cx=\"245\" cy=\"38\" r=\"23\" fill=\"#102a24\" stroke=\"currentColor\"/><path d=\"M235 38l7 7 12-15\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"3\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/>"),
    "tender-hunter": ("PROCUREMENT SEARCH", "<rect x=\"42\" y=\"31\" width=\"225\" height=\"138\" rx=\"13\" fill=\"#292318\" stroke=\"currentColor\"/><rect x=\"56\" y=\"45\" width=\"196\" height=\"25\" rx=\"6\" stroke=\"currentColor\"/><path d=\"M72 58h79M57 92h110M57 116h110M57 140h110\" stroke=\"currentColor\" opacity=\".65\" stroke-width=\"2\" stroke-linecap=\"round\"/><path d=\"M177 82v73\" stroke=\"currentColor\" opacity=\".35\"/><rect x=\"188\" y=\"94\" width=\"10\" height=\"44\" rx=\"3\" fill=\"currentColor\" opacity=\".35\"/><rect x=\"204\" y=\"111\" width=\"10\" height=\"27\" rx=\"3\" fill=\"currentColor\" opacity=\".6\"/><rect x=\"220\" y=\"83\" width=\"10\" height=\"55\" rx=\"3\" fill=\"currentColor\"/><circle cx=\"247\" cy=\"54\" r=\"8\" stroke=\"currentColor\" fill=\"none\" stroke-width=\"2\"/><path d=\"M253 60l9 9\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\"/>"),
    "studhub-editor": ("EDITORIAL AUTOMATION", "<rect x=\"36\" y=\"30\" width=\"240\" height=\"140\" rx=\"13\" fill=\"#2b1923\" stroke=\"currentColor\"/><path d=\"M36 58h240M116 58v112M196 58v112\" stroke=\"currentColor\" opacity=\".45\"/><rect x=\"47\" y=\"70\" width=\"58\" height=\"31\" rx=\"5\" fill=\"currentColor\" opacity=\".32\"/><rect x=\"47\" y=\"111\" width=\"58\" height=\"31\" rx=\"5\" stroke=\"currentColor\"/><rect x=\"127\" y=\"70\" width=\"58\" height=\"31\" rx=\"5\" fill=\"currentColor\" opacity=\".2\"/><rect x=\"207\" y=\"70\" width=\"58\" height=\"31\" rx=\"5\" fill=\"currentColor\" opacity=\".4\"/><path d=\"M222 85l7 7 13-15\" stroke=\"currentColor\" fill=\"none\" stroke-width=\"2.5\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/><path d=\"M139 119h34m-17-8v16\" stroke=\"currentColor\" opacity=\".7\" stroke-linecap=\"round\"/>"),
}


def product_visual(slug):
    label, glyph = PRODUCT_VISUALS[slug]
    return (f'<div class="lab-visual" aria-hidden="true"><span>{escape(label)}</span>'
            f'<svg viewBox="0 0 312 200" focusable="false" aria-hidden="true" '
            f'fill="none" stroke-width="1.5">{glyph}</svg></div>')


PRODUCT_CASES = {
    "vexlo": ("От каталога к заявке",
        "Каталог и обработка обращений связывают публичный интерфейс с рабочим пространством менеджера. Клиенту не нужно создавать аккаунт только ради заявки.",
        "Публичная витрина → форма заявки → серверная обработка → панель менеджера.",
        "Доступность внешних уведомлений и рабочего стенда проверяется отдельно. Публичная демонстрация не подтверждена."),
    "zadly": ("Работа с учебными материалами",
        "Вопросы по документам и продолжение диалога собраны в одном сценарии. Консультация специалиста — отдельный маршрут, а не обещание, что AI решит любую задачу.",
        "Telegram → обработка материалов и контекст диалога → ответ; отдельная ветка для заявки на консультацию.",
        "Качество ответов зависит от материалов и модели. Точность AI и доступность публичного бота здесь не подтверждаются."),
    "support": ("От обращения до ответа",
        "Пользователь выбирает сервис, оператор работает с темой обращения. Разделение пользовательских ответов и внутренних заметок важно для конфиденциальности.",
        "Личный диалог → тема оператора → ответ пользователю → закрытие обращения.",
        "Закрытый пилот. Внутренние диалоги, данные пользователей и рабочие адреса не публикуются."),
    "chistivo": ("От заказа до приёмки",
        "Клиент оформляет уборку, диспетчер назначает исполнителя, исполнитель отмечает ход работ. Диспетчерский интерфейс отделён от клиентского сценария.",
        "Telegram / Mini App → серверная логика и PostgreSQL → кабинеты диспетчера и исполнителя.",
        "Оплата, возвраты и выплаты подтверждаются вручную. Сценарий описан по документации MVP, без утверждения о текущей доступности сервиса."),
    "tender-hunter": ("Поиск и отбор закупок",
        "Пользователь уточняет профиль и фильтры, изучает карточки и документы, сохраняет подходящие закупки. Это инструмент командной разработки, а не гарантия выигрыша тендера.",
        "React / TypeScript → FastAPI → PostgreSQL; Celery и Redis обслуживают фоновые задачи.",
        "Набор данных зависит от подключённых источников. Внешний AI-анализ и Telegram-рассылки не заявлены как готовые функции."),
    "studhub-editor": ("Редакционный цикл",
        "Материал проходит согласование, очередь и проверку доставки. Одобрение редактором не равнозначно фактической публикации.",
        "Подготовка карточек → модуль согласования → публикация → проверка подтверждения доставки.",
        "Внутренний инструмент редакции. Приватные рабочие данные, доступы и служебные адреса не раскрываются."),
}


PRODUCT_STEP_DETAILS = {
    "vexlo": ("Посетитель видит услуги, сгруппированные по категориям.", "Выбирает нужную услугу и знакомится с предложением.", "Оставляет обращение без регистрации.", "Менеджер получает обращение в рабочей панели."),
    "zadly": ("Пользователь отправляет учебный материал или формулирует вопрос.", "Бот формирует ответ с учётом доступного контекста.", "Пользователь продолжает диалог по материалу.", "При необходимости открывает отдельный сценарий консультации."),
    "support": ("Пользователь указывает, по какому сервису нужна помощь.", "Создаётся обращение, связанное с темой операторов.", "Оператор отвечает пользователю, не раскрывая внутренние заметки.", "После завершения работы обращение закрывается."),
    "chistivo": ("Клиент задаёт параметры необходимой уборки.", "Оформляет заказ через клиентский интерфейс.", "Диспетчер назначает исполнителя в рабочем кабинете.", "Исполнитель отмечает ход работ; результат проверяется."),
    "tender-hunter": ("Пользователь задаёт профиль поиска интересующих закупок.", "Уточняет параметры и отбирает подходящие карточки.", "Изучает условия и доступные документы закупки.", "Сохраняет интересные позиции для дальнейшей работы."),
    "studhub-editor": ("Редактор подготавливает карточку материала.", "Материал проходит согласование и правки.", "Одобренная карточка попадает в очередь публикаций.", "Факт доставки проверяется отдельно от согласования."),
}

PRODUCT_DISCOVERY = {
    "vexlo": ("Каталог и путь до заявки", ("Какие услуги нужно представить и как их группировать?", "Какие поля нужны в заявке и кому она поступает?", "Кто будет обновлять каталог и обрабатывать обращения?")),
    "zadly": ("Ассистент для работы с материалами", ("С какими форматами документов и темами предстоит работать?", "Как проверять качество ответа и когда передавать вопрос человеку?", "Какие данные допустимо передавать модели?")),
    "support": ("Единая очередь поддержки", ("Из каких сервисов и каналов приходят обращения?", "Кто отвечает на вопросы и как распределяются темы?", "Какие заметки и данные должны оставаться внутри команды?")),
    "chistivo": ("Приём и сопровождение заказов", ("Какие параметры, этапы и роли есть у заказа?", "Как назначаются исполнители и принимается результат?", "Какие правила оплаты, отмены и возвратов нужно учесть?")),
    "tender-hunter": ("Поиск и отбор данных", ("Какие источники доступны и на каких условиях?", "По каким критериям пользователь отбирает подходящие записи?", "Какие документы и действия нужны после отбора?")),
    "studhub-editor": ("Редакционный процесс", ("Кто готовит, согласует и выпускает материалы?", "Какие каналы, правила очереди и статусы нужны?", "Как подтверждать доставку и обрабатывать сбои?")),
}


def product_steps(slug):
    """Expand the documented four-step flow without changing the product catalogue."""
    labels, descriptions = PRODUCT_FLOWS[slug], PRODUCT_STEP_DETAILS[slug]
    if len(labels) != 4 or len(descriptions) != 4 or not all(text.strip() for text in descriptions):
        raise ValueError(f"Invalid product flow: {slug}")
    return "".join(f'<li><span class="case-step-number" aria-hidden="true">{i:02}</span><div><strong>{escape(label)}</strong><p>{escape(description)}</p></div></li>'
                   for i, (label, description) in enumerate(zip(labels, descriptions, strict=True), 1))


def product_discovery(slug):
    title, questions = PRODUCT_DISCOVERY[slug]
    if len(questions) != 3 or not all(question.strip() for question in questions):
        raise ValueError(f"Invalid discovery questions: {slug}")
    items = "".join(f'<li><span aria-hidden="true">{i:02}</span><p>{escape(question)}</p></li>'
                    for i, question in enumerate(questions, 1))
    return f'''<section class="tile product-discovery" aria-labelledby="product-discovery-title"><div><p class="eyebrow">04 / Для вашего проекта</p><h2 id="product-discovery-title">{escape(title)}</h2><p>Если вам нужен похожий сервис, эти вопросы помогут определить объём работ. Это вопросы для нового проекта, а не утверждения о текущих возможностях продукта.</p></div><div><h3>Что уточнить перед оценкой</h3><ol>{items}</ol></div></section>'''


# Fictional examples for the case pages. Each row follows PRODUCT_FLOWS.
PRODUCT_EXAMPLES = {
    "vexlo": (
        ("Категория", "Разработка сайтов", "Лендинг · Интернет-магазин"),
        ("Услуга", "Лендинг для студии", "Описание услуг и форма записи"),
        ("Клиент", "Нужна запись на занятия", "Связаться через Telegram"),
        ("Панель менеджера", "Новая заявка № 24", "Лендинг · Запись на занятия"),
    ),
    "zadly": (
        ("Материал", "Лекция о процентах.pdf", "Что такое капитализация?"),
        ("Ответ по теме", "Проценты прибавляют к вкладу", "В следующий раз доход считают с новой суммы."),
        ("Вопрос", "А если положить 1 000 ₽ под 10% годовых?", "Через год — 1 100 ₽, через два — 1 210 ₽ при ежегодной капитализации."),
        ("Тема консультации", "Разобрать задачу по вкладам", "Отдельная заявка специалисту"),
    ),
    "support": (
        ("Сервис", "StudMeet", "Вопрос о профиле"),
        ("Обращение № 12", "Как заменить фото?", "Вопрос передан оператору"),
        ("Оператор", "Откройте настройки профиля", "Выберите новое фото и сохраните изменения."),
        ("Пользователь", "Спасибо, фото обновилось!", "Обращение № 12 закрыто"),
    ),
    "chistivo": (
        ("Квартира", "2 комнаты · 54 м²", "Поддерживающая уборка"),
        ("Заказ № 18", "Суббота, 12:00", "Ожидает назначения"),
        ("Диспетчер", "Исполнитель назначен", "Заказ № 18 · Суббота, 12:00"),
        ("Кабинет исполнителя", "Уборка завершена", "Диспетчер проверяет результат"),
    ),
    "tender-hunter": (
        ("Профиль поиска", "Разработка сайтов", "Найдено 18 закупок"),
        ("Бюджет от 300 000 ₽", "Осталось 5 закупок", "Сайт музея · 420 000 ₽"),
        ("Сайт музея · ТЗ", "Каталог выставок и афиша", "В объём входит перенос архива"),
        ("Избранное", "Сайт музея · 420 000 ₽", "Сохранено для оценки командой"),
    ),
    "studhub-editor": (
        ("Черновик", "Стажировки недели", "Подборка для студентов третьего курса"),
        ("Редактор", "Ссылки проверены", "Материал одобрен"),
        ("Стажировки недели", "В очереди на 13:30", "Публикация ещё не подтверждена"),
        ("Telegram", "Доставка подтверждена", "Стажировки недели · 13:30"),
    ),
}


PRODUCT_DEMO_LABELS = {
    "vexlo": ("Каталог", "Услуга", "Заявка", "Панель"),
    "zadly": ("Файл", "Ответ", "Диалог", "Заявка"),
    "support": ("Сервис", "Вопрос", "Ответ", "Закрытие"),
    "chistivo": ("Уборка", "Заказ", "Назначение", "Проверка"),
    "tender-hunter": ("Поиск", "Фильтры", "Документы", "Избранное"),
    "studhub-editor": ("Черновик", "Правки", "Очередь", "Доставка"),
}


def product_demo(slug):
    steps = PRODUCT_FLOWS[slug]
    cards = []
    for i, (step, example, label) in enumerate(zip(steps, PRODUCT_EXAMPLES[slug], PRODUCT_DEMO_LABELS[slug], strict=True), 1):
        caption, title, detail = map(escape, example)
        checked = " checked" if i == 1 else ""
        cards.append(f"""<input type="radio" name="demo" id="demo-{i}" aria-label="{escape(label)}. {escape(step)}" aria-describedby="example-{i}"{checked}>
          <label for="demo-{i}">{escape(label)}</label>
          <div class="demo-frame" id="example-{i}">
            <strong>{escape(step)}</strong>
            <div class="demo-record"><small>{caption}</small><b>{title}</b><span>{detail}</span></div>
          </div>""")
    return f"""<fieldset class="case-demo">
          <legend>Демо · вымышленные данные</legend>
          <div class="demo-grid">{''.join(cards)}</div>
        </fieldset>"""


def case_evidence(slug):
    if slug == "tender-hunter":
        return """<section class="tile catalog-film" aria-labelledby="catalog-title">
          <div><p class="eyebrow">Интерфейс Tender Hunter · 10 секунд</p>
          <h2 id="catalog-title">Как сузить поиск закупок</h2>
          <p id="catalog-description">Ввожу «разработка сайта», открываю расширенный поиск, исключаю слово «поставка» и задаю минимальную цену 300 000 ₽.</p>
          <p>Покадровая запись локальной сборки. Каталог отключён от источников закупок.</p>
          <a class="button button-secondary" href="./assets/projects/catalog.webp">Открыть снимок формы ↗</a></div>
          <video controls playsinline muted preload="none" width="540" height="1120" aria-label="Настройка фильтров Tender Hunter" aria-describedby="catalog-description" poster="./assets/projects/catalog.webp" src="./assets/projects/catalog.mp4"></video>
        </section>"""
    if slug == "chistivo":
        return """<section class="tile order-review" aria-labelledby="order-title">
          <p class="eyebrow">Чистиво · работа с заказом</p><h2 id="order-title">Кто отвечает за уборку на каждом этапе</h2>
          <details open><summary>Диспетчер подтверждает заявку</summary><p>Проверяет параметры заказа и назначает исполнителя из числа тех, чьи анкеты одобрил владелец.</p></details>
          <details><summary>Исполнитель отмечает ход работ</summary><p>Принимает заказ в веб-кабинете, отмечает выезд и начало уборки. Перед сдачей заполняет чек-лист и при необходимости прикладывает фотографии.</p></details>
          <details><summary>Команда проверяет результат</summary><p>Исполнитель отправляет работу на проверку. Владелец отдельно подтверждает оплату и выплату исполнителю вручную.</p></details>
        </section>"""
    return ""


def product_case(row):
    slug, name, status, audience, scenario, architecture, service = row
    headline, context, pipeline, limitation = PRODUCT_CASES[slug]
    fmt = "bot" if service == "telegram" else service
    steps = product_steps(slug)
    related = "".join(f'<li><a href="./product-{escape(other_slug, quote=True)}.html">{escape(other_name)} ↗</a></li>'
                      for other_slug, other_name, *_ in PRODUCTS if other_slug != slug)
    return f"""<div class="product-case">
      <nav class="route-links product-back" aria-label="Навигация по кейсу"><a href="./products.html#{escape(slug, quote=True)}">← Product Lab</a><a href="./services.html#{service}">Направление разработки ↗</a></nav>
      <section class="tile lab-card product-case-hero" id="{escape(slug, quote=True)}" aria-labelledby="product-context-title">
        <div class="product-context"><p class="eyebrow">{escape(status)}</p><h2 id="product-context-title">{escape(headline)}</h2><p>{escape(context)}</p><p><strong>Для кого.</strong> {escape(audience)}</p><div class="route-links"><a class="button button-primary" href="./brief.html?format={fmt}&amp;example={escape(slug, quote=True)}#project-brief">Обсудить похожий проект →</a></div></div>
        {product_demo(slug)}
      </section>
      {case_evidence(slug)}
      <div class="tiles product-detail-grid">
        <section class="tile product-detail"><p class="eyebrow">01 / Сценарий</p><h2>Как работает продукт</h2><p>{escape(scenario)}</p><div class="lab-flow"><ol role="list">{steps}</ol></div></section>
        <section class="tile product-detail"><p class="eyebrow">02 / Инженерия</p><h2>Архитектура</h2><p>{escape(architecture)}</p><div class="product-pipeline"><p>{escape(pipeline)}</p></div></section>
        <section class="tile product-detail product-limits"><p class="eyebrow">03 / Границы кейса</p><h2>Что важно знать</h2><p>{escape(limitation)}</p><p>Описание основано на проектной документации. Реальные пользовательские данные и закрытый код не публикуются.</p></section>
      </div>
      {product_discovery(slug)}
      <section class="tile product-next"><div><p class="eyebrow">Обсудим вашу задачу</p><h2>Нужен похожий сервис?</h2><p>Бриф поможет описать требования. Стоимость и сроки определяются после уточнения объёма.</p></div><div class="route-links"><a class="button button-primary" href="./brief.html?format={fmt}&amp;example={escape(slug, quote=True)}#project-brief">Подготовить бриф →</a><a href="{TELEGRAM}">Написать в Telegram ↗</a></div></section>
      <nav class="product-related" aria-label="Другие продукты"><h2>Другие продукты</h2><ul class="route-links" role="list">{related}</ul></nav>
    </div>"""


def lab():
    links = "\n".join(f'<a href="#{escape(slug, quote=True)}">{escape(name)}</a>'
                      for slug, name, *_ in PRODUCTS)
    links += '\n<a href="./svodka.html">Сводка · демо Excel ↗</a>'
    directory = '<nav class="route-links directory" aria-label="Продукты">' + links + '</nav>'
    cards = []
    for number, (slug, name, status, audience, scenario, architecture, service) in enumerate(PRODUCTS, 1):
        steps = "".join(f'<li><span aria-hidden="true">{i:02}</span>{escape(step)}</li>'
                        for i, step in enumerate(PRODUCT_FLOWS[slug], 1))
        fmt = "bot" if service == "telegram" else service
        cards.append(f"""<article class="tile lab-card" id="{escape(slug, quote=True)}" aria-labelledby="{escape(slug, quote=True)}-title">
      {product_visual(slug)}
      <div class="lab-card-head"><p class="eyebrow">{escape(status)}</p><span class="lab-index" aria-hidden="true">{number:02}</span></div>
      <h2 id="{escape(slug, quote=True)}-title">{escape(name)}</h2><p class="lab-audience">{escape(audience)}</p>
      <p>{escape(scenario)}</p>
      <div class="lab-flow"><h3>Как это работает</h3><ol role="list">{steps}</ol><p>Схема сценария, не скриншот интерфейса.</p></div>
      <details class="lab-tech"><summary>Архитектура и технологии</summary><p>{escape(architecture)}</p></details>
      <div class="route-links lab-actions"><a class="button button-primary" href="./brief.html?format={fmt}&amp;example={escape(slug, quote=True)}#project-brief">Обсудить похожий проект <span aria-hidden="true">→</span><span class="sr-only"> — {escape(name)}</span></a><a class="lab-case-link" href="./product-{escape(slug, quote=True)}.html">Разбор продукта<span class="sr-only"> — {escape(name)}</span> ↗</a><a href="./services.html#{service}">Услуги<span class="sr-only"> — {escape(name)}</span> ↗</a><a href="{TELEGRAM}">Запросить показ<span class="sr-only"> — {escape(name)}</span> ↗</a></div>
    </article>""")
    return directory + '<div class="tiles lab-grid">' + "\n".join(cards) + "</div>"


def project_directory():
    """Index the five project cards and six Product Lab case pages by user task."""
    return """<nav class="project-directory screen-only" aria-labelledby="project-directory-title">
        <div class="project-directory-head"><p class="eyebrow">11 проектов / 4 задачи</p><h3 id="project-directory-title">Найдите близкий вам сценарий.</h3><p>Пять командных работ раскрываются ниже, ещё шесть продуктов — на отдельных страницах с описанием сценариев и ограничений.</p></div>
        <form class="project-search" role="search" aria-label="Поиск по проектам" hidden>
          <div class="project-search-field"><label for="project-search-input">Найти проект</label><input id="project-search-input" type="search" placeholder="Например, Telegram или заявки" autocomplete="off" maxlength="120" aria-controls="project-directory-results"></div>
          <div class="project-search-field"><label for="project-search-group">Направление</label><select id="project-search-group" aria-controls="project-directory-results"><option value="">Все направления</option></select></div>
          <button class="project-search-reset" type="button">Сбросить</button>
          <p class="project-search-status" role="status" aria-live="polite" aria-atomic="true">Показано 11 из 11 проектов</p>
        </form>
        <div class="project-directory-grid" id="project-directory-results">
          <section class="project-directory-group" aria-labelledby="directory-community"><p class="directory-index" aria-hidden="true">01</p><h4 id="directory-community">Сообщества и поддержка</h4><ul>
            <li data-search="StudHubMeet Telegram телеграм бот Mini App знакомства"><a href="#studmeet-project"><span><strong>StudMeet</strong><small>Анкеты, поиск и общение</small></span><span class="directory-arrow" aria-hidden="true">↓</span></a></li>
            <li data-search="Telegram телеграм бот очередь редакция модерация"><a href="#predlozhka-project"><span><strong>Предложка ФУ</strong><small>Модерация и публикации</small></span><span class="directory-arrow" aria-hidden="true">↓</span></a></li>
            <li data-search="Telegram телеграм бот поддержка обращения"><a href="./product-support.html"><span><strong>StudHubSupport</strong><small>Обращения и работа операторов</small></span><span class="directory-arrow" aria-hidden="true">↗</span></a></li>
          </ul></section>
          <section class="project-directory-group" aria-labelledby="directory-operations"><p class="directory-index" aria-hidden="true">02</p><h4 id="directory-operations">Заявки и операционные процессы</h4><ul>
            <li data-search="сайт веб web каталог заявки"><a href="./product-vexlo.html"><span><strong>Vexlo</strong><small>Каталог услуг и приём заявок</small></span><span class="directory-arrow" aria-hidden="true">↗</span></a></li>
            <li data-search="Telegram телеграм Mini App бот уборка заявки"><a href="./product-chistivo.html"><span><strong>Чистиво</strong><small>Заказы и назначение исполнителя</small></span><span class="directory-arrow" aria-hidden="true">↗</span></a></li>
            <li data-search="веб web склад учет учёт"><a href="#warehouse-project"><span><strong>Smart Warehouse</strong><small>Прототип учёта запасов</small></span><span class="directory-arrow" aria-hidden="true">↓</span></a></li>
          </ul></section>
          <section class="project-directory-group" aria-labelledby="directory-data"><p class="directory-index" aria-hidden="true">03</p><h4 id="directory-data">Данные и автоматизация</h4><ul>
            <li data-search="веб web тендеры закупки поиск фильтры"><a href="./product-tender-hunter.html"><span><strong>Tender Hunter</strong><small>Поиск и отбор закупок</small></span><span class="directory-arrow" aria-hidden="true">↗</span></a></li>
            <li data-search="AI ИИ QA тестирование автоматизация"><a href="#testops-project"><span><strong>TestOps Copilot</strong><small>Фоновая генерация тест-кейсов</small></span><span class="directory-arrow" aria-hidden="true">↓</span></a></li>
            <li data-search="Telegram телеграм автоматизация редакция"><a href="./product-studhub-editor.html"><span><strong>StudHub · редакция</strong><small>Согласование и очередь публикаций</small></span><span class="directory-arrow" aria-hidden="true">↗</span></a></li>
          </ul></section>
          <section class="project-directory-group" aria-labelledby="directory-learning"><p class="directory-index" aria-hidden="true">04</p><h4 id="directory-learning">Обучение и AI</h4><ul>
            <li data-search="веб web API backend образование"><a href="#learn-project"><span><strong>Commit to Learn</strong><small>Учебная платформа и backend</small></span><span class="directory-arrow" aria-hidden="true">↓</span></a></li>
            <li data-search="Telegram телеграм бот AI ИИ документы"><a href="./product-zadly.html"><span><strong>Zadly</strong><small>Вопросы по документам в Telegram</small></span><span class="directory-arrow" aria-hidden="true">↗</span></a></li>
          </ul></section>
        </div>
        <div class="project-search-empty" hidden><p><strong>Подходящих проектов не найдено.</strong></p><p>Попробуйте другое слово или выберите все направления.</p></div>
        <p class="project-directory-note">Собственные и командные разработки, MVP и прототипы. Статус и доступность исходников указаны в описаниях проектов.</p>
      </nav>"""


def contact_landing():
    """Distinct paths for commercial inquiries and career opportunities."""
    return """<div class="contact-landing">
      <section class="contact-landing-hero" aria-labelledby="contact-channel-title">
        <div class="contact-landing-intro"><p class="eyebrow">Прямой контакт / Telegram</p><h2 id="contact-channel-title">Обсудим вашу задачу.</h2><p>Можно начать с короткого сообщения. Расскажите, что хотите создать, улучшить или предложить — дальше определим подходящий формат сотрудничества.</p></div>
        <div class="contact-channel"><p class="contact-channel-label">Пётр Кабанов</p><p class="contact-channel-handle"><a href="https://t.me/rove63">@rove63 <span aria-hidden="true">↗</span></a></p><p class="contact-channel-location">Москва / онлайн</p><div class="contact-channel-actions"><a class="button button-primary" href="https://t.me/rove63">Написать в Telegram <span aria-hidden="true">↗</span></a><button type="button" class="copy-button contact-copy" data-copy="@rove63" data-feedback="contact-copy-status" data-success="Имя скопировано. Найдите @rove63 в Telegram." data-error="Не удалось скопировать. Используйте имя @rove63 вручную." hidden>Скопировать имя</button></div><p class="copy-feedback" id="contact-copy-status" role="status" aria-live="polite"></p></div>
      </section>
      <div class="contact-intents" aria-label="Выберите цель обращения">
        <section class="contact-intent" aria-labelledby="contact-project-title"><p class="contact-intent-index">01 / Разработка</p><h2 id="contact-project-title">Есть идея или проект?</h2><p>Сайты, Telegram-боты, Mini Apps, веб-приложения и автоматизация.</p><h3>Что полезно указать</h3><ul><li>Для кого нужен сервис и какую задачу он решает.</li><li>Какие функции важны в первой версии.</li><li>Есть ли сроки, ориентир по бюджету или макет.</li></ul><div class="contact-intent-actions"><a class="button button-primary" href="./brief.html#project-brief">Подготовить бриф <span aria-hidden="true">↗</span></a><a href="./projects.html">Посмотреть проекты <span aria-hidden="true">↗</span></a></div></section>
        <section class="contact-intent" aria-labelledby="contact-career-title"><p class="contact-intent-index">02 / Сотрудничество</p><h2 id="contact-career-title">Ищете разработчика?</h2><p>Готов обсудить вакансию, стажировку или участие в командном проекте.</p><h3>Что полезно указать</h3><ul><li>Название команды или продукта.</li><li>Задачи, предполагаемый стек и формат участия.</li><li>Условия и следующий этап знакомства.</li></ul><div class="contact-intent-actions"><a class="button button-secondary" href="./resume.html">Посмотреть резюме <span aria-hidden="true">↗</span></a><a href="https://github.com/peetkaa63">GitHub <span aria-hidden="true">↗</span></a></div></section>
      </div>
      <div role="group" class="contact-privacy" aria-label="Безопасность первого обращения"><p class="eyebrow">Важно</p><p>Для первого обращения достаточно общего описания. Не отправляйте пароли, токены, персональные данные пользователей или закрытые документы. Доступы и способ передачи материалов согласуем отдельно.</p></div>
    </div>"""


def resume_profile(skills):
    """Reuse the documented skills and present only supported project experience."""
    return """<div class="resume-layout">
      <section class="resume-overview" aria-labelledby="resume-overview-title">
        <div><p class="eyebrow">Профессиональный профиль</p><h2 id="resume-overview-title">Разработка на стыке интерфейсов, API и данных.</h2><p>Интересуюсь backend-разработкой и созданием прикладных сервисов. В командных проектах работаю с пользовательскими сценариями, интеграциями и проверкой изменений.</p></div>
        <div class="resume-contact screen-only"><p class="resume-contact-label">Связаться со мной</p><a class="button button-primary" href="https://t.me/rove63">Telegram @rove63 <span aria-hidden="true">↗</span></a><a href="https://github.com/peetkaa63">GitHub <span aria-hidden="true">↗</span></a><button type="button" class="profile-print resume-print" data-print-profile hidden>Сохранить резюме в PDF</button></div>
      </section>
      <p class="profile-print-links"><a href="https://t.me/rove63">t.me/rove63</a><a href="https://github.com/peetkaa63">github.com/peetkaa63</a></p>
      <section class="resume-experience" aria-labelledby="resume-experience-title">
        <p class="eyebrow">01 / Практика</p><h2 id="resume-experience-title">Проектный опыт</h2>
        <div class="resume-experience-list">
          <article class="resume-entry"><div><p class="resume-entry-label">Telegram / Mini App</p><h3>StudMeet</h3></div><div><p>Связывал сценарии бота, Mini App и API. Работал над анкетами и административными функциями.</p><a href="./projects/studhubmeet.html">Разбор проекта <span aria-hidden="true">↗</span><span class="sr-only"> StudMeet</span></a></div></article>
          <article class="resume-entry"><div><p class="resume-entry-label">Модерация и автоматизация</p><h3>Предложка ФУ</h3></div><div><p>Работал с очередью публикаций, модерацией и надёжностью уведомлений в Telegram.</p><a href="./projects/predlozhka-fu.html">Разбор проекта <span aria-hidden="true">↗</span><span class="sr-only"> Предложка ФУ</span></a></div></article>
          <article class="resume-entry"><div><p class="resume-entry-label">Backend / EdTech</p><h3>Commit to Learn</h3></div><div><p>Участвовал в backend-разработке командной учебной платформы. В кейсе разбираю путь запроса от маршрута до базы данных.</p><a href="./projects/commit-to-learn.html">Разбор проекта <span aria-hidden="true">↗</span><span class="sr-only"> Commit to Learn</span></a></div></article>
        </div>
        <p class="resume-evidence-note">Проектная и командная практика; не представлена как опыт работы по найму.</p>
      </section>
      <section class="resume-education" aria-labelledby="resume-education-title"><div><p class="eyebrow">02 / Образование</p><h2 id="resume-education-title">Финансовый университет</h2></div><div><p><strong>Информационная безопасность в кредитно-финансовой сфере.</strong></p><p>Профильное образование помогает учитывать контроль доступа, обработку данных и надёжность сервисов при разработке.</p></div></section>
""" + skills.replace('<h3 id="skills-title">Рабочий стек</h3>', '<h2 id="skills-title">Рабочий стек</h2>').rstrip() + '\n    </div>'


def build():
    page("services", "Услуги разработки",
         "От разработки сайта на заказ до автоматизации бизнеса. Выберите задачу, посмотрите пример и соберите бриф для оценки.", service_catalogue())
    page("products", "Product Lab",
         "Собственные и командные продукты, MVP и внутренние инструменты. Описания показывают реализованные сценарии по документации, а не гарантируют доступность публичной версии. Возможность показа обсуждается лично.", lab())
    for row in PRODUCTS:
        slug, name, _, _, scenario, *_ = row
        page(f"product-{slug}", name, scenario, product_case(row))
    projects = fragment('<section class="section container" id="projects"', '<section class="section container" id="about"')
    projects, count = re.subn(r'<nav class="project-jump-nav"[^>]*>.*?</nav>',
                              lambda _: project_directory(), projects, flags=re.S)
    if count != 1:
        raise ValueError("Expected exactly one project jump navigation")
    projects = projects.replace('<a class="button button-secondary" href="./projects.html">Каталог проектов →</a>',
                                '<a class="button button-primary" href="./brief.html">Обсудить похожий проект →</a>')
    page("projects", "Каталог проектов",
         "Командные сервисы, учебная платформа и прототипы. В каждом кейсе показываю свой вклад, архитектуру и ограничения.", projects, gallery=True)
    contact = fragment('<section class="contact-section', '</main>')
    page("brief", "Оценка стоимости и бриф",
         "Выберите функции и скопируйте черновик в Telegram. Стоимость и сроки обсудим после уточнения требований.",
         contact.replace('<details class="contact-brief">', '<details class="contact-brief" open>'))
    page("contacts", "Контакты",
         "Я Пётр Кабанов, работаю онлайн из Москвы. В Telegram можно обсудить разработку, сотрудничество или вакансию.",
         contact_landing())
    about = fragment('<section class="section container" id="about"', '<section class="contact-section')
    page("about", "Обо мне", "Я самостоятельно веду разработку и участвую в командных проектах. Здесь собрал стек, пример работы с кодом и этапы сотрудничества.", about)
    skills = fragment('<div class="skills-section', '<div class="engineering">')
    page("resume", "Пётр Кабанов · веб-разработчик",
         "Москва · Финансовый университет. Разрабатываю веб-приложения, Telegram-сервисы и API. В командных проектах работаю над серверной логикой и интеграциями.",
         resume_profile(skills))
    page("notes", "Технический блог",
         "Разборы кода из проектов. По ссылкам в материалах можно проследить, как запрос проходит через систему.",
         """<div class="tiles">
    <article class="tile"><p class="eyebrow">FastAPI · Celery</p><h2>Как отследить фоновую задачу</h2><p>Зачем TestOps Copilot возвращает идентификатор задачи и как интерфейс отличает ожидание от ошибки.</p><a class="text-link" href="./projects/testops-copilot.html#architecture">Читать разбор →</a></article>
    <article class="tile"><p class="eyebrow">Express · Prisma</p><h2>От запроса до записи курса</h2><p>Как устроены маршрут, проверка прав преподавателя и сохранение данных в Commit to Learn.</p><a class="text-link" href="./projects/commit-to-learn.html">Читать разбор →</a></article></div>""")
    urls = [re.search(r'rel="canonical" href="([^"]+)"', path.read_text(encoding="utf-8"))[1]
            for path in sorted(DOCS.rglob("*.html"))]
    entries = "\n".join(f"  <url><loc>{escape(url)}</loc></url>" for url in urls)
    (DOCS / "sitemap.xml").write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{entries}
</urlset>
""", encoding="utf-8")


if __name__ == "__main__":
    build()
