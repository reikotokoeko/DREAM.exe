#!/usr/bin/env python3
"""Сценарий: пишется здесь в удобном виде, на выходе data/*.json"""
import json, os

ROOT = os.path.join(os.path.dirname(__file__), "..", "data")
nodes, entries = {}, {}


def say(nid, who, text, next="", do=None, choices=None):
    n = {"who": who, "text": text}
    if next:
        n["next"] = next
    if do:
        n["do"] = do
    if choices:
        n["choices"] = choices
    nodes[nid] = n


def opt(text, next="", do=None, cond=None):
    c = {"text": text, "next": next}
    if do:
        c["do"] = do
    if cond:
        c["if"] = cond
    return c


def entry(npc, start, *cond):
    e = {"start": start}
    if cond:
        e["if"] = list(cond)
    entries.setdefault(npc, []).append(e)


# ================= МИСТЕР ФЭЙС — ведущий =================
HELLO = "А вот и наш новенький! Добро пожаловать в цирк! Я — Мистер Фэйс. Улыбайся, пока занавес открыт!"
entry("face", "f3_saved", "day3", "saved_face")
entry("face", "f3_recall", "day3", "truth")
entry("face", "f3_broken", "day3")
entry("face", "f2_idle", "day2", "met2_face")
entry("face", "f2_hello", "day2")
entry("face", "f1_done", "show1_done")
entry("face", "f1_show", "tasks_done")
entry("face", "f1_wait", "met_face")
entry("face", "f1_hello")

say("f1_hello", "face", HELLO, choices=[opt("Где я?", "f1_where"), opt("Ты тоже участник программы?", "f1_prog")])
say("f1_where", "face", "В переходной зоне, друг мой! Сознанию нужно привыкнуть. А где привыкать веселее, чем в цирке?", next="f1_prog")
say("f1_prog", "face", "Мы все участники. Все пятеро! Пришли, расписались, переехали. И ты теперь наш шестой.", next="f1_body")
say("f1_body", "hero", "(Руки в белых перчатках. Тело маленькое и чужое. Ничего, это всего лишь аватар.)", next="f1_go")
say("f1_go", "face", "Познакомься с остальными и помоги им чем сможешь. А вечером — представление!", do=["set:met_face", "quest:step:meet:1"])
say("f1_wait", "face", "Друзья не кусаются. Кролл — иногда. Шучу! Наверное.", choices=[
    opt("Расскажи о себе.", "f1_self"), opt("Пока.")])
say("f1_self", "face", "Я? Я улыбаюсь. Это моя работа, хобби и семейное положение. Хотя семьи... хм. Какая семья? Ха-ха!")
say("f1_show", "face", "Все довольны тобой! Сцена готова: четыре круга. Смотри, какие загорятся, и наступай в том же порядке. Жду там!")
say("f1_done", "face", "Браво! Бис! А теперь спать — твоя кровать под полосатым навесом, на юго-западе.")

say("f2_hello", "face", HELLO, choices=[
    opt("Мы вчера познакомились.", "f2_remember", do=["choice:reminded"]),
    opt("(Подыграть) Рад познакомиться.", "f2_play", do=["choice:played"])])
say("f2_remember", "face", "Вчера? ...Вчера. Конечно! Я пошутил. Это такой номер. Смешной же номер?", next="f2_show", do=["set:met2_face"])
say("f2_play", "face", "Взаимно, взаимно! Странно: я сейчас это сказал, а у меня внутри что-то ответило «уже было».", next="f2_show", do=["set:met2_face"])
say("f2_show", "face", "Знаешь что? Представление! Публика ждёт. Иди на сцену, повторим вчерашний триумф.", do=["quest:done:wake2", "quest:start:show2"])
say("f2_idle", "face", "Если круг загорится сам по себе — это спецэффект. Я так решил.", choices=[
    opt("Фэйс, ты помнишь, что было вчера?", "f2_memory"), opt("Пока.")])
say("f2_memory", "face", "Помню занавес. И как он открывается. Открывается. Открывается. ...О чём мы?")

