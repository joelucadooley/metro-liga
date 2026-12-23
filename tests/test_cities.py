"""Each city's page, cut down to the parts the scraper looks at.
Run with: python -m unittest discover tests"""

import json
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from cities import barcelona, bilbao, granada, madrid, malaga, palma, sevilla, valencia
from cities.common import Busy, Unreadable, judge


def severities(readings):
    return {line: reading["severity"] for line, reading in readings.items()}


# ── Barcelona ────────────────────────────────────────────────────────────────

def tmb_line(name, code, traffic, stations=""):
    return f"""<li class="network__lines-item estado_metro_linea_{code}">
      <div class="network__lines-item-link" data-line="{name}">
        <span class="line__name">{name[:2]}</span><span class="line__suffix">{name[2:]}</span></div>
      <div class="line-status__block acc-block1--{code}"><h2 class="line-status__title">Traffic</h2>{traffic}</div>
      <div class="line-status__block acc-block2--{code}"><h2 class="line-status__title">Stations</h2>{stations}</div></li>"""


def tmb_page(now="", upcoming="", clock="23:20 22/12/2026"):
    return f"""<span id="current_date">{clock}</span>
      <div id="network__lines-panel-vigents"><ul>{now}</ul></div>
      <div id="network__lines-panel-proxim"><ul>{upcoming}</ul></div>"""


NORMAL = '<p class="line-status__status">Normal service</p>'
LIFT_OUT = """<p class="line-status__status">Disruption</p>
  <h3 class="line-status__subtitle">Can Peixauet</h3>
  <div class="line-status__subtitle-container">
    <p class="line-status__content">From <b>30/11/2026</b> to <b>03/01/2027</b></p>
    <p class="line-status__content">Escales fora de servei</p>
    <p class="line-status__content">The elevator at Can Peixauet station will be out of service.Use another.</p></div>"""


class Barcelona(unittest.TestCase):
    def test_lines_that_are_not_listed_are_clear(self):
        self.assertEqual(set(severities(barcelona.parse(tmb_page())).values()), {"clear"})

    def test_half_loaded_page_is_not_a_shutdown(self):
        empty = "".join(tmb_line(n, i, "") for i, n in enumerate(barcelona.LINES))
        with self.assertRaises(Unreadable):
            barcelona.parse(tmb_page(empty, clock=""))

    def test_l9_north_is_read_even_though_its_name_is_split_in_two(self):
        reading = barcelona.parse(tmb_page(tmb_line("L9N", 94, NORMAL, LIFT_OUT)))["L9N"]
        self.assertEqual(reading["severity"], "minor")
        self.assertEqual(reading["description"],
                         "Can Peixauet: The elevator at Can Peixauet station will be out of service")

    def test_anything_but_normal_traffic_is_an_incident(self):
        for status in ("Partial Service", "Service stopped", "Disruption", "Line stopped"):
            page = tmb_page(tmb_line("L1", 1, f'<p class="line-status__status">{status}</p>', LIFT_OUT))
            self.assertEqual(severities(barcelona.parse(page))["L1"], "incident", status)

    def test_an_incident_shows_the_reason_if_there_is_one(self):
        def shown(notice):
            traffic = f"""<p class="line-status__status">Partial Service</p>
              <p class="line-status__content">{notice}</p>"""
            return barcelona.parse(tmb_page(tmb_line("L4", 4, traffic)))["L4"]["description"]
        self.assertEqual(shown("Part service"), "Partial Service")
        self.assertEqual(shown("No trains between Verdaguer and Bogatell."),
                         "Partial Service: No trains between Verdaguer and Bogatell.")

    def test_no_information_is_not_an_incident(self):
        page = tmb_page(tmb_line("L1", 1, '<p class="line-status__status">Info not available</p>'))
        self.assertEqual(severities(barcelona.parse(page))["L1"], "unknown")

    def test_upcoming_works_do_not_count_yet(self):
        page = tmb_page(upcoming=tmb_line("L2", 2, NORMAL, LIFT_OUT))
        self.assertEqual(severities(barcelona.parse(page))["L2"], "clear")


# ── Madrid ───────────────────────────────────────────────────────────────────

def madrid_station(name, lifts="green", broken=(), extra=""):
    icons = "".join(f'<p class="text__info-estacion text__info-estacion--tit-icon">{b}</p>' for b in broken)
    return f"""<li class="list-line__element accordion-item"><a class="accordion-title">{name}</a>
      <p class="text__info-estacion text__info-estacion--incidencias color--{lifts}-state">Lifts and Escalators Status</p>
      <p class="text__info-estacion text__info-estacion--tit-icon">Defibrillator</p>
      <div class="box__incidencias">{icons}</div>{extra}</li>"""


