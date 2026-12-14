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


def page(slug, title, description, body, *, gallery=False):
    header = HOME[:HOME.index('<main')]
    header = header.replace('href="#top"', 'href="./index.html"').replace("в начало", "главная")
    for section in ("services", "projects", "about", "contact"):
        path = "contacts" if section == "contact" else section
        header = header.replace(f'href="#{section}"', f'href="./{path}.html"')
    url = BASE + slug + ".html"
    heading = escape(title) + " | PEETKAA63"
    header = re.sub(r"<title>.*?</title>", f"<title>{heading}</title>", header)
    for key, value in [("og:title", heading), ("og:description", escape(description)),
                       ("description", escape(description)), ("og:url", url)]:
        header = re.sub(f'"{key}" content="[^"]+"', f'"{key}" content="{value}"', header)
    header = header.replace(f'rel="canonical" href="{BASE}"', f'rel="canonical" href="{url}"')
    footer = fragment("<footer", "</footer>") + "</footer>"
    dialog = fragment("<dialog", "</dialog>") + "</dialog>" if gallery else ""
    html = f"""{header}<main class="inner container" id="main">
    <p class="eyebrow" id="top"><a href="./index.html">← Главная</a> / PEETKAA63</p>
    <h1>{escape(title)}</h1>
    <p class="intro">{escape(description)}</p>
    {body}
  </main>
  {footer}
  {dialog}
</body>
</html>
"""
    (DOCS / f"{slug}.html").write_text("\n".join(line.rstrip() for line in html.splitlines()) + "\n", encoding="utf-8")


EXAMPLES = {
    "vexlo": ("products.html#vexlo", "Vexlo"),
    "zadly": ("products.html#zadly", "Zadly"),
    "learn": ("projects/commit-to-learn.html", "Commit to Learn"),
    "post": ("projects/predlozhka-fu.html", "Предложка ФУ · Telegram"),
    "meet": ("projects/studhubmeet.html", "StudHubMeet"),
    "qa": ("projects/testops-copilot.html", "TestOps Copilot"),
}


def service_catalogue():
    links, cards = [], []
    for number, item in enumerate(SERVICES, 1):
        path, example = EXAMPLES[item.example]
        fmt = "bot" if item.slug == "telegram" else item.slug
        links.append(f'<a href="#{item.slug}">{escape(item.title)}</a>')
        price = ""
        if item.approved_from_rub is not None:
            if type(item.approved_from_rub) is not int or item.approved_from_rub <= 0:
                raise ValueError(item.slug)
            price = f"<p>От {item.approved_from_rub:,} ₽</p>".replace(",", " ")
        cards.append(f"""<article class="tile" id="{item.slug}">
      <p class="eyebrow">{number:02} / <a href="./{path}">{example} ↗</a></p>
      <h2>{escape(item.title)}</h2>
      <p>{escape(item.task)}</p>
      <p><strong>Возможный состав.</strong> {escape(item.scope)}</p>
      <p><strong>Этапы.</strong> {escape(item.steps)}</p>
      <p><strong>Результат.</strong> {escape(item.result)}</p>
      {price}
      <details><summary>{escape(item.question)}</summary><p>{escape(item.answer)}</p></details>
      <details><summary>Как узнать стоимость?</summary><p>Заполните бриф и пришлите его в Telegram. Для оценки уточним объём, сроки и внешние зависимости.</p></details>
      <div class="route-links"><a class="button button-primary" href="./brief.html?format={fmt}#project-brief">Обсудить проект →</a><a href="{TELEGRAM}">Telegram ↗</a></div>
    </article>""")
    return '<nav class="route-links directory" aria-label="Направления">' + "\n".join(links) + '</nav><div class="tiles">' + "\n".join(cards) + '</div>'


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


def lab():
    links = "\n".join(f'<a href="#{escape(slug, quote=True)}">{escape(name)}</a>'
                      for slug, name, *_ in PRODUCTS)
    directory = '<nav class="route-links directory" aria-label="Продукты">' + links + '</nav>'
    cards = []
    for number, (slug, name, status, audience, scenario, architecture, service) in enumerate(PRODUCTS, 1):
        steps = "".join(f'<li><span aria-hidden="true">{i:02}</span>{escape(step)}</li>'
                        for i, step in enumerate(PRODUCT_FLOWS[slug], 1))
        fmt = "bot" if service == "telegram" else service
        cards.append(f"""<article class="tile lab-card" id="{escape(slug, quote=True)}">
      <div class="lab-card-head"><p class="eyebrow">{escape(status)}</p><span class="lab-index" aria-hidden="true">{number:02}</span></div>
      <h2>{escape(name)}</h2><p class="lab-audience">{escape(audience)}</p>
      <p>{escape(scenario)}</p>
      <div class="lab-flow"><h3>Как это работает</h3><ol>{steps}</ol><p>Схема сценария, не скриншот интерфейса.</p></div>
      <details class="lab-tech"><summary>Архитектура и технологии</summary><p>{escape(architecture)}</p></details>
      <div class="route-links lab-actions"><a class="button button-primary" href="./brief.html?format={fmt}#project-brief">Обсудить похожий проект <span aria-hidden="true">→</span><span class="sr-only"> — {escape(name)}</span></a><a href="./services.html#{service}">Услуги<span class="sr-only"> — {escape(name)}</span> ↗</a><a href="{TELEGRAM}">Запросить показ<span class="sr-only"> — {escape(name)}</span> ↗</a></div>
    </article>""")
    return directory + '<div class="tiles lab-grid">' + "\n".join(cards) + "</div>"