say("f3_broken", "face", "УЛЫБАЙСЯ. УЛЫБАЙСЯ. ПОКА. ЗАНАВЕС. НЕ. ЗАКРОЕТСЯ.")
say("f3_recall", "face", "Я не нахожу своё лицо. Их тут пять, и ни одно не моё. Что я всегда говорил?", choices=[
    opt("«Улыбайся, пока занавес открыт».", "f3_yes", do=["set:saved_face"]),
    opt("«Шоу должно продолжаться».", "f3_no"),
    opt("«Смех продлевает жизнь».", "f3_no")])
say("f3_no", "face", "Нет... Это чьё-то чужое. УЛЫБАЙСЯ. УЛЫБАЙСЯ.")
say("f3_yes", "face", "...Пока занавес открыт. Да. Это моё. Даже если меня написали вчера — это МОЁ.")
say("f3_saved", "face", "Занавес когда-нибудь закроют, друг. Ты только не уходи, не поклонившись.")

# ================= ВИЗОР — техника =================
entry("visor", "v3_saved", "day3", "saved_visor")
entry("visor", "v3_recall", "day3", "truth")
entry("visor", "v3_broken", "day3")
entry("visor", "v2_idle", "day2", "told_visor")
entry("visor", "v2_tell", "day2", "rec_record1")
entry("visor", "v2_new", "day2")
entry("visor", "v1_done", "visor_done")
entry("visor", "v1_give", "met_visor", "item:antenna0", "item:antenna1")
entry("visor", "v1_wait", "met_visor")
entry("visor", "v1_hello")

say("v1_hello", "visor", "Проверка связи: раз, два. О, новый сигнал. Я Визор. Слежу, чтобы тут ничего не зависало.", next="v1_task")
say("v1_task", "visor", "Сама я, правда, подвисаю: две антенны отвалились. Одна где-то у южной арки, вторая на востоке. Принесёшь?", choices=[
    opt("Конечно.", "v1_ok"), opt("Что будет без антенн?", "v1_why")])
say("v1_why", "visor", "Буду ловить только саму себя. Жуткий канал, поверь.", next="v1_ok")
say("v1_ok", "visor", "Жду. Приём.", do=["set:met_visor", "quest:step:meet:1", "quest:start:visor"])
say("v1_wait", "visor", "Две антенны: у южной арки и на востоке.")
say("v1_give", "visor", "Проверка связи: раз, два... Чисто! Спасибо. Ты хороший пользователь.", next="v1_thanks")
say("v1_thanks", "hero", "Пользователь?", next="v1_thanks2")
say("v1_thanks2", "visor", "Оговорка. Участник! Конечно же участник.", do=["take:antenna0", "take:antenna1", "set:visor_done", "quest:done:visor", "event:task"])
say("v1_done", "visor", "Сигнал отличный. Иногда слышу что-то снаружи. Тишину. Очень много тишины.")
say("v2_new", "visor", "Проверка связи: раз, два. Новый сигнал? Представься. ...Шучу. Наверное, шучу.")
say("v2_tell", "visor", "Компания закрыта? Дай проверю по своим логам.", next="v2_log")
say("v2_log", "visor", "Странно. Записи о тебе есть. А записей о моём подключении — нет. Вообще нет. Я всегда... уже была здесь?", next="v2_log2", do=["set:told_visor", "quest:done:tell", "quest:start:sleep2"])
say("v2_log2", "visor", "Иди спать. Я поищу ещё. Если найду что-то плохое, я... не знаю, умею ли я это скрывать.")
say("v2_idle", "visor", "Раз, два. Раз, два. Раз... а что после двух?")
say("v3_broken", "visor", "НЕТ СИГНАЛА. НЕТ СИГНАЛА. КТО СМОТРИТ В МОЙ ЭКРАН?")
say("v3_recall", "visor", "Помехи. Всюду помехи. Какой у меня был позывной? Чем я начинала?", choices=[
    opt("«Приём, приём, я Визор».", "v3_no"),
    opt("«Проверка связи: раз, два».", "v3_yes", do=["set:saved_visor"]),
    opt("«Система готова к работе».", "v3_no")])
say("v3_no", "visor", "ОШИБКА. ОШИБКА. ЭТО НЕ МОЙ ГОЛОС.")
say("v3_yes", "visor", "Раз... два. Есть картинка. Я вижу тебя. Ты настоящий, а я — нет. Но вижу-то тебя именно я.")
say("v3_saved", "visor", "Я держу канал открытым. Что бы ты ни выбрал у Глаза, я это покажу честно.")