def madrid_page(stations, state="green", text="Normal traffic", reason=""):
    return f"""<div class="box__line-left"><h2 class="tit__line-state state--{state}">{text}</h2></div>
      {reason}<ul>{stations}</ul>"""


class Madrid(unittest.TestCase):
    def test_a_missing_page_is_not_a_clear_line(self):
        with self.assertRaises(Unreadable):
            madrid.parse("<title>Page not found | Metro de Madrid</title><p>metro line search</p>")

    def test_line_6_and_12_use_their_real_addresses(self):
        self.assertEqual(madrid.PAGES["L6"], "linea-6-circular")
        self.assertEqual(madrid.PAGES["L12"], "linea-12-metrosur")

    def test_clear(self):
        self.assertEqual(madrid.parse(madrid_page(madrid_station("Sol")))["severity"], "clear")

    def test_broken_lifts_and_closed_stations(self):
        page = madrid_page(
            madrid_station("Sol") + madrid_station("Begoña", "red", ["Escalators", "Walkways", "Escalators"])
            + madrid_station("Cuzco", extra='<p class="text__info-estacion">Station Closed</p>'))
        reading = madrid.parse(page)
        self.assertEqual(reading["severity"], "minor")
        self.assertEqual(reading["description"],
                         "Begoña: escalators, walkways out of service · Cuzco: closed")

    def test_no_service(self):
        reason = """<div class="box__incidencias box__incidencias--state--red"><div class="text__incidencia">
          <p>Service suspended on Line 10 between Nuevos Ministerios and Cuzco.<br/>A replacement bus runs.</p></div></div>"""
        reading = madrid.parse(madrid_page(madrid_station("Sol", "red", ["Lifts"]), "red", "No service", reason))
        self.assertEqual(reading["severity"], "incident")
        self.assertEqual(reading["description"],
                         "Service suspended on Line 10 between Nuevos Ministerios and Cuzco.")


# ── Valencia ─────────────────────────────────────────────────────────────────

def badges(*lines):
    return "".join(f'<span class="linea linea-{n}"><img alt="Línea {n}"></span>' for n in lines)


def notice(category, title, *lines):
    return f"""<li class="lista-avisos__item" data-categoria="{category}">
      <h2 class="aviso-title">{title}</h2>{badges(*lines)}</li>"""


def notices_page(items):
    return f'<ul class="lista-avisos js-lista-avisos-circulacion">{items}</ul>'


NOTHING = """<li class="lista-avisos__item lista-avisos__item--empty">
  <h2 class="aviso-title">There are currently no traffic incidents</h2></li>"""


def lifts_page(*faults):
    sections = "".join(f"""<section class="linea--aviso-accesibilidad"><p>Station</p>
      <p class="js-acciones-estacion">{station}</p>{badges(*lines)}
      <div class="nombre-estacion"><span>Elevator failure {where}</span></div></section>"""
                       for station, lines, where in faults)
    return f'<article><section class="post_content">{sections}</section></article>'


