"""Sample ~45 Unicode blocks on the display to see which characters the phone can draw.

Each step fills both display lines with characters from one block; you say whether they
all show, some are boxes, or all are boxes. Blocks for a script the phone has a language
for (Japanese, Chinese, Korean, Thai, Arabic, Hindi) are tried again in that language if
English doesn't draw them, since the phone loads other fonts per language.
Also tries characters outside the BMP (emoji, as UTF-16 surrogate pairs) and the Private
Use Area, where the phone's own icons might live.

Run with the daemon stopped:  uv run --with . python tools/charset_probe.py
Prompts are in Dutch. Results go to notes/charset_probe.txt.
"""
import time
from pathlib import Path

from cx300 import CX300

# (name, characters, language to retry in)
SAMPLES = [
    ("ASCII leestekens", "!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~", None),
    ("Latin-1 symbolen", "¡¢£¤¥¦§¨©ª«¬®¯°±²³´µ¶·¸¹º»¼½¾¿", None),
    ("Latin-1 letters", "ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏÐÑÒÓÔÕÖ×ØÙÚÛÜÝÞßàáâãäåæçèéêëìíîïðñòóôõö÷øùúûüýþÿ", None),
    ("Latin Extended-A (Pools, Tsjechisch...)", "ĀăĄćČďĐęěĞİıĲŁńŇőŒœřŚşŠťůűŸźżŽſ", None),
    ("Latin Extended-B", "ƀƏƒǍǎǏǐǑǒǓǔǕǖȘșȚțȞȷƩƱ", None),
    ("IPA (uitspraaktekens)", "ɐɑɒɓɔɕəɛɜɟɡɣɦɨɪɬɯɲɸʃʊʌʒʔ", None),
    ("Modifier letters", "ʰʲʷʸˀˁˆˇˈˉˊˋˌˍ˘˙˚˛˜˝", None),
    ("Vietnamees", "ẠẢẤẦẨẪẬắằẳẵặẸẺẼẾỀểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ", None),
    ("Grieks", "ΑΒΓΔΘΛΞΠΣΦΨΩαβγδεζηθλμπσςφωάέήίόύώΐΰ", None),
    ("Grieks uitgebreid", "ἀἁἂἃἄἅἆἇὰὲὴὶὸὺὼᾶῆῖῦῶ", None),
    ("Cyrillisch", "АБВГДЖЗИЙЛПФЦЧШЩЪЫЬЭЮЯбвгджзлпфцчшщыэюя", None),
    ("Cyrillisch extra (Oekr., Kazachs, Servisch)", "ЁЂЄЅІЇЈЉЊЋЎЏёђєіїјљњћўџҐґҚқҢңҮүҰұӘәӨөҺһ", None),
    ("Armeens", "ԱԲԳԴԵԶԷԸԹԺաբգդեզէըթժ", None),
    ("Georgisch", "აბგდევზთიკლმნოპჟრსტუფქღყშჩცძწჭხჯჰ", None),
    ("Hebreeuws", "אבגדהוזחטיכלמנסעפצקרשת", None),
    ("Arabisch", "ابتثجحخدذرزسشصضطظعغفقكلمنهوي العربية", "ar"),
    ("Devanagari (Hindi)", "अआइईउऊएऐओऔकखगघचछजझटठडढतथदधनप हिन्दी", "hi"),
    ("Thai", "กขคงจฉชซญดตถทธนบปผพฟภมยรลวศษสหอฮ ภาษาไทย", "th"),
    ("Leestekens (gedachtestreepjes, quotes)", "‐–—―‖‘’‚‛“”„†‡•‣…‰′″‹›※‼⁄⁇", None),
    ("Superscript/subscript", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿ₀₁₂₃₄₅₆₇₈₉₊₋", None),
    ("Valuta", "₠₡₢₣₤₥₦₧₨₩₪₫€₭₮₯₰₱₲₳₴₵₸₹₺₼₽₾₿", None),
    ("Letterachtige symbolen", "℃℉ℓ№℗℘ℝ℞™Ω℧Å℮ℵ⅋", None),
    ("Breuken en Romeinse cijfers", "⅐⅑⅒⅓⅔⅕⅖⅗⅘⅙⅚⅛⅜⅝⅞ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩⅪⅫ", None),
    ("Pijlen", "←↑→↓↔↕↖↗↘↙⇐⇑⇒⇓⇔⇕", None),
    ("Wiskunde", "∀∂∃∅∇∈∉∏∑−∓√∝∞∠∧∨∩∪∫≈≠≡≤≥⊂⊃⊆⊕⊗⊥⋅", None),
    ("Technische symbolen", "⌂⌐⌘⌚⌛⌨⏎⏏⏩⏪⏫⏬⏰⏱⏲⏳", None),
    ("Kaderlijnen", "─│┌┐└┘├┤┬┴┼═║╔╗╚╝╠╣╦╩╬╭╮╯╰", None),
    ("Blokken", "▀▁▂▃▄▅▆▇█▉▊▋▌▍▎▏▐░▒▓▔▕▖▗▘▙▚▛▜▝▞▟", None),
    ("Vormen", "■□▢▣▪▫▬▭▮▯▰▱▲△▶▷►▼▽◀◁◆◇◈◉◊○◌◎●◐◑◒◓", None),
    ("Diverse symbolen", "☀☁☂☃☄★☆☎☏☐☑☒☕☚☛☜☝☞☟☠☢☣☮☯☹☺☻☼☽☾♀♂♠♡♢♣♤♥♦♧♩♪♫♬♭♮♯", None),
    ("Dingbats", "✁✂✃✄✆✈✉✌✍✎✏✓✔✕✖✗✘✚✛✜✝✞✟✠✡✢✣✦✧✩✪✫✬✭✮✯❀❁❂❄❅❆❇❈❉❊❋❍❏❐❑❒❖❛❜❝❞❣❤❥❦❧", None),
    ("Braille (punt-patronen)", "⠀⠁⠂⠃⠄⠅⠆⠇⡀⡁⣀⣄⣤⣦⣶⣷⣿⠿⠛⠉⢀⢠⢰⢸⡇⡏⡟⡿", None),
    ("CJK leestekens", "、。〃々〈〉《》「」『』【】〒〔〕〜", "ja"),
    ("Hiragana", "あいうえおかきくけこさしすせそたちつてとなにぬねの", "ja"),
    ("Katakana", "アイウエオカキクケコサシスセソタチツテトナニヌネノ", "ja"),
    ("Chinese karakters", "中文日本人大小山川田口目手心月火水木金土天上下", "zh-CN"),
    ("Hangul (Koreaans)", "한국어가나다라마바사아자차카타파하", "ko"),
    ("Brede/halve breedte vormen", "ＡＢＣａｂｃ０１２！？ｱｲｳｴｵｶﾞ", "ja"),
    ("Emoji binnen de BMP", "☺☹♥✨✅❌❓❗⭐⚡⚽⛔☕⌚", None),
    ("Emoji buiten de BMP (surrogaatparen)", "😀😂🙂👍👋🎉🔥🚀💡📞🐱🍕", None),
]
# Private Use Area: no standard glyphs, so anything drawn here is the phone's own.
PUA = [0xE000, 0xE010, 0xE020, 0xE030, 0xE040, 0xE080, 0xE100, 0xF000, 0xF020, 0xF8F0]


def packets(field: int, text: str) -> list[bytes]:
    """Like protocol.field_packets, but sends characters outside the BMP as surrogates."""
    data = (text or " ").encode("utf-16-le")
    chunks = [data[i:i + 16] for i in range(0, len(data), 16)]
    out = [bytes([0x14, field, 0x80])]
    for n, c in enumerate(chunks):
        out.append(bytes([0x15, 0x80 if n == len(chunks) - 1 else 0x00]) + c + bytes(16 - len(c)))
    return out


def show(phone: CX300, text: str) -> None:
    half = (len(text) + 1) // 2
    for p in packets(5, text[:half]) + packets(10, text[half:]):
        phone.write(p)


def main() -> None:
    log: list[str] = []
    print("Bij elke stap staan er tekens op het scherm (verdeeld over 2 regels).")
    print("Antwoord met:  a = alles goed   d = deels (er zitten vakjes/vreemde tekens tussen)")
    print("               n = alleen vakjes   l = leeg   (typ gerust iets erachter)   q = stoppen")
    print("Lange regels lopen soms van het scherm af: dat telt niet als fout.\n")
    with CX300() as phone:
        phone.display(" ", " ")                    # two-line layout
        time.sleep(1)
        try:
            for i, (name, chars, lang) in enumerate(SAMPLES, 1):
                show(phone, chars)
                print(f"[{i}/{len(SAMPLES) + len(PUA)}] {name}:  {chars}")
                a = input("    Wat zie je? ").strip()
                if a == "q":
                    break
                log.append(f"{name}\ten\t{a or '-'}\t{chars}")
                if lang and not a.lower().startswith("a"):
                    phone.set_language(lang)
                    time.sleep(0.5)
                    show(phone, chars)
                    a2 = input(f"    Zelfde tekens, nu met de telefoon in taal '{lang}'. Wat zie je? ").strip()
                    if a2 == "q":
                        break
                    log.append(f"{name}\t{lang}\t{a2 or '-'}\t{chars}")
                    phone.set_language("en")
            else:
                for start in PUA:
                    chars = "".join(chr(start + k) for k in range(16))
                    show(phone, chars)
                    print(f"Private Use U+{start:04X}-U+{start + 15:04X} (eigen tekens van de telefoon?)")
                    a = input("    Wat zie je? (beschrijf iconen als je die ziet) ").strip()
                    if a == "q":
                        break
                    log.append(f"PUA U+{start:04X}\ten\t{a or '-'}\t")
        except KeyboardInterrupt:
            pass
        finally:
            try:
                phone.set_language("en")
                phone.clear()
            except Exception:
                pass
    Path("notes").mkdir(exist_ok=True)
    Path("notes/charset_probe.txt").write_text("\n".join(log) + "\n")
    print("\nOpgeslagen in notes/charset_probe.txt")


if __name__ == "__main__":
    main()
