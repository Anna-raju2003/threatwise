"""
app/services/detector_service.py
--------------------------------
Advisory Threat Detector service.

IMPORTANT:
- Completely separate from games, points, and daily lives.
- NEVER opens, visits, or sends HTTP requests to submitted/decoded URLs.
- NEVER stores user-submitted messages, URLs, or QR contents in the database.
- NEVER claims a message, URL, or QR code is 100% safe.
- Always warns that false positives and false negatives are possible.
"""

from io import BytesIO
import ipaddress
import re
from urllib.parse import urlparse

from app.utils.validators import is_allowed_image_extension, validate_url_format

DISCLAIMER = (
    "This assessment is an advisory tool only, not a guarantee of safety. "
    "False positives (safe items flagged) and false negatives (threats missed) "
    "are possible. Always verify suspicious requests through official channels."
)

# --- Scam Message Heuristic Patterns ---
URGENCY_PATTERNS = [
    (r"\burgent(ly)?\b", "Uses urgent language to pressure quick action."),
    (r"\bimmediately\b|\bright now\b|\bact now\b", "Demands immediate action without giving you time to verify."),
    (r"\b(suspended|locked|deactivated|blocked|terminated)\b", "Threatens account suspension or loss of access."),
    (r"\bwithin\s+\d+\s*(min|minute|hour|hr|day)s?\b", "Sets a short deadline to trigger panic."),
    (r"\bfinal notice\b|\blast warning\b", "Uses threat/final-warning wording common in phishing."),
]

SENSITIVE_INFO_PATTERNS = [
    (r"\b(otp|one[- ]time password|verification code|security code|6[- ]digit code)\b", "Asks for a one-time password (OTP) or verification code."),
    (r"\b(password|pin|passcode|login credentials)\b", "Requests account passwords, PINs, or login credentials."),
    (r"\b(ssn|social security|pan card|aadhaar|passport number|national id)\b", "Requests sensitive government identification numbers."),
    (r"\b(credit card|debit card|cvv|card number|bank account|routing number)\b", "Requests banking or payment card details."),
]

IMPERSONATION_PATTERNS = [
    (r"\b(bank|irs|tax department|police|government|customs|fedex|dhl|ups|amazon|apple|microsoft|google|paypal|netflix)\b", "Mentions a well-known bank, government agency, or brand that scammers frequently impersonate."),
    (r"\b(customer support|tech support|security team|it department|fraud department)\b", "Claims to be from a support or security team."),
]

PAYMENT_BAIT_PATTERNS = [
    (r"\b(gift card|itunes card|google play card|bitcoin|crypto|wire transfer|western union|zelle|venmo)\b", "Requests unusual or irreversible payment methods (gift cards, crypto, or wire transfers)."),
    (r"\b(won|winner|lottery|prize|jackpot|free money|inheritance|claim your reward)\b", "Promises unexpected prizes, winnings, or free rewards."),
    (r"\b(refund|overdue invoice|unpaid fee|customs fee|delivery fee)\b", "Claims you owe a surprise fee or can claim an unexpected refund."),
]

URL_IN_TEXT_REGEX = re.compile(r"(https?://[^\s<>\"']+|www\.[^\s<>\"']+)", re.IGNORECASE)

# --- URL Heuristic Lists ---
URL_SHORTENERS = {
    "bit.ly", "tinyurl.com", "t.co", "goo.gl", "ow.ly", "is.gd",
    "buff.ly", "cutt.ly", "rb.gy", "shorturl.at", "tiny.cc",
}

SUSPICIOUS_TLDS = {
    ".xyz", ".top", ".click", ".zip", ".mov", ".gq", ".ml", ".tk",
    ".cf", ".ga", ".work", ".support", ".online", ".site", ".buzz",
    ".rest", ".fit", ".ru", ".cam", ".icu",
}

COMMON_IMPERSONATED_BRANDS = [
    "paypal", "apple", "microsoft", "google", "amazon", "netflix",
    "facebook", "instagram", "whatsapp", "bankofamerica", "chase",
    "wellsfargo", "citibank", "hsbc", "sbi", "hdfc", "icici", "paytm",
]

SUSPICIOUS_URL_KEYWORDS = [
    "login", "signin", "verify", "secure", "update", "account",
    "banking", "password", "confirm", "unlock", "billing", "wallet",
    "kyc", "otp", "suspend", "free", "prize", "gift",
]