class Valencia(unittest.TestCase):
    def read(self, items=NOTHING, *faults):
        return valencia.combine(valencia.parse_notices(notices_page(items)),
                                valencia.parse_lifts(lifts_page(*faults)))

    def test_trams_are_not_in_the_league(self):
        self.assertEqual(valencia.LINES, ["L1", "L2", "L3", "L5", "L7", "L9"])

    def test_clear(self):
        self.assertEqual(set(severities(self.read()).values()), {"clear"})

    def test_notices_that_have_not_loaded(self):
        with self.assertRaises(Unreadable):
            valencia.parse_notices(notices_page(""))

    def test_delays_count_for_the_lines_they_name(self):
        readings = self.read(notice("incidencia", "Trains are running late. Sorry for the inconvenience.", 1, 2))
        self.assertEqual([l for l, s in severities(readings).items() if s == "incident"], ["L1", "L2"])

    def test_a_weather_warning_alone_is_not_an_incident(self):
        for text in ("Yellow-level wind warning on the coast", "Orange rain warning. Expect possible delays"):
            warning = notice("alerta_meteorologica", text, *range(1, 11))
            self.assertEqual(set(severities(self.read(warning)).values()), {"clear"})
        stopped = notice("alerta_meteorologica", "Service suspended because of the rain", *range(1, 11))
        self.assertEqual(set(severities(self.read(stopped)).values()), {"incident"})

    def test_a_lift_only_counts_for_the_lines_at_that_station(self):
        # Used to go to L3, because the platform's destination mentions the airport.
        readings = self.read(NOTHING, ("Alameda", [5, 7, 9], "Andén destino Aeroport / Riba-roja"),
                             ("Jesús", [1, 2, 7], ""))
        self.assertEqual(severities(readings), {
            "L1": "minor", "L2": "minor", "L3": "clear", "L5": "minor", "L7": "minor", "L9": "minor"})
        self.assertEqual(readings["L7"]["description"],
                         "Alameda: lift out of service (Andén destino Aeroport / Riba-roja) · "
                         "Jesús: lift out of service")

    def test_several_notices_inside_one_section(self):
        page = """<article><section class="post_content"><section class="linea--aviso-accesibilidad">
          <p class="js-acciones-estacion">Colón</p>""" + badges(3) + """<div class="nombre-estacion">Elevator failure</div>
          <p class="js-acciones-estacion">Jesús</p>""" + badges(1) + """<div class="nombre-estacion">Elevator failure</div>
          </section></section></article>"""
        self.assertEqual(valencia.parse_lifts(page),
                         [({"L3"}, "Colón: lift out of service"), ({"L1"}, "Jesús: lift out of service")])


# ── Segunda ──────────────────────────────────────────────────────────────────

NOW = datetime(2026, 12, 23, 11, 0, tzinfo=timezone.utc)  # midday in Spain


class Sevilla(unittest.TestCase):
    # The operator's list of stations, with the number each one has. There's no 16.
    NUMBERS = dict(zip(["CE", *sevilla.STATIONS, "OQ"], [*range(16), *range(17, 22)]))

    def station_shown(self, link, fixed=False):
        """What the operator's page does with a link: takes the station's place in the
        list, then looks for the station with that number."""
        if fixed:
            return link
        place = list(self.NUMBERS).index(link)
        return next((code for code, number in self.NUMBERS.items() if number == place), None)

    def lap(self, memory, when, broken=(), silent=(), fixed=False):
        """One turn for every link. `broken` is {"NE": ["AS01"]}."""
        for _ in sevilla.LINKS:
            code = self.station_shown(sevilla.next_link(memory), fixed)
            if code in silent or code not in sevilla.STATIONS:
                continue
            answer = [{"AcrEstacion": code, "Dispositivo": d, "Label": sevilla.STATIONS[code],
                       "Valor": "false" if d in dict(broken).get(code, ()) else "true"}
                      for d in ("AS01", "AS02", "ES01", "ES02")]
            sevilla.remember(memory, code, sevilla.parse_lifts(answer), when)

    def test_incident_feed(self):
        self.assertEqual(sevilla.parse_incident({"count": 0, "results": []}), (None, None))
        kind, text = sevilla.parse_incident({"results": [{"incidencia": "<p>Servicio interrumpido entre Nervión y Gran Plaza</p>"}]})
        self.assertEqual((kind, text), ("incident", "Servicio interrumpido entre Nervión y Gran Plaza"))
        with self.assertRaises(Unreadable):
            sevilla.parse_incident({"error": "invalid_token"})

    def test_stations_take_turns(self):
        memory = {}
        first_lap = [sevilla.next_link(memory) for _ in sevilla.LINKS]
        self.assertEqual(first_lap, sevilla.LINKS)
        self.assertEqual(sevilla.next_link(memory), first_lap[0])

    def test_every_station_is_reached_even_though_the_links_are_off_by_one(self):
        self.assertEqual(self.station_shown("CQ"), "UP")  # as seen on the site, 24 Dec 2026
        for fixed in (False, True):  # and it keeps working if they fix it
            memory = {}
            self.lap(memory, NOW, fixed=fixed)
            self.assertEqual(set(memory["stations"]), set(sevilla.STATIONS))

    def test_the_answer_says_which_station_it_is(self):
        self.assertEqual(sevilla.station_in("https://www.metro-sevilla.es/api/proxy/estados-tce/UP/"), "UP")

    def test_a_lift_has_to_be_out_two_turns_running(self):
        memory = {}
        self.lap(memory, NOW, {"NE": ["AS01"]})
        self.assertEqual(sevilla.combine((None, None), memory, NOW)["severity"], "clear")
        self.lap(memory, NOW + timedelta(hours=2), {"NE": ["AS01", "ES02"], "GP": ["AS02"]})
        reading = sevilla.combine((None, None), memory, NOW + timedelta(hours=2))
        self.assertEqual((reading["severity"], reading["description"]),
                         ("minor", "Nervión: lift out of service"))

    def test_the_day_does_not_count_until_most_stations_are_known(self):
        memory = {}
        sevilla.remember(memory, sevilla.next_link(memory), {"AS01": True}, NOW)
        self.assertEqual(sevilla.combine((None, None), memory, NOW)["counts"], False)
        self.lap(memory, NOW)
        self.assertNotIn("counts", sevilla.combine((None, None), memory, NOW))

    def test_one_silent_station_does_not_matter_but_most_of_them_do(self):
        memory = {}
        for hour in (0, 2, 4):
            self.lap(memory, NOW + timedelta(hours=hour), silent=("NE",))
        self.assertEqual(sevilla.combine((None, None), memory, NOW + timedelta(hours=4))["severity"], "clear")
        with self.assertRaises(Unreadable):  # nothing has answered since yesterday
            sevilla.combine((None, None), memory, NOW + timedelta(hours=24))

    def test_an_incident_counts_whatever_the_lifts_say(self):
        self.assertEqual(sevilla.combine(("incident", "Servicio suspendido"), {}, NOW)["severity"], "incident")

    def test_lifts_switched_off_are_not_faults(self):
        memory, off = {}, {code: ["AS01", "AS02"] for code in sevilla.STATIONS}
        self.lap(memory, NOW, off)
        self.lap(memory, NOW + timedelta(hours=2), off)
        with self.assertRaises(Unreadable):
            sevilla.combine((None, None), memory, NOW + timedelta(hours=2))

    def test_slows_down_when_the_site_asks(self):
        class Answer:
            status = 429
        with self.assertRaises(Busy):
            sevilla.body_of(Answer, "the incident feed")
        Answer.status = 500
        with self.assertRaises(Unreadable):
            sevilla.body_of(Answer, "the incident feed")

    def test_devices_the_operator_ignores(self):
        answer = [{"AcrEstacion": "JB", "Dispositivo": "AS03", "Valor": "false"},
                  {"AcrEstacion": "JB", "Dispositivo": "AS01", "Valor": "false"}]
        self.assertEqual(sevilla.parse_lifts(answer), {"AS01": False})