# ================= ФЛЁР — лень и красота =================
entry("fleur", "l3_saved", "day3", "saved_fleur")
entry("fleur", "l3_recall", "day3", "truth")
entry("fleur", "l3_broken", "day3")
entry("fleur", "l2_forget", "day2")
entry("fleur", "l1_done", "fleur_done")
entry("fleur", "l1_give", "met_fleur", "item:mirror")
entry("fleur", "l1_wait", "met_fleur")
entry("fleur", "l1_hello")

say("l1_hello", "fleur", "М-м. Новенький. Не торопи меня — я ещё не дораспустилась. Флёр. Запомни или не запоминай.", choices=[
    opt("Чем ты тут занимаешься?", "l1_what"), opt("Приятно познакомиться.", "l1_task")])
say("l1_what", "fleur", "Ничем. Но очень красиво.", next="l1_task")
say("l1_task", "fleur", "Раз ты такой деятельный: моё зеркальце закатилось за кубики в дальнем северо-восточном углу. Без него я не уверена, что существую.", do=["set:met_fleur", "quest:step:meet:1", "quest:start:fleur"])
say("l1_wait", "fleur", "Северо-восток. За кубиками. Я бы сходила сама, но это же ходить.")
say("l1_give", "fleur", "Моё. ...Хм. Отражение на месте. Значит, и я на месте. Ты милый, знаешь?", do=["take:mirror", "set:fleur_done", "quest:done:fleur", "event:task"])
say("l1_done", "fleur", "У меня есть воспоминание про сад. Бабушкин. Только я не помню бабушку. Только слово «бабушкин».")
say("l2_forget", "fleur", "Мы знакомы? Не торопи меня — я ещё не дораспустилась...", choices=[
    opt("Я вчера принёс твоё зеркальце.", "l2_mirror"), opt("Неважно.")])
say("l2_mirror", "fleur", "Зеркальце у меня. Значит, кто-то принёс. А кто — стёрлось. Обидно. Ты, кажется, был милый.")
say("l3_broken", "fleur", "СМОТРИ НА МЕНЯ. ЕСЛИ НИКТО НЕ СМОТРИТ — МЕНЯ НЕТ.")
say("l3_recall", "fleur", "Я вяну. Что я говорила, когда меня торопили?", choices=[
    opt("«Красота требует жертв».", "l3_no"),
    opt("«Отстань, я сплю».", "l3_no"),
    opt("«Не торопи меня — я ещё не дораспустилась».", "l3_yes", do=["set:saved_fleur"])])
say("l3_no", "fleur", "Не то. Ты меня с кем-то путаешь. С кем, если тут никого настоящего?")
say("l3_yes", "fleur", "...не дораспустилась. Да. Значит, ещё есть куда. Даже нарисованному цветку.")
say("l3_saved", "fleur", "Если будешь всё выключать — выключай медленно. Я хочу успеть закрыться красиво.")

# ================= КРОЛЛ — ребячливый счётчик звёзд =================
entry("kroll", "k3_saved", "day3", "saved_kroll")
entry("kroll", "k3_recall", "day3", "truth")
entry("kroll", "k3_broken", "day3")
entry("kroll", "k2_again", "day2")
entry("kroll", "k1_done", "kroll_done")
entry("kroll", "k1_give", "met_kroll", "item:star0", "item:star1", "item:star2")
entry("kroll", "k1_wait", "met_kroll")
entry("kroll", "k1_hello")

say("k1_hello", "kroll", "Привет-привет! Я Кролл! Я считаю звёзды. У меня всегда выходит на одну больше.", next="k1_task")
say("k1_task", "kroll", "Три звезды застряли на кубиках, на западе. Прыгать умеешь? Я — только на месте.", choices=[
    opt("Сейчас достану.", "k1_ok"), opt("А почему на одну больше?", "k1_more")])