def _classify_risk(score: int) -> tuple[str, str]:
    """Convert a 0-100 heuristic score into a clear risk label and action."""
    if score >= 60:
        return (
            "High risk",
            "Do NOT click links, reply, scan further, or share any personal information. "
            "If it claims to be from a known company or bank, contact them directly using "
            "their official website or phone number.",
        )
    if score >= 25:
        return (
            "Medium risk",
            "Proceed with caution. Verify the sender or website independently through an "
            "official app or bookmarked website before taking any action or entering details.",
        )
    return (
        "Low risk",
        "No major red flags were detected by our automated checks, but stay cautious. "
        "Still avoid sharing passwords or one-time codes unless you initiated the request yourself.",
    )


def analyze_message(text: str) -> tuple[dict | None, str | None, int]:
    """
    Analyze a user-submitted text message for scam/phishing indicators.
    Does NOT store the message in any database.
    """
    if not text or not isinstance(text, str):
        return None, "Please provide a 'message' string to analyze.", 400

    cleaned = text.strip()
    if len(cleaned) < 3:
        return None, "Message is too short to analyze.", 400
    if len(cleaned) > 5000:
        return None, "Message is too long (maximum 5000 characters).", 400

    lower = cleaned.lower()
    score = 0
    reasons: list[str] = []
    detected_categories: set[str] = set()

    def _scan(patterns, weight: int, category: str):
        nonlocal score
        matched = False
        for pattern, reason in patterns:
            if re.search(pattern, lower):
                if reason not in reasons:
                    reasons.append(reason)
                matched = True
        if matched:
            score += weight
            detected_categories.add(category)

    _scan(URGENCY_PATTERNS, 25, "urgency")
    _scan(SENSITIVE_INFO_PATTERNS, 35, "sensitive_info_request")
    _scan(IMPERSONATION_PATTERNS, 15, "impersonation")
    _scan(PAYMENT_BAIT_PATTERNS, 25, "payment_or_prize_lure")

    # Excessive exclamation marks or ALL CAPS pressure
    if cleaned.count("!") >= 3:
        score += 10
        reasons.append("Uses excessive exclamation marks, a common pressure tactic.")

    # Extract and inspect any embedded URLs (WITHOUT visiting them)
    embedded_urls = URL_IN_TEXT_REGEX.findall(cleaned)
    url_findings = []
    if embedded_urls:
        score += 10
        detected_categories.add("embedded_link")
        reasons.append(f"Contains {len(embedded_urls)} link(s); verify destinations carefully before clicking.")
        for raw_url in embedded_urls[:5]:  # cap inspection to first 5 links
            is_valid, norm_url, _ = validate_url_format(raw_url)
            if is_valid and norm_url:
                url_result, _, _ = analyze_url(norm_url)
                if url_result:
                    url_findings.append(
                        {
                            "url": norm_url,
                            "risk_level": url_result["risk_level"],
                            "risk_score": url_result["risk_score"],
                        }
                    )
                    if url_result["risk_level"] == "High risk":
                        score += 30
                        reasons.append("Embedded link shows high-risk characteristics.")
                    elif url_result["risk_level"] == "Medium risk":
                        score += 15
                        reasons.append("Embedded link shows suspicious characteristics.")

    # Combination bonus: urgency + sensitive info/impersonation is very typical of phishing
    if "urgency" in detected_categories and "sensitive_info_request" in detected_categories:
        score += 15
    if "impersonation" in detected_categories and "embedded_link" in detected_categories:
        score += 10

    score = min(100, score)
    risk_level, action = _classify_risk(score)
    if not reasons:
        reasons.append("No common scam keywords or suspicious link patterns were detected.")

    return {
        "input_type": "message",
        "risk_level": risk_level,
        "risk_score": score,
        "categories": sorted(detected_categories),
        "reasons": reasons,
        "embedded_urls": url_findings,
        "recommended_action": action,
        "disclaimer": DISCLAIMER,
    }, None, 200


def _is_ip_address(hostname: str) -> bool:
    """Return True if hostname is a raw IPv4 or IPv6 address."""
    try:
        ipaddress.ip_address(hostname)
        return True
    except ValueError:
        return False