def build():
    page("services", "Услуги разработки",
         "От разработки сайта на заказ до автоматизации бизнеса. Выберите задачу, посмотрите пример и соберите бриф для оценки.", service_catalogue())
    page("products", "Product Lab",
         "Собственные и командные продукты, MVP и внутренние инструменты. Описания показывают реализованные сценарии по документации, а не гарантируют доступность публичной версии. Возможность показа обсуждается лично.", lab())
    projects = fragment('<section class="section container" id="projects"', '<section class="section container" id="about"')
    projects = projects.replace('<a class="button button-secondary" href="./projects.html">Каталог проектов →</a>',
                                '<a class="button button-primary" href="./brief.html">Обсудить похожий проект →</a>')
    page("projects", "Каталог проектов",
         "Командные сервисы, учебная платформа и прототипы. В каждом кейсе показываю свой вклад, архитектуру и ограничения.", projects, gallery=True)
    contact = fragment('<section class="contact-section', '</main>')
    page("brief", "Оценка стоимости и бриф",
         "Выберите функции и скопируйте черновик в Telegram. Стоимость и сроки обсудим после уточнения требований.",
         contact.replace('<details class="contact-brief">', '<details class="contact-brief" open>'))
    page("contacts", "Контакты",
         "Я Пётр, работаю онлайн из Москвы. В Telegram можно обсудить разработку, сотрудничество или вакансию.",
         """<div class="tiles">
    <section class="tile"><h2>Для заказчиков</h2><p>Расскажите, кто будет пользоваться продуктом и какую задачу нужно решить. Если есть макет, пригодится ссылка без закрытых данных.</p>
    <div class="route-links"><a class="button button-primary" href="https://t.me/rove63">Написать @rove63 ↗</a><a href="./brief.html">Собрать бриф →</a></div></section>
    <section class="tile"><h2>Для работодателей</h2><p>Буду рад узнать о продукте, задачах разработчика и формате работы.</p>
    <div class="route-links"><a href="./resume.html">Резюме →</a><a href="https://github.com/peetkaa63">GitHub ↗</a><a href="https://t.me/rove63">Telegram ↗</a></div></section></div>""")
    about = fragment('<section class="section container" id="about"', '<section class="contact-section')
    page("about", "Обо мне", "Я самостоятельно веду разработку и участвую в командных проектах. Здесь собрал стек, пример работы с кодом и этапы сотрудничества.", about)
    skills = fragment('<div class="skills-section', '<div class="engineering">')
    page("resume", "Пётр · веб-разработчик",
         "Москва · Финансовый университет. Разрабатываю веб-приложения, Telegram-сервисы и API. В командных проектах работаю над серверной логикой и интеграциями.",
         """<div class="route-links"><a href="https://t.me/rove63">Telegram @rove63 ↗</a><a href="https://github.com/peetkaa63">GitHub ↗</a></div>
    <p class="profile-print-links">t.me/rove63 · github.com/peetkaa63</p>
    <h2>Проектный опыт</h2><div class="tiles">
    <section class="tile"><h3><a href="./projects/studhubmeet.html">StudHubMeet ↗</a></h3><p>Связывал сценарии бота, Mini App и API. Работал над анкетами и административными функциями.</p></section>
    <section class="tile"><h3><a href="./projects/predlozhka-fu.html">Предложка ФУ ↗</a></h3><p>Работал с очередью публикаций, модерацией и надёжностью уведомлений в Telegram.</p></section>
    <section class="tile"><h3><a href="./projects/commit-to-learn.html">Commit to Learn ↗</a></h3><p>Участвовал в backend-разработке командной учебной платформы. В кейсе разбираю путь запроса от маршрута до базы данных.</p></section></div>""" + skills.replace('<h3 id="skills-title">Рабочий стек</h3>', '<h2 id="skills-title">Рабочий стек</h2>'))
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
