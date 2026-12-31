export const LANGUAGE_OPTIONS = [
  { value: "en", label: "English", speechLocale: "en-IN" },
  { value: "hi", label: "Hindi (हिन्दी)", speechLocale: "hi-IN" },
  { value: "hinglish", label: "Hinglish", speechLocale: "en-IN" },
  { value: "as", label: "Assamese (অসমীয়া) — Assam", speechLocale: "as-IN" },
  { value: "bn", label: "Bengali (বাংলা) — West Bengal, Tripura", speechLocale: "bn-IN" },
  { value: "bho", label: "Bhojpuri (भोजपुरी) — Bihar, UP, Jharkhand", speechLocale: "hi-IN" },
  { value: "brx", label: "Bodo (बर') — Assam", speechLocale: "hi-IN" },
  { value: "chg", label: "Chhattisgarhi (छत्तीसगढ़ी) — Chhattisgarh", speechLocale: "hi-IN" },
  { value: "doi", label: "Dogri (डोगरी) — Jammu & Kashmir, HP", speechLocale: "hi-IN" },
  { value: "grt", label: "Garo (A·chik) — Meghalaya", speechLocale: "en-IN" },
  { value: "gu", label: "Gujarati (ગુજરાતી) — Gujarat", speechLocale: "gu-IN" },
  { value: "kn", label: "Kannada (ಕನ್ನಡ) — Karnataka", speechLocale: "kn-IN" },
  { value: "ks", label: "Kashmiri (कॉशुर) — Jammu & Kashmir", speechLocale: "ur-IN" },
  { value: "kha", label: "Khasi — Meghalaya", speechLocale: "en-IN" },
  { value: "trp", label: "Kokborok — Tripura", speechLocale: "en-IN" },
  { value: "kok", label: "Konkani (कोंकणी) — Goa", speechLocale: "mr-IN" },
  { value: "mai", label: "Maithili (मैथिली) — Bihar, Jharkhand", speechLocale: "hi-IN" },
  { value: "ml", label: "Malayalam (മലയാളം) — Kerala", speechLocale: "ml-IN" },
  { value: "mni", label: "Manipuri (মৈতৈলোন্) — Manipur", speechLocale: "bn-IN" },
  { value: "mr", label: "Marathi (मराठी) — Maharashtra", speechLocale: "mr-IN" },
  { value: "lus", label: "Mizo (Mizo ṭawng) — Mizoram", speechLocale: "en-IN" },
  { value: "nag", label: "Nagamese — Nagaland", speechLocale: "en-IN" },
  { value: "ne", label: "Nepali (नेपाली) — Sikkim", speechLocale: "ne-IN" },
  { value: "or", label: "Odia (ଓଡ଼ିଆ) — Odisha", speechLocale: "or-IN" },
  { value: "pa", label: "Punjabi (ਪੰਜਾਬੀ) — Punjab, Chandigarh", speechLocale: "pa-IN" },
  { value: "raj", label: "Rajasthani (राजस्थानी) — Rajasthan", speechLocale: "hi-IN" },
  { value: "sa", label: "Sanskrit (संस्कृतम्) — Uttarakhand", speechLocale: "hi-IN" },
  { value: "sat", label: "Santali (ᱥᱟᱱᱛᱟᱲᱤ) — Jharkhand, Odisha", speechLocale: "hi-IN" },
  { value: "sd", label: "Sindhi (सिन्धी) — Gujarat, Maharashtra", speechLocale: "hi-IN" },
  { value: "ta", label: "Tamil (தமிழ்) — Tamil Nadu", speechLocale: "ta-IN" },
  { value: "te", label: "Telugu (తెలుగు) — Andhra Pradesh, Telangana", speechLocale: "te-IN" },
  { value: "tcy", label: "Tulu (ತುಳು) — Coastal Karnataka", speechLocale: "kn-IN" },
  { value: "ur", label: "Urdu (اردو) — J&K, Telangana, UP, Bihar", speechLocale: "ur-IN" },
];

export function getLanguageLabel(code) {
  return LANGUAGE_OPTIONS.find((item) => item.value === code)?.label ?? code;
}

export function getSpeechLocale(code) {
  return LANGUAGE_OPTIONS.find((item) => item.value === code)?.speechLocale ?? "en-IN";
}