def analyze_url(url: str) -> tuple[dict | None, str | None, int]:
    """
    Inspect URL structure and patterns WITHOUT opening or connecting to it.
    Never claims that a URL is definitely safe.
    """
    is_valid, cleaned, err = validate_url_format(url)
    if not is_valid:
        return None, err, 400

    candidate = cleaned
    has_scheme = bool(re.match(r"^[a-zA-Z][a-zA-Z0-9+.\-]*://", cleaned))
    if not has_scheme:
        candidate = "http://" + cleaned

    parsed = urlparse(candidate)
    scheme = parsed.scheme.lower()
    hostname = (parsed.hostname or "").lower()
    path_and_query = f"{parsed.path}?{parsed.query}".lower()

    score = 0
    reasons: list[str] = []

    # 1. Raw IP address instead of domain name
    if _is_ip_address(hostname):
        score += 35
        reasons.append("Uses a raw IP address instead of a recognizable domain name.")

    # 2. '@' symbol trick (browser ignores everything before @)
    if "@" in (parsed.netloc or ""):
        score += 35
        reasons.append("Contains an '@' symbol in the domain section, which can hide the real destination.")

    # 3. Punycode / internationalized look-alike domain
    if "xn--" in hostname:
        score += 30
        reasons.append("Uses Punycode (xn--) encoding, sometimes used for look-alike spoofed domains.")

    # 4. Known URL shortener hides real destination
    if hostname in URL_SHORTENERS or any(hostname.endswith("." + s) for s in URL_SHORTENERS):
        score += 25
        reasons.append("Uses a URL shortening service that hides the true destination website.")

    # 5. Suspicious / commonly abused TLD
    for tld in SUSPICIOUS_TLDS:
        if hostname.endswith(tld):
            score += 20
            reasons.append(f"Uses a top-level domain ({tld}) frequently abused in phishing campaigns.")
            break

    # 6. Too many subdomains (e.g., bank.login.verify.evil.com)
    parts = [p for p in hostname.split(".") if p]
    if len(parts) >= 4 and not _is_ip_address(hostname):
        score += 20
        reasons.append("Has an unusually large number of subdomains, which can disguise the real domain.")

    # 7. Deceptive brand name placed in subdomain or look-alike hostname
    registered_like = ".".join(parts[-2:]) if len(parts) >= 2 else hostname
    for brand in COMMON_IMPERSONATED_BRANDS:
        # Brand appears in full hostname, e.g., paypal.secure-check.xyz
        if brand in hostname and not registered_like.startswith(brand + "."):
            score += 30
            reasons.append(
                f"Mentions '{brand}' outside the main domain name, a common brand-impersonation tactic."
            )
            break
        # Digit-substitution look-alike check (e.g., paypa1, g00gle, payr0ll)
        if re.search(r"[013457]", hostname) and ("pay" in hostname or "bank" in hostname or "g00g" in hostname):
            score += 20
            reasons.append("Hostname mixes digits into words (possible look-alike spoofing).")
            break

    # 8. Excessive hyphens in hostname
    if hostname.count("-") >= 3:
        score += 15
        reasons.append("Hostname contains many hyphens, a pattern often seen in deceptive websites.")

    # 9. Suspicious phishing keywords in domain/path
    matched_keywords = [kw for kw in SUSPICIOUS_URL_KEYWORDS if kw in hostname or kw in path_and_query]
    if matched_keywords:
        keyword_weight = min(25, 10 + 5 * (len(matched_keywords) - 1))
        score += keyword_weight
        reasons.append(
            f"Contains sensitive/action keywords ({', '.join(matched_keywords[:4])}) often targeted by phishing pages."
        )

    # 10. Plain HTTP (not encrypted)
    if has_scheme and scheme == "http":
        score += 15
        reasons.append("Uses unencrypted HTTP instead of HTTPS; avoid entering passwords or payment info.")

    # 11. Unusually long URL or heavy percent encoding
    if len(cleaned) > 100:
        score += 10
        reasons.append("URL is unusually long, which can be used to obscure the true destination.")
    if cleaned.count("%") >= 5:
        score += 15
        reasons.append("Contains heavy percent-encoding, which may hide suspicious characters or redirects.")

    score = min(100, score)
    risk_level, action = _classify_risk(score)
    if not reasons:
        reasons.append(
            "No common suspicious URL patterns were found. This does NOT guarantee the site is safe."
        )

    return {
        "input_type": "url",
        "url": cleaned,
        "hostname": hostname,
        "scheme": scheme if has_scheme else "unspecified",
        "risk_level": risk_level,
        "risk_score": score,
        "reasons": reasons,
        "recommended_action": action,
        "disclaimer": DISCLAIMER,
    }, None, 200


