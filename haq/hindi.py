"""Turns Hindi script into words the reader knows. A word list, not a translator: names pass through as written.

The user's own message is always kept and shown. Only the reader sees this version.
"""

import re
import unicodedata

# Longer phrases first, so "नहीं मिले" is not read as "not" and then something else
_PHRASES = [
    (r"(?:नहीं|नही)\s+निकल\S*", "no cash"),
    (r"(?:नहीं|नही|न)\s+(?:मिल[ेाी]?|मिला|मिली|पहु[ंँ]च\S*|आ[एयई]\S*|गए|गया|जमा\s+हु\S*)", "not received"),
    (r"(?:कट|काट)\s*(?:गए|गया|गई|गयी|लिए|लिया|ली|चुके)(?:\s+(?:हैं|है|गए|गया|गई))*", "debited"),
    (r"डेबिट(?:\s+(?:हो|कर|की|किए|किया|दी|दिए))*(?:\s+(?:गए|गया|गई|गयी))?", "debited"),
    (r"(?:काट|कट)\s+(?:दी|दिया|दिए)?\s*(?:जाएगी|जाएगा|जायेगी|जायेगा)", "disconnected"),
    (r"(?:बंद|ब्लॉक)\s+(?:हो|कर\s+दिया)\s*(?:जाएगा|जाएगी|जायेगा|जायेगी)", "blocked"),
    (r"(?:असफल|विफल|फेल|फ़ेल)(?:\s+(?:हो|रहा|रही))*(?:\s+(?:गया|गई|गयी|गए))?", "failed"),
    (r"(?:जमा|क्रेडिट|प्राप्त)(?:\s+(?:हो|कर|किए|किया|की|दिए|दिया))*\s+(?:गए|गया|गई|गयी|चुका|चुकी|चुके)", "credited"),
    (r"वापस\s+(?:मिल|आ|हो)\s*(?:गए|गया|गई|चुक\S+)", "refund credited"),
    (r"वापस\s+(?:कर|भेज)\S*(?:\s+(?:दें|दो|दीजिए|दे))?", "wapas return"),
    (r"(?:शुरू|आरंभ|जारी)\s+(?:किया|कर|हो)\s*(?:गया|दिया|चुका)?", "initiated"),
    (r"(\d+)\s*(?:कार्य|वर्किंग)\s*दिव\S*", r"within \1 working days"),
    (r"(\d+)\s*(?:दिनों|दिन)\s*(?:में|के\s+(?:अंदर|भीतर))?", r"within \1 days"),
    (r"(\d[\d-]*\d(?:\s+\S+(?:\s+\d{4})?)?)\s+तक", r"by \1"),
    (r"गलती\s+से", "by mistake"),
    (r"(?:आपके|आपको|आपकी|आपका)\s+(?=(?:नंबर|खाते|फोन|फ़ोन|यूपीआई))", "to your "),
    (r"(?:क्लिक|टैप)\s+कर\S*", "click"),
    (r"कॉल\s+कर\S*|फ[ोो]न\s+कर\S*|संपर्क\s+कर\S*", "call"),
    (r"(?:न|मत|नहीं)\s+(?:बताए[ंँ]?|बताना|दें|दे|साझा\s+कर\S*|शेयर\s+कर\S*|मांग\S*|माँग\S*)", "never share"),
    (r"(?:बताए[ंँ]?|बताइए|बता\s+दें|साझा\s+कर\S*|शेयर\s+कर\S*)", "batao"),
    (r"(?:डाले[ंँ]?|डालिए|दर्ज\s+कर\S*)", "daalo"),
    (r"(?:जीत[ेीा]?|जीते)(?:\s+(?:है|हैं|गए))?", "won"),
    (r"केवल|सिर्फ|सिर्फ़", "only"),
    (r"नहीं\s+तो", "otherwise"),
    (r"नहीं|नही", "not"),
]
_WORDS = {
    "₹": "₹", "रु": "Rs", "रू": "Rs", "रुपये": "rupees", "रुपए": "rupees", "रूपये": "rupees", "रुपया": "rupees", "रुपयों": "rupees",
    "लाख": "lakh", "करोड़": "crore", "हजार": "thousand", "हज़ार": "thousand", "यूपीआई": "UPI", "युपीआई": "UPI", "फोनपे": "PhonePe",
    "फ़ोनपे": "PhonePe", "गूगलपे": "GPay", "जीपे": "GPay", "पेटीएम": "Paytm", "क्यूआर": "QR", "आईएमपीएस": "IMPS", "एटीएम": "ATM",
    "पिन": "PIN", "ओटीपी": "OTP", "केवाईसी": "KYC", "लिंक": "link", "अपडेट": "update", "पैसे": "paise", "पैसा": "paise", "राशि": "amount",
    "रकम": "amount", "बैलेंस": "balance", "भेजे": "sent", "भेजा": "sent", "भेजी": "sent", "भेजने": "transfer", "ट्रांसफर": "transfer",
    "दिए": "paid", "दिये": "paid", "भुगतान": "payment", "पेमेंट": "payment", "लेनदेन": "transaction", "ट्रांजैक्शन": "transaction",
    "ट्रांजेक्शन": "transaction", "सफल": "successful", "लंबित": "pending", "पेंडिंग": "pending", "अटक": "stuck", "अटके": "stuck",
    "अटका": "stuck", "रिफंड": "refund", "रिफ़ंड": "refund", "धनवापसी": "refund", "ऑर्डर": "order", "आर्डर": "order", "संदर्भ": "Ref",
    "रेफरेंस": "Ref", "दुकान": "shop", "दुकानदार": "shop", "बिजली": "electricity", "बिल": "bill", "गैस": "gas", "रिचार्ज": "recharge",
    "टिकट": "ticket", "बुकिंग": "booking", "होटल": "hotel", "किराया": "rent", "नकद": "cash", "कैश": "cash", "निकला": "came", "भाई": "bhai",
    "बहन": "sister", "दोस्त": "friend", "माँ": "mother", "मां": "mother", "मम्मी": "mother", "पापा": "papa", "पिता": "father",
    "पिताजी": "father", "पत्नी": "wife", "पति": "husband", "बेटे": "son", "बेटी": "daughter", "मकान मालिक": "landlord", "कल": "yesterday",
    "आज": "today", "जनवरी": "January", "फरवरी": "February", "मार्च": "March", "अप्रैल": "April", "मई": "May", "जून": "June",
    "जुलाई": "July", "अगस्त": "August", "सितंबर": "September", "सितम्बर": "September", "अक्टूबर": "October", "अक्तूबर": "October",
    "नवंबर": "November", "नवम्बर": "November", "दिसंबर": "December", "दिसम्बर": "December", "लॉटरी": "lottery", "इनाम": "prize",
    "बधाई": "congratulations", "तुरंत": "immediately", "मैंने": "maine", "मेरे": "my", "मेरा": "my", "मेरी": "my", "खाते": "account",
    "खाता": "account", "बैंक": "bank", "उसे": "usko", "उन्हें": "unko", "उनको": "unko", "उसको": "usko", "फ्लिपकार्ट": "Flipkart",
    "अमेज़न": "Amazon", "अमेजन": "Amazon", "अमेज़ॅन": "Amazon", "मिंत्रा": "Myntra", "मीशो": "Meesho",
    "स्विगी": "Swiggy", "ज़ोमैटो": "Zomato", "जोमैटो": "Zomato", "वापस": "wapas", "वॉलेट": "wallet", "आएगा": "will come", "मिलेगा": "will come",
    "लेकिन": "but", "मगर": "but", "पर": "par", "और": "and", "द्वारा": "by", "फास्टैग": "FASTag",
}
_DEVANAGARI = re.compile(r"[\u0900-\u097f]")
_TOKEN = re.compile(r"[\u0900-\u0963\u0966-\u097f]+")
# "राहुल को" is "to Rahul": the name comes before the word for "to"
_TO = re.compile(r"((?:[\u0900-\u0963]+\s+)?[\u0900-\u0963]+)\s+को(?=\s)")