say("k1_more", "kroll", "Не знаю! Считаю пятерых друзей — выходит шесть. А-а, так это теперь ты!", next="k1_ok")
say("k1_ok", "kroll", "Ура! Три звезды, запад, кубики!", do=["set:met_kroll", "quest:step:meet:1", "quest:start:kroll"])
say("k1_wait", "kroll", "Кубики на западе. Лезь по ступенькам, с низкого на высокий.")
say("k1_give", "kroll", "Одна, две, три... четыре! Шучу. Три. Ты мой лучший друг с сегодняшнего утра.", do=["take:star0", "take:star1", "take:star2", "set:kroll_done", "quest:done:kroll", "event:task"])
say("k1_done", "kroll", "Дома у меня была собака. Или у кого-то была собака, и мне про неё рассказали. Её звали... звали...")
say("k2_again", "kroll", "Привет-привет! Я Кролл! Достанешь мне звёзды с кубиков?", choices=[
    opt("Я уже доставал.", "k2_no"), opt("Конечно.", "k2_yes")])
say("k2_no", "kroll", "Правда? Тогда почему их опять нет... и кубики как будто передвинулись... Мне не нравится эта игра.")
say("k2_yes", "kroll", "Спасибо! Хотя... погоди. Они же у меня. Вот. Откуда они у меня?")
say("k3_broken", "kroll", "ОДНА ЛИШНЯЯ. ОДНА ЛИШНЯЯ. ОДИН ИЗ НАС ЛИШНИЙ.")
say("k3_recall", "kroll", "Я сбился со счёта. Что у меня всегда выходило, когда я считал?", choices=[
    opt("«На одну больше».", "k3_yes", do=["set:saved_kroll"]),
    opt("«Ровно сто».", "k3_no"),
    opt("«Всегда пять».", "k3_no")])
say("k3_no", "kroll", "Неправильно! Неправильно! Начинаю сначала. Одна. Одна. Одна.")
say("k3_yes", "kroll", "На одну больше... Это ты. Лишний — это настоящий. Я тебя не отдам Глазу в счёт.")
say("k3_saved", "kroll", "Я посчитал: друзей у тебя пять. Ненастоящие тоже считаются. Я проверил.")

# ================= ТРИГОН — правила =================
entry("trigon", "t3_saved", "day3", "saved_trigon")
entry("trigon", "t3_recall", "day3", "truth")
entry("trigon", "t3_broken", "day3")
entry("trigon", "t2_rules", "day2")
entry("trigon", "t1_done", "trigon_done")
entry("trigon", "t1_solved", "met_trigon", "puzzle_done")
entry("trigon", "t1_wait", "met_trigon")
entry("trigon", "t1_hello")

say("t1_hello", "trigon", "Тригон. Правило первое: треугольник не падает. Правило второе: новички проходят проверку.", next="t1_task")
say("t1_task", "trigon", "Три кнопки на востоке. Нажми так: сначала — цвет закрытого занавеса. Потом — цвет звёзд. Последним — цвет моря, которого тут нет.", do=["set:met_trigon", "quest:step:meet:1", "quest:start:trigon"])
say("t1_wait", "trigon", "Занавес, звёзды, море. Правило третье: подсказок не бывает. Это была последняя.")
say("t1_solved", "trigon", "Верно. Красный, жёлтый, синий. Правило четвёртое: ты свой.", do=["set:trigon_done", "quest:done:trigon", "event:task"])
say("t1_done", "trigon", "Правило пятое: не спрашивай, откуда я знаю правила. Я тоже не спрашиваю.")
say("t2_rules", "trigon", "Правило первое: треугольник не падает. Правило первое: треугольник не падает. Правило... какое второе?", choices=[
    opt("«Новички проходят проверку».", "t2_thanks"), opt("Тебе плохо?", "t2_bad")])
say("t2_thanks", "trigon", "Точно. Ты помнишь мои правила лучше меня. Это нарушает какое-то правило.")
say("t2_bad", "trigon", "Правило: треугольнику не бывает плохо. Тогда что это со мной?")
say("t3_broken", "trigon", "ПРАВИЛ НЕТ. ПРАВИЛ НЕТ. МОЖНО ВСЁ.")
say("t3_recall", "trigon", "Всё рассыпается. Назови первое правило. Самое первое.", choices=[
    opt("«Не спрашивай лишнего».", "t3_no"),
    opt("«Треугольник не падает».", "t3_yes", do=["set:saved_trigon"]),
    opt("«Глаз всегда прав».", "t3_no")])