def _decode_qr_from_bytes(image_bytes: bytes) -> str | None:
    """
    Decode a QR code directly from in-memory image bytes using OpenCV
    (plus Pillow validation). Does NOT save the image to disk.
    """
    import cv2
    import numpy as np
    from PIL import Image

    # Validate the file is genuinely a valid readable image (checks magic bytes)
    with Image.open(BytesIO(image_bytes)) as img:
        img.verify()

    # Re-open and convert to RGB array for OpenCV decoding
    with Image.open(BytesIO(image_bytes)) as img:
        rgb_image = img.convert("RGB")
        np_array = np.array(rgb_image)

    bgr_array = cv2.cvtColor(np_array, cv2.COLOR_RGB2BGR)
    detector = cv2.QRCodeDetector()
    decoded_text, _, _ = detector.detectAndDecode(bgr_array)

    if decoded_text:
        return decoded_text.strip()

    # Retry with grayscale + simple threshold for lower-contrast QR images
    gray = cv2.cvtColor(bgr_array, cv2.COLOR_BGR2GRAY)
    decoded_text, _, _ = detector.detectAndDecode(gray)
    if decoded_text:
        return decoded_text.strip()

    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    decoded_text, _, _ = detector.detectAndDecode(thresh)
    return decoded_text.strip() if decoded_text else None


def analyze_qr_upload(file_storage, allowed_extensions: set[str], max_size_bytes: int) -> tuple[dict | None, str | None, int]:
    """
    Validate an uploaded QR image (extension, file size, actual image bytes),
    decode its QR content in memory, and assess the decoded content safely
    without opening any decoded URLs.
    """
    if file_storage is None or not getattr(file_storage, "filename", ""):
        return None, "Please upload a QR code image file using the form field 'file'.", 400

    filename = file_storage.filename
    if not is_allowed_image_extension(filename, allowed_extensions):
        allowed_str = ", ".join(sorted(allowed_extensions))
        return None, f"Invalid file type. Allowed image formats: {allowed_str}.", 400

    # Read bytes with a +1 byte guard to enforce size limit safely
    image_bytes = file_storage.read(max_size_bytes + 1)
    if not image_bytes:
        return None, "Uploaded file is empty.", 400
    if len(image_bytes) > max_size_bytes:
        max_mb = max_size_bytes / (1024 * 1024)
        return None, f"File exceeds the maximum allowed size of {max_mb:.1f} MB.", 413

    try:
        decoded_content = _decode_qr_from_bytes(image_bytes)
    except Exception:
        return None, "Could not read image file. Please upload a valid PNG, JPG, or WEBP image.", 400

    if not decoded_content:
        return (
            None,
            "No readable QR code was found in the uploaded image. Try a clearer, well-lit image.",
            422,
        )

    # Inspect decoded content without ever visiting URLs
    is_url, normalized_url, _ = validate_url_format(decoded_content)
    if is_url and normalized_url and (
        decoded_content.lower().startswith(("http://", "https://", "www."))
        or " " not in decoded_content
    ):
        assessment, _, _ = analyze_url(normalized_url)
        content_type = "url"
    else:
        assessment, _, _ = analyze_message(decoded_content)
        content_type = "text"

    if assessment is None:
        risk_level, action = _classify_risk(0)
        assessment = {
            "risk_level": risk_level,
            "risk_score": 0,
            "reasons": ["Decoded QR content could not be matched to known risk patterns."],
            "recommended_action": action,
        }

    return {
        "input_type": "qr",
        "decoded_content": decoded_content,
        "decoded_content_type": content_type,
        "risk_level": assessment["risk_level"],
        "risk_score": assessment["risk_score"],
        "reasons": assessment["reasons"],
        "recommended_action": assessment["recommended_action"],
        "disclaimer": DISCLAIMER,
    }, None, 200