class Bilbao(unittest.TestCase):
    def read(self, *notices):
        full = [{"is_published": "1", "publish_start_date": "2026-12-22 10:30:16", "publish_end_date": "",
                 "finished_at": "", **n} for n in notices]
        return bilbao.parse(json.dumps({"data": full}), NOW)

    def test_clear(self):
        self.assertEqual(set(severities(self.read()).values()), {"clear"})

    def test_the_station_decides_the_line(self):
        lift = {"title_en": "Platform lift at Urbinaga towards Kabiezes is out of service.", "type": "elevator_issue"}
        self.assertEqual(severities(self.read(lift)), {"BIL_L1": "clear", "BIL_L2": "minor"})
        stairs = {"title_en": "Stairs\u00a0Ercilla-Eliptikoa are out of service.", "type": "entrance_issue"}
        self.assertEqual(severities(self.read(stairs)), {"BIL_L1": "minor", "BIL_L2": "minor"})
        trunk = {"title_en": "Platform lift at Abando towards Plentzia is out of service.", "type": "elevator_issue"}
        self.assertEqual(bilbao.lines_for(trunk["title_en"]), ["BIL_L1", "BIL_L2"])

    def test_every_station_the_operator_lists_has_a_line(self):
        for name in ("Peñota", "San Mamés", "Zazpikaleak/Casco Viejo", "Gurutzeta/Cruces", "Ariz", "Eliptikoa"):
            self.assertTrue(any(bilbao.plain(name).find(s) >= 0 for s in bilbao.STATIONS), name)

    def test_service_incidents(self):
        stop = {"title_en": "Service interrupted between Areeta and Algorta", "type": "service_issue"}
        self.assertEqual(severities(self.read(stop)), {"BIL_L1": "incident", "BIL_L2": "clear"})
        late = {"title_en": "Delays of 10 minutes across the network", "type": "service_issue"}
        self.assertEqual(set(severities(self.read(late)).values()), {"incident"})

    def test_notices_that_do_not_apply_now(self):
        lift = {"title_en": "Lift at Abando is out of service.", "type": "elevator_issue"}
        for change in ({"publish_start_date": "2026-12-24 06:00:00"}, {"publish_end_date": "2026-12-20 06:00:00"},
                       {"finished_at": "2026-12-22 18:00:00"}, {"is_published": "0"}):
            self.assertEqual(set(severities(self.read({**lift, **change})).values()), {"clear"}, change)
        extra = {"title_en": "Special service for the match: trains all night", "type": "Update_special_service"}
        self.assertEqual(set(severities(self.read(extra)).values()), {"clear"})