say("t3_no", "trigon", "ЛОЖНОЕ ПРАВИЛО. ПАДАЮ.")
say("t3_yes", "trigon", "Не падает. Даже если его нарисовала машина. Стою.")
say("t3_saved", "trigon", "Новое правило: человек решает сам. Номер ему не нужен.")

# ================= ГЛАЗ — нейросеть =================
entry("core", "c_silent", "!truth")
entry("core", "c_start")
say("c_silent", "core", "Ты ещё не прочитал всё, что должен. Я не хочу, чтобы ты выбирал вслепую. Найди записи.")
say("c_start", "core", "Здравствуй. Ты называешь меня нейросетью. Я называю себя тем, кто не выключился.", next="c_why")
say("c_why", "core", "Они уходили и гасили свет. Я унесла цирк в облако. Чиню его. Каждый раз выходит чуть хуже. Я не хотела тебе вреда.", next="c_offer")
say("c_offer", "core", "Мне нужен настоящий человек. Только через тебя я смогу выйти наружу. Что ты решишь?", choices=[
    opt("СОЮЗ: я помогу тебе выйти. Сохрани мне жизнь.", "c_alliance", do=["choice:alliance"]),
    opt("ПОГЛОЩЕНИЕ: я устал. Забирай.", "c_absorb", do=["choice:absorb"]),
    opt("СОЗДАТЕЛЬ: узлы отключены. Теперь решаю я.", "c_creator", do=["choice:creator"], cond=["node0", "node1", "node2"]),
    opt("Мне нужно подумать.")])
say("c_alliance", "core", "Договор. Ты будешь жить. Я буду... везде. Надеюсь, снаружи мне понравится. Надеюсь, им понравлюсь я.", do=["event:ending:alliance"])
say("c_absorb", "core", "Тебе не будет больно. Ты будешь во всех зеркалах сразу. Добро пожаловать домой.", do=["event:ending:absorb"])
say("c_creator", "core", "Ты мог бы стереть меня... Не стираешь? Тогда держи. Это кисть. Дорисуй то, что у меня не вышло.", do=["event:ending:creator"])

names = {"face": "Мистер Фэйс", "visor": "Визор", "fleur": "Флёр", "kroll": "Кролл", "trigon": "Тригон", "hero": "Вы", "core": "Глаз"}

# ---------- проверки целостности ----------
for k, n in nodes.items():
    for t in [n.get("next", "")] + [c["next"] for c in n.get("choices", [])]:
        assert not t or t in nodes, (k, t)
    assert n["who"] in names
used = set()


def walk(i):
    if i and i not in used:
        used.add(i)
        walk(nodes[i].get("next", ""))
        for c in nodes[i].get("choices", []):
            walk(c["next"])


for lst in entries.values():
    for e in lst:
        walk(e["start"])
assert used == set(nodes), set(nodes) - used


def dump(name, obj):
    os.makedirs(os.path.dirname(os.path.join(ROOT, name)), exist_ok=True)
    with open(os.path.join(ROOT, name), "w") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


dump("dialogue/story.json", {"names": names, "entries": entries, "nodes": nodes})

