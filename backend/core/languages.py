"""Centralized Indian state & constitutional language definitions for Money-Smart Banking Tutor."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

LanguageCode = Literal[
    "en",
    "hi",
    "hinglish",
    "as",
    "bn",
    "bho",
    "brx",
    "chg",
    "doi",
    "grt",
    "gu",
    "kn",
    "ks",
    "kha",
    "trp",
    "kok",
    "mai",
    "ml",
    "mni",
    "mr",
    "lus",
    "nag",
    "ne",
    "or",
    "pa",
    "raj",
    "sa",
    "sat",
    "sd",
    "ta",
    "te",
    "tcy",
    "ur",
]


@dataclass(frozen=True)
class LanguageSpec:
    """Metadata and LLM response directive for a supported tutoring language."""

    code: LanguageCode
    name: str
    native_name: str
    regions: str
    speech_locale: str
    directive: str


LANGUAGE_SPECS: tuple[LanguageSpec, ...] = (
    LanguageSpec(
        code="en",
        name="English",
        native_name="English",
        regions="All India",
        speech_locale="en-IN",
        directive="Respond in clear, simple English.",
    ),
    LanguageSpec(
        code="hi",
        name="Hindi",
        native_name="हिन्दी",
        regions="UP, Bihar, MP, Rajasthan, Haryana, HP, Uttarakhand, Jharkhand, Chhattisgarh, Delhi",
        speech_locale="hi-IN",
        directive="Respond in simple, polite Hindi (Devanagari script) using everyday banking terms.",
    ),
    LanguageSpec(
        code="hinglish",
        name="Hinglish",
        native_name="Hinglish",
        regions="Pan-India Conversational",
        speech_locale="en-IN",
        directive=(
            "Respond in natural conversational Hinglish (Hindi written in English script) "
            "that everyday Indian bank customers easily understand."
        ),
    ),
    LanguageSpec(
        code="as",
        name="Assamese",
        native_name="অসমীয়া",
        regions="Assam",
        speech_locale="as-IN",
        directive="Respond in clear, everyday Assamese (অসমীয়া script) using simple banking terms.",
    ),
    LanguageSpec(
        code="bn",
        name="Bengali",
        native_name="বাংলা",
        regions="West Bengal, Tripura",
        speech_locale="bn-IN",
        directive="Respond in clear, polite Bengali (বাংলা script) using everyday banking terms.",
    ),
    LanguageSpec(
        code="bho",
        name="Bhojpuri",
        native_name="भोजपुरी",
        regions="Bihar, Uttar Pradesh, Jharkhand",
        speech_locale="hi-IN",
        directive="Respond in clear, friendly Bhojpuri (Devanagari script) with simple banking explanations.",
    ),
    LanguageSpec(
        code="brx",
        name="Bodo",
        native_name="बर'",
        regions="Assam",
        speech_locale="hi-IN",
        directive="Respond in clear, polite Bodo (Devanagari script) using simple everyday banking terms.",
    ),
    LanguageSpec(
        code="chg",
        name="Chhattisgarhi",
        native_name="छत्तीसगढ़ी",
        regions="Chhattisgarh",
        speech_locale="hi-IN",
        directive="Respond in clear, friendly Chhattisgarhi (Devanagari script) with simple banking explanations.",
    ),
    LanguageSpec(
        code="doi",
        name="Dogri",
        native_name="डोगरी",
        regions="Jammu & Kashmir, Himachal Pradesh",
        speech_locale="hi-IN",
        directive="Respond in clear, polite Dogri (Devanagari script) using simple banking terms.",
    ),
    LanguageSpec(
        code="grt",
        name="Garo",
        native_name="A·chik",
        regions="Meghalaya",
        speech_locale="en-IN",
        directive="Respond in clear, everyday Garo (A·chik, Latin script) using simple banking terms.",
    ),
    LanguageSpec(
        code="gu",
        name="Gujarati",
        native_name="ગુજરાતી",
        regions="Gujarat, Dadra & Nagar Haveli and Daman & Diu",
        speech_locale="gu-IN",
        directive="Respond in clear, polite Gujarati (ગુજરાતી script) using everyday banking terms.",
    ),
    LanguageSpec(
        code="kn",
        name="Kannada",
        native_name="ಕನ್ನಡ",
        regions="Karnataka",
        speech_locale="kn-IN",
        directive="Respond in clear, polite Kannada (ಕನ್ನಡ script) using everyday banking terms.",
    ),
    LanguageSpec(
        code="ks",
        name="Kashmiri",
        native_name="कॉशुर",
        regions="Jammu & Kashmir",
        speech_locale="ur-IN",
        directive="Respond in clear, polite Kashmiri using everyday banking terms.",
    ),
    LanguageSpec(
        code="kha",
        name="Khasi",
        native_name="Khasi",
        regions="Meghalaya",
        speech_locale="en-IN",
        directive="Respond in clear, everyday Khasi (Latin script) using simple banking terms.",
    ),
    LanguageSpec(
        code="trp",
        name="Kokborok",
        native_name="Kokborok",
        regions="Tripura",
        speech_locale="en-IN",
        directive="Respond in clear, everyday Kokborok (Latin script) using simple banking terms.",
    ),
    LanguageSpec(
        code="kok",
        name="Konkani",
        native_name="कोंकणी",
        regions="Goa, Coastal Karnataka & Maharashtra",
        speech_locale="mr-IN",
        directive="Respond in clear, polite Konkani (Devanagari script) using everyday banking terms.",
    ),
    LanguageSpec(
        code="mai",
        name="Maithili",
        native_name="मैथिली",
        regions="Bihar, Jharkhand",
        speech_locale="hi-IN",
        directive="Respond in clear, polite Maithili (Devanagari script) using everyday banking terms.",
    ),
    LanguageSpec(
        code="ml",
        name="Malayalam",
        native_name="മലയാളം",
        regions="Kerala, Lakshadweep",
        speech_locale="ml-IN",
        directive="Respond in clear, polite Malayalam (മലയാളം script) using everyday banking terms.",
    ),
    LanguageSpec(
        code="mni",
        name="Manipuri",
        native_name="মৈতৈলোন্",
        regions="Manipur",
        speech_locale="bn-IN",
        directive="Respond in clear, polite Manipuri (Meitei) using everyday banking terms.",
    ),
    LanguageSpec(
        code="mr",
        name="Marathi",
        native_name="मराठी",
        regions="Maharashtra",
        speech_locale="mr-IN",
        directive="Respond in clear, polite Marathi (मराठी script) using everyday banking terms.",
    ),
    LanguageSpec(
        code="lus",
        name="Mizo",
        native_name="Mizo ṭawng",
        regions="Mizoram",
        speech_locale="en-IN",
        directive="Respond in clear, everyday Mizo (Mizo ṭawng) using simple banking terms.",
    ),
    LanguageSpec(
        code="nag",
        name="Nagamese",
        native_name="Nagamese",
        regions="Nagaland",
        speech_locale="en-IN",
        directive="Respond in clear, everyday Nagamese using simple banking explanations.",
    ),
    LanguageSpec(
        code="ne",
        name="Nepali",
        native_name="नेपाली",
        regions="Sikkim, North Bengal",
        speech_locale="ne-IN",
        directive="Respond in clear, polite Nepali (नेपाली script) using everyday banking terms.",
    ),
    LanguageSpec(
        code="or",
        name="Odia",
        native_name="ଓଡ଼ିଆ",
        regions="Odisha",
        speech_locale="or-IN",
        directive="Respond in clear, polite Odia (ଓଡ଼ିଆ script) using everyday banking terms.",
    ),
    LanguageSpec(
        code="pa",
        name="Punjabi",
        native_name="ਪੰਜਾਬੀ",
        regions="Punjab, Chandigarh, Haryana",
        speech_locale="pa-IN",
        directive="Respond in clear, polite Punjabi (Gurmukhi ਪੰਜਾਬੀ script) using everyday banking terms.",
    ),
    LanguageSpec(
        code="raj",
        name="Rajasthani",
        native_name="राजस्थानी",
        regions="Rajasthan",
        speech_locale="hi-IN",
        directive="Respond in clear, friendly Rajasthani (Devanagari script) with simple banking terms.",
    ),
    LanguageSpec(
        code="sa",
        name="Sanskrit",
        native_name="संस्कृतम्",
        regions="Uttarakhand",
        speech_locale="hi-IN",
        directive="Respond in clear, simple Sanskrit (Devanagari script) explaining banking concepts simply.",
    ),
    LanguageSpec(
        code="sat",
        name="Santali",
        native_name="ᱥᱟᱱᱛᱟᱲᱤ",
        regions="Jharkhand, Odisha, West Bengal",
        speech_locale="hi-IN",
        directive="Respond in clear, simple Santali using everyday banking concepts.",
    ),
    LanguageSpec(
        code="sd",
        name="Sindhi",
        native_name="सिन्धी",
        regions="Gujarat, Maharashtra, Rajasthan",
        speech_locale="hi-IN",
        directive="Respond in clear, polite Sindhi using everyday banking terms.",
    ),
    LanguageSpec(
        code="ta",
        name="Tamil",
        native_name="தமிழ்",
        regions="Tamil Nadu, Puducherry",
        speech_locale="ta-IN",
        directive="Respond in clear, polite Tamil (தமிழ் script) using everyday banking terms.",
    ),
    LanguageSpec(
        code="te",
        name="Telugu",
        native_name="తెలుగు",
        regions="Andhra Pradesh, Telangana",
        speech_locale="te-IN",
        directive="Respond in clear, polite Telugu (తెలుగు script) using everyday banking terms.",
    ),
    LanguageSpec(
        code="tcy",
        name="Tulu",
        native_name="ತುಳು",
        regions="Coastal Karnataka, Kasaragod",
        speech_locale="kn-IN",
        directive="Respond in clear, everyday Tulu using simple banking explanations.",
    ),
    LanguageSpec(
        code="ur",
        name="Urdu",
        native_name="اردو",
        regions="Jammu & Kashmir, Telangana, UP, Bihar",
        speech_locale="ur-IN",
        directive="Respond in clear, polite Urdu (اردو script) using everyday banking terms.",
    ),
)

LANGUAGE_CODES: tuple[str, ...] = tuple(spec.code for spec in LANGUAGE_SPECS)
SUPPORTED_LANGUAGES: set[str] = set(LANGUAGE_CODES)
LANGUAGE_DIRECTIVES: dict[str, str] = {spec.code: spec.directive for spec in LANGUAGE_SPECS}


def normalize_language_code(value: str) -> str:
    """Validate and normalize a supported Indian/tutor language code."""
    normalized = value.strip().lower()
    if normalized not in SUPPORTED_LANGUAGES:
        allowed = ", ".join(LANGUAGE_CODES)
        raise ValueError(f"Preferred language must be one of: {allowed}.")
    return normalized