class Granada(unittest.TestCase):
    def board(self, empty=()):
        rows = "".join(f"""<tr><td>Stop {n}</td>""" + "".join(
            f'<td class="HRdato">{"-" if n in empty or n == 26 else str(n % 9) + chr(39)}</td>' for _ in range(4)) + "</tr>"
            for n in range(1, 27))
        return granada.parse(f'<table class="tablahorarios"><tr><th>Parada</th></tr>{rows}</table>')

    def test_trams_at_every_stop(self):
        self.assertEqual(granada.judge_board(self.board())["severity"], "clear")

    def test_one_or_two_empty_stops_are_normal(self):
        self.assertEqual(granada.judge_board(self.board(empty=(7, 8)))["severity"], "clear")

    def test_a_stretch_without_trams(self):
        reading = granada.judge_board(self.board(empty=range(10, 15)))
        self.assertEqual((reading["severity"], reading["description"]),
                         ("incident", "No trams showing between Stop 10 and Stop 14"))

    def test_empty_stops_at_closing_time_are_not_an_incident(self):
        late = granada.judge_board(self.board(empty=range(1, 27)), open_now=False)
        self.assertEqual(late["severity"], "closed")
        self.assertEqual(granada.judge_board(self.board(), open_now=False)["severity"], "clear")

    def test_an_empty_or_missing_board_tells_us_nothing(self):
        with self.assertRaises(Unreadable):
            granada.judge_board(self.board(empty=range(1, 27)))
        with self.assertRaises(Unreadable):
            granada.parse("<p>Próximos metros por parada</p>")


def m1_page(symbol="", text=""):
    image = f'<img src="/o/ctm-global-css/img/{symbol}">' if symbol else ""
    return f"""<a href="https://www.tib.org/c/portal/login?p_l_id=linia/M1">Sign in User area</a>
      <div class="ctm-line-detail-header-info"><h1>Palma - UIB - ParcBit</h1><div class="ctm-line-icons">{image}</div></div>
      <div class="ctm-line-detail-alerts"><span class="notice-info-body">{text}</span></div>"""


class Palma(unittest.TestCase):
    def test_clear(self):
        self.assertEqual(palma.parse(m1_page())["severity"], "clear")

    def test_alert_and_notice(self):
        self.assertEqual(palma.parse(m1_page("ALERTA.svg", "Servei interromput")),
                         {"severity": "incident", "description": "Servei interromput"})
        self.assertEqual(palma.parse(m1_page("warning.svg", "Ascensor d'UIB fora de servei"))["severity"], "minor")

    def test_page_that_has_not_loaded(self):
        with self.assertRaises(Unreadable):
            palma.parse('<a href="/login">Sign in User area</a>')


class Malaga(unittest.TestCase):
    def test_never_counts_as_a_clean_day(self):
        self.assertEqual(set(severities(malaga.read()).values()), {"unknown"})


class Notices(unittest.TestCase):
    def test_what_plain_words_mean(self):
        for text, meaning in {
            "Los trenes circulan con retraso. Disculpen las molestias.": "incident",
            "Service suspended on line 3 between Benimaclet and Rafelbunyol": "incident",
            "Servicio interrumpido en L1": "incident",
            "Interrupción del servicio por avería": "incident",
            "Servei interromput entre Son Sardina i UIB": "incident",
            "Retards a la línia M1": "incident",
            "Escales mecàniques fora de servei": "minor",
            "Nou horari de Nadal": None,
            "Circulación restablecida en L1": None,
            "Service on line 1 has been restored": None,
            "Service interrupted. It will be restored at 18:00": "incident",
            "Ascensor fuera de servicio en Nervión": "minor",
            "San Bernardo station is closed": "minor",
            "Horario especial de Navidad": None,
            "Refuerzo de trenes por el partido": None,
        }.items():
            self.assertEqual(judge(text), meaning, text)


if __name__ == "__main__":
    unittest.main()
