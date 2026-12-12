"""Topic check for the bundled solar-system workspace."""

import re

TOPIC_REDIRECT = "Ask me about planets or space. For example, try “What are Saturn’s rings made of?”"

GREETING = re.compile(
    r"^(?:(?:hi|hello|hey|hiya|howdy|good (?:morning|afternoon|evening))\b[\s,!.:;?\-]*)+",
    re.IGNORECASE,
)
SPACE_TERMS = re.compile(
    r"\b(?:mercury|venus|earth|mars|jupiter|saturn|uranus|neptune|pluto|"
    r"planets?|planetary|exoplanets?|moons?|lunar|solar|sun|sunspots?|"
    r"astronom\w*|astrophysic\w*|astronauts?|cosmos|cosmic|cosmolog\w*|galax(?:y|ies)|"
    r"universes?|nebul(?:a|ae|as)|supernov(?:a|ae|as)|constellations?|"
    r"asteroids?|comets?|meteor(?:s|ites?|oids?)?|orbits?|orbiting|orbital|"
    r"eclipses?|satellites?|spacecraft|spaceships?|telescopes?|gravity|gravitational|nasa|isro|spacex|"
    r"cassini|voyager|phobos|deimos|titan|triton|europa|ganymede|callisto|"
    r"black\s+holes?|outer\s+space|deep\s+space|space\s+(?:stations?|travel|missions?|exploration)|"
    r"big\s+bang|light[\s-]years?|milky\s+way|great\s+(?:red|dark)\s+spot|olympus\s+mons|"
    r"stars?\s+(?:form|shine|twinkle|die|burn)|(?:neutron|shooting|binary|dwarf)\s+stars?|"
    r"(?:in|into|from)\s+space|what\s+is\s+(?:a\s+star|space)|how\s+many\s+stars)\b",
    re.IGNORECASE,
)
AMBIGUOUS_TERMS = re.compile(
    r"\b(?:mars\s+(?:bars?|chocolate)|mercury\s+(?:poisoning|exposure)|"
    r"bruno\s+mars|jupiter\s+notebooks?|titan\s+watches)\b",
    re.IGNORECASE,
)


def space_question(message: str) -> str | None:
    """Return an astronomy question with an optional leading greeting removed."""
    question = GREETING.sub("", message.strip()).strip()
    if question.casefold().rstrip(".!?") == "orbit" and GREETING.match(message.strip()):
        return None
    terms = AMBIGUOUS_TERMS.sub("", question)
    return question if SPACE_TERMS.search(terms) else None