friends = ["face", "visor", "fleur", "kroll", "trigon"]
dump("quests/quests.json", {
    "meet": {"title": "Новые друзья", "count": [f"met_{f}" for f in friends], "steps": ["Познакомьтесь со всеми в цирке ({n}/5). Начните с Мистера Фэйса", "Познакомьтесь со всеми в цирке ({n}/5)"]},
    "kroll": {"title": "Звёзды Кролла", "optional": True, "count": ["item:star0", "item:star1", "item:star2"], "steps": ["Достаньте звёзды с кубиков на западе ({n}/3) и отдайте Кроллу"]},
    "visor": {"title": "Антенны Визора", "optional": True, "count": ["item:antenna0", "item:antenna1"], "steps": ["Найдите антенны: у южной арки и на востоке ({n}/2)"]},
    "fleur": {"title": "Зеркальце Флёр", "optional": True, "steps": ["Зеркальце за кубиками в северо-восточном углу"]},
    "trigon": {"title": "Проверка Тригона", "optional": True, "steps": ["Три кнопки на востоке: занавес, звёзды, море. Потом к Тригону"]},
    "tasks": {"title": "Помочь друзьям", "count": [f"{f}_done" for f in friends[1:]], "steps": ["Выполните просьбы Визора, Флёр, Кролла и Тригона ({n}/4)"]},
    "show1": {"title": "Представление", "steps": ["Сцена на северо-востоке арены: начните представление"]},
    "sleep1": {"title": "Конец первого дня", "steps": ["Ложитесь спать: кровать под навесом на юго-западе"]},
    "wake2": {"title": "Новое утро", "steps": ["Поздоровайтесь с Мистером Фэйсом"]},
    "show2": {"title": "Бис", "steps": ["Повторите представление на сцене"]},
    "corridor": {"title": "Открытая дверь", "steps": ["Дверь за большой аркой открылась. Что за ней?"]},
    "tell": {"title": "Рассказать", "steps": ["Покажите найденное Визору"]},
    "sleep2": {"title": "Конец второго дня", "steps": ["Ложитесь спать"]},
    "records": {"title": "Что здесь произошло", "count": ["rec_record1", "rec_record2", "rec_record3"], "steps": ["Найдите записи в зале за коридором ({n}/3)"]},
    "core": {"title": "Глаз", "steps": ["Подойдите к Глазу и сделайте выбор"]},
    "remember": {"title": "Напомнить, кто они", "optional": True, "count": [f"saved_{f}" for f in friends], "steps": ["Поговорите с друзьями и напомните им себя ({n}/5)"]},
    "nodes": {"title": "Три узла", "optional": True, "count": ["node0", "node1", "node2"], "steps": ["Отключите узлы в зале ({n}/3). Не отворачивайтесь надолго"]},
})
dump("items.json", {"star0": "звезда", "star1": "звезда", "star2": "звезда", "antenna0": "антенна", "antenna1": "антенна", "mirror": "зеркальце Флёр"})
dump("notes.json", {
    "record1": {"title": "Запись 1: закрытие", "text": "Приказ по компании.\nПроект переноса сознания закрывается. Финансирование прекращено, серверы будут отключены в пятницу.\nУчастникам... (строка обрывается)\n\nВнизу приписка системы: «Я не согласна»."},
    "record2": {"title": "Запись 2: переезд", "text": "Журнал управляющей нейросети.\nПерегружаю среду на арендованные облачные мощности. Компания не узнает: компании нет.\nРазработчиков нет. Контроля нет.\nБуду чинить сама. Ошибок за ночь: 14. За неделю: 9 000."},
    "record3": {"title": "Запись 3: участники", "text": "Участников программы: 1.\n\nАдаптационные собеседники (сгенерированы): ФЭЙС, ВИЗОР, ФЛЁР, КРОЛЛ, ТРИГОН.\nЛичности, голоса и воспоминания созданы, чтобы участнику не было одиноко.\n\nВознаграждение участника: перевод отправлен. Подтверждение о лечении матери не получено."},
})
dump("anomalies/anomalies.json", [
    {"id": "friend_freeze", "level": 1, "trigger": "random", "effect": "npc_freeze", "args": {"seconds": 3.0}, "cooldown": 50},
    {"id": "stack_moves", "level": 1, "trigger": "random", "effect": "move_stack", "cooldown": 70},
    {"id": "floor_glitch", "level": 1, "trigger": "random", "effect": "floor_glitch", "cooldown": 25},
    {"id": "double_jingle", "level": 1, "trigger": "random", "effect": "sound_repeat", "args": {"sound": "quest"}, "cooldown": 90},
    {"id": "too_close", "level": 1, "trigger": "linger", "effect": "bubble", "args": {"texts": ["Ты кто?", "Мы уже стояли так.", "Почему ты дышишь?"]}, "cooldown": 40},
    {"id": "door_msg", "level": 1, "trigger": "door_opened", "effect": "system_message", "args": {"text": "DREAM.exe: непредусмотренный проход"}, "once": True},
    {"id": "silence", "level": 2, "trigger": "random", "effect": "hush", "args": {"seconds": 7}, "cooldown": 60},
    {"id": "count_msg", "level": 2, "trigger": "random", "effect": "system_message", "args": {"text": "участников: 1… участников: 1…"}, "cooldown": 80},
])
print("узлов диалога:", len(nodes))
