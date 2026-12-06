import uuid
from datetime import UTC, datetime
from itertools import pairwise
from zoneinfo import ZoneInfo

import pytest

from inbox_api.agent.checks import check_draft
from inbox_api.agent.fake import ScriptedProvider
from inbox_api.agent.tools import Citation, RunContext
from inbox_api.domain.chunking import chunks


def ctx(evidence: list[str] | None = None, retrieved: dict[str, str] | None = None) -> RunContext:
    context = RunContext(
        tenant_id=uuid.uuid4(),
        tz=ZoneInfo("Europe/Madrid"),
        now=datetime(2030, 1, 7, 9, tzinfo=UTC),
        provider=ScriptedProvider(),
    )
    context.evidence.extend(evidence or [])
    context.retrieved.update(retrieved or {})
    return context


SERVICES = '[{"name": "Corte", "price": "18,50 €"}, {"name": "Tinte", "price": "40 €"}]'
SLOTS = '{"free_starts": {"2030-01-08": ["09:30 Ana", "17:00 Javi"]}}'


@pytest.mark.parametrize(
    "reply",
    [
        "El corte cuesta 18,50 € y el tinte 40 euros.",
        "El corte cuesta 18.50€.",
        "Te propongo el martes a las 17:00.",
        "Te propongo el martes a las 9:30.",
        "Te propongo el martes a las 17h.",
        "Hola, Lucía. ¿Qué servicio te interesa?",
    ],
)
def test_facts_from_the_tools_pass(reply: str) -> None:
    assert check_draft(ctx([SERVICES, SLOTS]), reply, []) == []


@pytest.mark.parametrize(
    ("reply", "problem"),
    [
        ("El corte cuesta 15 €.", "«15 €»"),
        ("El tinte cuesta 4 euros.", "«4 euros»"),  # 4 is not 40
        ("El corte cuesta 18,05 €.", "«18,05 €»"),
        ("Te propongo a las 18:00.", "«18:00»"),
        ("Te propongo a las 7:00.", "«7:00»"),  # 17:00 does not cover 7:00
    ],
)
def test_invented_prices_and_times_are_flagged(reply: str, problem: str) -> None:
    problems = check_draft(ctx([SERVICES, SLOTS]), reply, [])

    assert len(problems) == 1
    assert problem in problems[0]


def test_a_price_from_a_cited_note_passes() -> None:
    note = "El aparcamiento cuesta 2 € la hora en el parking de la plaza."
    context = ctx(retrieved={"c1": note})

    cited = check_draft(
        context, "Aparcar cuesta 2 € la hora.", [Citation(chunk_id="c1", quote="2 € la hora")]
    )
    uncited = check_draft(context, "Aparcar cuesta 2 € la hora.", [])

    assert cited == []
    assert uncited != []  # the note was retrieved but not cited


def test_citations_must_be_retrieved_and_quoted_exactly() -> None:
    context = ctx(retrieved={"c1": "Cerramos los festivos nacionales."})

    unknown = check_draft(
        context, "Cerramos los festivos.", [Citation(chunk_id="c9", quote="festivos")]
    )
    misquoted = check_draft(
        context, "Cerramos los festivos.", [Citation(chunk_id="c1", quote="abrimos los festivos")]
    )
    good = check_draft(
        context,
        "Cerramos los festivos.",
        [Citation(chunk_id="c1", quote="los festivos  NACIONALES")],
    )

    assert unknown == ["Cita un texto que no se consultó en esta respuesta."]
    assert misquoted == ["Una cita no coincide con el texto del negocio."]
    assert good == []


# --------------------------------------------------------------- chunking


def test_short_notes_are_one_chunk() -> None:
    assert chunks("Abrimos de 10 a 14.") == ["Abrimos de 10 a 14."]


def test_long_notes_are_split_near_the_target_with_overlap() -> None:
    paragraphs = [f"Párrafo {n}. " + "palabra " * 60 for n in range(10)]
    pieces = chunks("\n\n".join(paragraphs), target=800, overlap=100)

    assert len(pieces) > 3
    assert all(len(p) <= 800 + 100 for p in pieces)
    # Every paragraph's start survives somewhere.
    assert all(any(f"Párrafo {n}." in p for p in pieces) for n in range(10))
    # Consecutive pieces share some words.
    assert all(set(a.split()[-5:]) & set(b.split()[:20]) for a, b in pairwise(pieces))


def test_a_single_huge_paragraph_is_still_split() -> None:
    pieces = chunks("x" * 2000, target=800)

    assert [len(p) for p in pieces][:2] == [800, 800]


def test_headings_start_new_blocks() -> None:
    text = "# Precios\nCorte 18 €\n# Aparcamiento\nEn la plaza."

    assert chunks(text, target=30, overlap=0) == [
        "# Precios\nCorte 18 €",
        "# Aparcamiento\nEn la plaza.",
    ]


def test_the_app_url_loses_its_trailing_slash(monkeypatch: pytest.MonkeyPatch) -> None:
    from inbox_api.settings import Settings

    monkeypatch.setenv("BETTER_AUTH_URL", "https://inbox-agent.example/")
    monkeypatch.setenv("DATABASE_URL", "postgresql://x@localhost/x")

    assert Settings().app_url == "https://inbox-agent.example"  # type: ignore[call-arg]


@pytest.mark.parametrize(
    ("written", "sent"),
    [
        ('A dos minutos andando" (n1). ¡Te esperamos!', 'A dos minutos andando". ¡Te esperamos!'),
        ("Cuesta 18 € [s1] y hay hueco.", "Cuesta 18 € y hay hueco."),
        ("Ver notas (n1, n2).", "Ver notas."),
        ("El local n1 de la calle (no es un id).", "El local n1 de la calle (no es un id)."),
    ],
)
def test_internal_ids_never_reach_the_customer(written: str, sent: str) -> None:
    from inbox_api.agent.loop import strip_internal_ids

    assert strip_internal_ids(written) == sent


@pytest.mark.parametrize(
    ("message", "language"),
    [
        ("Hi! How much is a haircut, and where can I park?", "English"),
        ("Hola, ¿cuánto cuesta un corte? ¿Tenéis hueco mañana?", "Spanish"),
        ("Bonjour, combien coûte une coupe ?", None),
        ("ok", None),
        ("Yes, 17:00 works for me", "English"),
        ("Sí, a las 17:00 me va bien", "Spanish"),
    ],
)
def test_the_customers_language_is_told_to_the_model(message: str, language: str | None) -> None:
    from inbox_api.agent.loop import customer_language

    assert customer_language(message) == language


def test_opening_hours_are_no_evidence_for_a_price() -> None:
    hours = ctx(["Monday 10:00-12:00; Sunday closed"])

    problems = check_draft(hours, "Abrimos a las 10:00 y el corte cuesta 12 €.", [])

    assert problems == ["El precio «12 €» no sale de los datos del negocio."]