def is_hindi(text: str) -> bool:
    return bool(_DEVANAGARI.search(text))


def to_english(text: str) -> str:
    if not is_hindi(text):
        return text
    text = unicodedata.normalize("NFC", text)
    text = "".join(str(unicodedata.digit(ch)) if "\u0966" <= ch <= "\u096f" else ch for ch in text).replace("।", ". ")
    names: list[str] = []

    def keep(m: re.Match) -> str:
        words = [w for w in m.group(1).split() if w not in _WORDS and not any(re.fullmatch(p, w) for p, _ in _PHRASES) and w not in _SMALL]
        if not words or len(words) < len(m.group(1).split()) and m.group(1).split()[-1] not in words:
            return m.group(0)
        names.append(" ".join(words))
        lead = m.group(1)[:m.group(1).index(words[0])]
        return f"{lead}to @{len(names) - 1}@ "

    text = _TO.sub(keep, text)
    for pattern, english in _PHRASES:
        text = re.sub(rf"(?<![\u0900-\u0963]){pattern}(?![\u0900-\u0963])", f" {english} ", text)
    text = _TOKEN.sub(lambda m: _WORDS.get(m.group(0), m.group(0)), text)
    text = re.sub(r"@(\d+)@", lambda m: names[int(m.group(1))], text)
    return re.sub(r"[^\S\n]+", " ", text).strip()


_SMALL = set("मैं मैंने हम हमने अपने अपनी अपना उस उसके उनके इस इसके जिस किसी सभी आप आपके आपको आपकी आपका मेरे मुझे वाले वाली दिनांक तारीख ने से का की के में को पर तो थे था थी है हैं".split())
