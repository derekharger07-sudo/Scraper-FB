"""
Page Classification Module

Detects landing page types: product pages, quiz/funnel pages, or collection/category pages.
Uses multiple signals: URL patterns, visible text, scripts, page structure, and layout.
"""

import re
import json
from typing import Tuple, Optional
from bs4 import BeautifulSoup

URL_QUIZ_KEYWORDS = [
    'quiz', 'qz', 'onboarding', 'start', 'get-started', 'survey', 'test', 
    'assessment', 'calculate', 'calculation', 'plan', 'results', 'questions',
    'steps', 'progress', 'personalized', 'journey', 'find-your', 'match', 'recommendation',
    # Third-party quiz/funnel builders
    'typeform', 'outgrow', 'interact', 'jotform', 'surveymonkey', 'qualaroo',
    'tryinteract', 'quiz-maker', 'survey-maker', 'form-builder', 'funnel',
    'leadquiz', 'quizmaker', 'survicate', 'involve.me', 'involve-me'
]

VISIBLE_TEXT_PATTERNS = [
    'start quiz', 'take quiz', 'get results', 'see results', 'find out', 
    'start now', 'next', 'continue', 'submit answers', 'get your plan',
    'calculate now', 'begin', 'get started', 'step', 'question', 'your answers',
    'your result', 'personalized plan', 'calculate my', 'find my', 'see my', 'discover your',
    # Third-party builder specific patterns
    'powered by typeform', 'powered by outgrow', 'powered by interact',
    'take the quiz', 'answer questions', 'get recommendations', 'view results',
    'start the quiz', 'begin quiz', 'quiz results', 'your personalized'
]

SCRIPT_QUIZ_KEYWORDS = [
    'quiz', 'onboarding', 'results', 'start', 'question', 'calculate', 'assessment', 'journey',
    # Third-party vendors
    'typeform', 'outgrow', 'interact', 'jotform', 'surveymonkey', 'qualaroo',
    'quiz-embed', 'funnel-embed', 'survey-embed', 'form-embed'
]

REACT_APP_ROOTS = ['___gatsby', 'root', 'app']
PRODUCT_INDICATORS = ['add to cart', 'buy now', 'add to bag', 'purchase', 'checkout']

COLLECTION_URL_KEYWORDS = [
    '/collections/', '/collection/', '/shop/', '/store/', '/category/', '/categories/',
    '/catalog/', '/browse/', '/all-products/', '/shop-all/', 'product.group'
]

COLLECTION_TEXT_KEYWORDS = [
    'all products', 'shop all', 'browse', 'collection', 'categories', 
    'featured products', 'best sellers', 'our range', 'shop the collection',
    'new arrivals', 'sale', 'trending', 'view all', 'shop now', 'explore',
    'popular products', 'top picks', 'bestsellers', 'product range'
]

COLLECTION_LAYOUT_CLASSES = [
    'product-grid', 'product-list', 'collection-grid', 'product-gallery', 
    'products-grid', 'item-grid', 'collection-list', 'product-listing',
    'catalog-grid', 'collection-page', 'product-catalog', 'shop-grid'
]

PRODUCT_LINK_PATTERNS = ['product', 'item', '/p/', '/products/']

PURCHASE_INTENT_KEYWORDS = [
    'add to cart', 'buy now', 'order now', 'choose size', 'select color',
    'add to bag', 'checkout', 'quantity', 'variant', 'price', 'subscribe',
    'one-time purchase', 'add to basket', 'purchase', 'shop now', 'get it now',
    'add-to-cart', 'buy-now', 'add-to-bag', 'product-form', 'in stock'
]

PURCHASE_BUTTON_PATTERNS = [
    'add-to-cart', 'buy-now', 'product-form', 'shopify-buy-button',
    'product-add', 'add-to-bag', 'add-product', 'cart-button', 'buy-button'
]

PRODUCT_URL_PATTERNS = ['/product/', '/p/', '/item/', '/buy/']

PRODUCT_LAYOUT_CLASSES = [
    'product-page', 'product-single', 'product-template', 'product-details',
    'product-detail', 'single-product', 'product-view', 'product-info'
]

# Advertorial detection patterns
ADVERTORIAL_KEYWORDS = [
    'story', 'discover', 'reveals', 'revealed', 'before and after', 'shocking', 'truth',
    'doctor', 'mom', 'study', 'breakthrough', 'journey', 'review', 'testimonial',
    'report', 'journalist', 'news', 'experts say', 'research shows', 'sponsored',
    'special report', 'learn more', 'investigation', 'expose', 'secret', 'miracle',
    'transformation', 'wife', 'husband', 'tried', 'tested', 'warning', 'alert',
    'exclusive', 'finally', 'announces', 'scientist', 'professor', 'proven method'
]

ADVERTORIAL_HEADINGS = [
    'how i discovered', 'the secret behind', 'what they don\'t tell you',
    'doctor explains why', 'this mom', 'this trick', 'weird trick', 'simple trick',
    'why doctors', 'scientists discover', 'new study reveals', 'breakthrough discovery',
    'shocking truth about', 'what happened when', 'i tried', 'my journey', 'before and after',
    'the real reason', 'warning:', 'alert:', 'special report:', 'exclusive:'
]

ADVERTORIAL_DISCLOSURE_KEYWORDS = [
    'sponsored', 'advertisement', 'paid promotion', 'advertorial',
    'partner content', 'sponsored content', 'paid partnership', 'ad',
    'promotional content', 'marketing content', 'affiliate'
]

ADVERTORIAL_ARTICLE_TAGS = ['article', 'blog', 'post', 'story', 'editorial']


def detect_page_type(url: str, html: str) -> Tuple[str, str, dict]:
    """
    Classify landing page as product, advertorial, quiz, or collection page.
    
    Priority order:
    1. Check for strong product signals first (purchase intent, metadata, single-product)
    2. Check for advertorial pages (story/editorial content)
    3. Then check for collection pages (multiple products)
    4. Finally check for quiz/funnel pages
    
    Args:
        url: Landing page URL
        html: HTML content of the page
    
    Returns:
        Tuple of (page_type, extra_info, detection_details)
        - page_type: "product_page", "advertorial_page", "quiz_page", or "collection_page"
        - extra_info: Collection title for collections, headline for advertorials, empty otherwise
        - detection_details: Dict with detection signals for debugging
    """
    soup = BeautifulSoup(html, 'html.parser')
    
    # PRIORITY 1: Check for strong product page signals
    is_product, product_signals = detect_strong_product_page(url, soup)
    if is_product:
        return "product_page", "", product_signals
    
    # PRIORITY 2: Check for advertorial pages (story/editorial content)
    is_advertorial, headline, advertorial_signals = detect_advertorial_page(url, soup)
    if is_advertorial:
        return "advertorial_page", headline, advertorial_signals
    
    # PRIORITY 3: Check for collection pages (only if not product or advertorial)
    is_collection, collection_title, collection_signals = detect_collection_page(url, soup)
    if is_collection:
        return "collection_page", collection_title, collection_signals
    
    # PRIORITY 4: Check for quiz/funnel pages
    is_quiz, quiz_signals = detect_quiz_funnel(url, soup)
    if is_quiz:
        return "quiz_page", "", quiz_signals
    
    # DEFAULT: Product page (most common)
    return "product_page", "", {}


def detect_strong_product_page(url: str, soup: BeautifulSoup) -> Tuple[bool, dict]:
    """
    Detect strong product page signals to prevent misclassification.
    
    Checks for:
    - Purchase intent elements (add to cart, buy now, etc.)
    - Product metadata (og:type=product, price meta tags)
    - Single-product heuristics (one price, one title, one cart button)
    - Product-specific URL and layout patterns
    
    Returns True if at least 2 strong signals are detected.
    """
    signals = {
        'purchase_intent': 0,
        'product_metadata': 0,
        'single_product': 0,
        'product_url_layout': 0
    }
    
    strong_signals = 0
    
    # Signal 1: Purchase intent keywords and buttons
    purchase_count = check_purchase_intent(soup)
    signals['purchase_intent'] = purchase_count
    if purchase_count >= 2:
        strong_signals += 1
    
    # Signal 2: Product metadata (og:type, price meta tags)
    has_metadata = check_product_metadata(soup)
    signals['product_metadata'] = 1 if has_metadata else 0
    if has_metadata:
        strong_signals += 1
    
    # Signal 3: Single-product heuristics
    is_single_product = check_single_product_heuristics(soup)
    signals['single_product'] = 1 if is_single_product else 0
    if is_single_product:
        strong_signals += 1
    
    # Signal 4: Product URL or layout classes
    has_product_indicators = check_product_url_layout(url, soup)
    signals['product_url_layout'] = 1 if has_product_indicators else 0
    if has_product_indicators:
        strong_signals += 1
    
    # Require at least 2 strong signals to classify as product page
    is_product = strong_signals >= 2
    return is_product, signals


def check_purchase_intent(soup: BeautifulSoup) -> int:
    """Count purchase intent keywords and button patterns. Non-destructive."""
    count = 0
    
    # Get text without mutating the soup (make a copy)
    soup_copy = BeautifulSoup(str(soup), 'html.parser')
    for script in soup_copy(['script', 'style']):
        script.decompose()
    text = soup_copy.get_text().lower()
    
    for keyword in PURCHASE_INTENT_KEYWORDS:
        if keyword in text:
            count += 1
    
    # Check button elements on original soup
    for button in soup.find_all(['button', 'input', 'a']):
        button_text = button.get_text().strip().lower()
        button_class = ' '.join(button.get('class', [])).lower()
        button_id = button.get('id', '').lower()
        
        for pattern in PURCHASE_BUTTON_PATTERNS:
            if pattern in button_text or pattern in button_class or pattern in button_id:
                count += 1
                break
    
    return count


def check_product_metadata(soup: BeautifulSoup) -> bool:
    """Check for product-specific metadata."""
    # Check og:type = product
    og_type = soup.find('meta', property='og:type')
    if og_type and og_type.get('content') == 'product':
        return True
    
    # Check for price meta tags
    price_metas = [
        soup.find('meta', attrs={'itemprop': 'price'}),
        soup.find('meta', property='product:price:amount'),
        soup.find('meta', attrs={'name': 'twitter:label1', 'content': 'Price'}),
        soup.find('meta', attrs={'name': 'twitter:data1'})
    ]
    
    if any(meta for meta in price_metas):
        return True
    
    # Check for product schema
    scripts = soup.find_all('script', type='application/ld+json')
    for script in scripts:
        try:
            data = json.loads(script.string or '{}')
            if isinstance(data, dict):
                if data.get('@type') == 'Product' or data.get('type') == 'Product':
                    return True
        except:
            continue
    
    return False


def check_single_product_heuristics(soup: BeautifulSoup) -> bool:
    """Check if page shows a single product vs multiple products."""
    # Count H1 tags (single product usually has one H1)
    h1_tags = soup.find_all('h1')
    if len(h1_tags) != 1:
        return False  # Multiple or no H1s suggest not a single product
    
    # Check for single prominent "Add to Cart" button
    cart_buttons = []
    for button in soup.find_all(['button', 'input']):
        button_text = button.get_text().strip().lower()
        button_class = ' '.join(button.get('class', [])).lower()
        if any(kw in button_text or kw in button_class for kw in ['add to cart', 'add-to-cart', 'buy now', 'buy-now']):
            cart_buttons.append(button)
    
    # Single product typically has 1-2 cart buttons (main + sticky)
    if len(cart_buttons) >= 1 and len(cart_buttons) <= 3:
        return True
    
    return False


def check_product_url_layout(url: str, soup: BeautifulSoup) -> bool:
    """Check URL patterns and layout classes for product indicators."""
    # Check URL patterns
    url_lower = url.lower()
    for pattern in PRODUCT_URL_PATTERNS:
        if pattern in url_lower:
            return True
    
    # Check layout classes
    page_html = str(soup).lower()
    for layout_class in PRODUCT_LAYOUT_CLASSES:
        if layout_class in page_html:
            return True
    
    return False


def detect_quiz_funnel(url: str, soup: BeautifulSoup) -> Tuple[bool, dict]:
    """Detect if page is a quiz or onboarding funnel."""
    detection_signals = {
        'url_keywords': 0,
        'text_patterns': 0,
        'script_keywords': 0,
        'structural_signals': 0
    }
    
    groups_detected = 0
    
    url_keywords_found = check_url_keywords(url, soup)
    detection_signals['url_keywords'] = url_keywords_found
    if url_keywords_found >= 2:
        groups_detected += 1
    
    text_patterns_found = check_visible_text(soup)
    detection_signals['text_patterns'] = text_patterns_found
    if text_patterns_found >= 2:
        groups_detected += 1
    
    script_keywords_found = check_script_components(soup)
    detection_signals['script_keywords'] = script_keywords_found
    if script_keywords_found >= 1:
        groups_detected += 1
    
    has_structural_signals = check_structure(soup)
    detection_signals['structural_signals'] = 1 if has_structural_signals else 0
    if has_structural_signals:
        groups_detected += 1
    
    is_quiz = groups_detected >= 2
    return is_quiz, detection_signals


def detect_quiz_page(url: str, html: str) -> Tuple[bool, str, dict]:
    """
    Legacy function for backward compatibility.
    Detect if a landing page is a quiz or onboarding funnel.
    """
    soup = BeautifulSoup(html, 'html.parser')
    is_quiz, detection_signals = detect_quiz_funnel(url, soup)
    page_type = "quiz_page" if is_quiz else "product_page"
    return is_quiz, page_type, detection_signals


def check_url_keywords(url: str, soup: BeautifulSoup) -> int:
    """Check URL and script/link paths for quiz keywords."""
    count = 0
    url_lower = url.lower()
    
    for keyword in URL_QUIZ_KEYWORDS:
        if keyword in url_lower:
            count += 1
    
    for script in soup.find_all('script', src=True):
        script_src = script['src'].lower()
        for keyword in URL_QUIZ_KEYWORDS:
            if keyword in script_src:
                count += 1
                break
    
    for link in soup.find_all('link', href=True):
        link_href = link['href'].lower()
        for keyword in URL_QUIZ_KEYWORDS:
            if keyword in link_href:
                count += 1
                break
    
    return count


def check_visible_text(soup: BeautifulSoup) -> int:
    """Check visible text and buttons for quiz-related phrases. Non-destructive."""
    count = 0
    
    # Work on a copy to avoid mutating the original soup
    soup_copy = BeautifulSoup(str(soup), 'html.parser')
    for script in soup_copy(['script', 'style']):
        script.decompose()
    
    text = soup_copy.get_text().lower()
    
    for pattern in VISIBLE_TEXT_PATTERNS:
        if pattern.lower() in text:
            count += 1
    
    # Check buttons on original soup
    for button in soup.find_all(['button', 'a']):
        button_text = button.get_text().strip().lower()
        for pattern in VISIBLE_TEXT_PATTERNS:
            if pattern.lower() in button_text:
                count += 1
                break
    
    return count


def check_script_components(soup: BeautifulSoup) -> int:
    """Check script and component filenames for quiz keywords."""
    count = 0
    
    for script in soup.find_all('script', src=True):
        script_src = script['src'].lower()
        for keyword in SCRIPT_QUIZ_KEYWORDS:
            if keyword in script_src:
                count += 1
                break
    
    page_html = str(soup).lower()
    if 'window.___chunkmapping' in page_html or 'window.__chunkmapping' in page_html:
        for keyword in SCRIPT_QUIZ_KEYWORDS:
            if keyword in page_html:
                count += 1
    
    return count


def check_structure(soup: BeautifulSoup) -> bool:
    """Check structural heuristics for quiz/funnel indicators."""
    has_app_root = False
    for root_id in REACT_APP_ROOTS:
        if soup.find(id=root_id):
            has_app_root = True
            break
    
    has_product_buttons = False
    text = soup.get_text().lower()
    for indicator in PRODUCT_INDICATORS:
        if indicator in text:
            has_product_buttons = True
            break
    
    next_continue_count = 0
    for button in soup.find_all(['button', 'a']):
        button_text = button.get_text().strip().lower()
        if 'next' in button_text or 'continue' in button_text:
            next_continue_count += 1
    
    has_progress = bool(soup.find_all(['progress', 'div'], class_=re.compile(r'progress|step|stepper')))
    
    is_quiz_structure = (
        has_app_root and 
        not has_product_buttons and 
        (next_continue_count >= 2 or has_progress)
    )
    
    return is_quiz_structure


def detect_advertorial_page(url: str, soup: BeautifulSoup) -> Tuple[bool, str, dict]:
    """
    Detect advertorial/story-style landing pages.
    
    An advertorial is a long-form, article-style page that disguises itself as a story,
    news piece, or testimonial while promoting a product indirectly.
    
    Detection signals:
    1. Word count > 600 (long-form content)
    2. 3+ storytelling/editorial keywords
    3. Absence of e-commerce elements (no cart/buy buttons)
    4. Article-style headings
    5. Meta/disclosure indicators (sponsored, advertorial, etc.)
    6. Low image/text ratio (text-heavy content)
    
    Classified as advertorial if 2+ signals are true.
    
    Returns:
        Tuple of (is_advertorial, headline, detection_signals)
    """
    detection_signals = {
        'word_count': 0,
        'storytelling_keywords': 0,
        'no_ecommerce': False,
        'article_headings': False,
        'disclosure_indicators': False,
        'text_heavy': False
    }
    
    # Signal 1: Word count and text density
    word_count = count_words(soup)
    detection_signals['word_count'] = word_count
    has_long_content = word_count > 600
    
    # Signal 2: Storytelling/editorial keywords
    keyword_count = count_storytelling_keywords(soup)
    detection_signals['storytelling_keywords'] = keyword_count
    has_storytelling = keyword_count >= 3
    
    # Signal 3: Absence of e-commerce elements
    has_no_ecommerce = check_no_ecommerce_elements(soup)
    detection_signals['no_ecommerce'] = has_no_ecommerce
    
    # Signal 4: Article-style headings
    has_article_headings = check_article_headings(soup)
    detection_signals['article_headings'] = has_article_headings
    
    # Signal 5: Meta/disclosure indicators
    has_disclosure = check_disclosure_indicators(soup)
    detection_signals['disclosure_indicators'] = has_disclosure
    
    # Signal 6: Image/text ratio (text-heavy)
    is_text_heavy = check_text_heavy(soup)
    detection_signals['text_heavy'] = is_text_heavy
    
    # Count positive signals
    signals_met = sum([
        has_long_content,
        has_storytelling,
        has_no_ecommerce,
        has_article_headings,
        has_disclosure,
        is_text_heavy
    ])
    
    # Need 2+ signals to classify as advertorial
    is_advertorial = signals_met >= 2
    
    # Extract headline for advertorials
    headline = ""
    if is_advertorial:
        headline = extract_headline(soup)
    
    return is_advertorial, headline, detection_signals


def count_words(soup: BeautifulSoup) -> int:
    """Count words in visible text content (excluding nav, footer, scripts)."""
    # Work on a copy to avoid mutation
    soup_copy = BeautifulSoup(str(soup), 'html.parser')
    
    # Remove non-content elements
    for element in soup_copy(['script', 'style', 'nav', 'footer', 'header']):
        element.decompose()
    
    text = soup_copy.get_text()
    words = text.split()
    return len(words)


def count_storytelling_keywords(soup: BeautifulSoup) -> int:
    """Count storytelling/editorial keywords in the page text."""
    # Work on a copy
    soup_copy = BeautifulSoup(str(soup), 'html.parser')
    for script in soup_copy(['script', 'style']):
        script.decompose()
    
    text = soup_copy.get_text().lower()
    
    count = 0
    for keyword in ADVERTORIAL_KEYWORDS:
        if keyword in text:
            count += 1
    
    return count


def check_no_ecommerce_elements(soup: BeautifulSoup) -> bool:
    """Check if page lacks typical e-commerce elements (cart, buy buttons, prices)."""
    text = soup.get_text().lower()
    
    # Check for purchase buttons/text
    for keyword in PURCHASE_INTENT_KEYWORDS[:8]:  # First 8 are most important
        if keyword in text:
            return False  # Has e-commerce elements
    
    # Check for price indicators
    price_patterns = [r'\$\d+', r'usd\s*\d+', r'price:', r'from\s*\$']
    for pattern in price_patterns:
        if re.search(pattern, text):
            return False
    
    return True  # No e-commerce elements found


def check_article_headings(soup: BeautifulSoup) -> bool:
    """Check for article-style headings (how I discovered, the secret behind, etc.)."""
    headings = []
    for tag in ['h1', 'h2', 'h3']:
        for heading in soup.find_all(tag):
            headings.append(heading.get_text().lower())
    
    combined_headings = ' '.join(headings)
    
    for pattern in ADVERTORIAL_HEADINGS:
        if pattern in combined_headings:
            return True
    
    return False


def check_disclosure_indicators(soup: BeautifulSoup) -> bool:
    """Check for sponsored/advertorial disclosure indicators in meta or footer."""
    # Check meta tags
    meta_tags = soup.find_all('meta')
    for meta in meta_tags:
        content = str(meta).lower()
        for keyword in ADVERTORIAL_DISCLOSURE_KEYWORDS:
            if keyword in content:
                return True
    
    # Check footer and small text
    footer = soup.find('footer')
    if footer:
        footer_text = footer.get_text().lower()
        for keyword in ADVERTORIAL_DISCLOSURE_KEYWORDS:
            if keyword in footer_text:
                return True
    
    # Check small tags (often used for disclosures)
    for small in soup.find_all('small'):
        small_text = small.get_text().lower()
        for keyword in ADVERTORIAL_DISCLOSURE_KEYWORDS:
            if keyword in small_text:
                return True
    
    return False


def check_text_heavy(soup: BeautifulSoup) -> bool:
    """Check if page has low image/text ratio (text-heavy, 2-6 images)."""
    # Count images
    images = soup.find_all('img')
    # Filter out tiny images (icons, etc.) - check for explicit dimensions
    substantial_images = 0
    for img in images:
        width = img.get('width', '')
        height = img.get('height', '')
        # Count if no size specified or if large enough
        if not width or not height or (width.isdigit() and int(width) > 100):
            substantial_images += 1
    
    # Advertorials typically have 2-6 images mixed with text
    # If word count is high and images are in this range, it's text-heavy
    word_count = count_words(soup)
    if word_count > 600 and 2 <= substantial_images <= 10:
        return True
    
    return False


def extract_headline(soup: BeautifulSoup) -> str:
    """Extract the main headline/H1 for advertorial pages."""
    # Try H1 first
    h1 = soup.find('h1')
    if h1 and hasattr(h1, 'get_text'):
        return h1.get_text().strip()
    
    # Try title tag
    title = soup.find('title')
    if title and hasattr(title, 'get_text'):
        return title.get_text().strip()
    
    # Try og:title meta
    og_title = soup.find('meta', property='og:title')
    if og_title and hasattr(og_title, 'attrs'):
        content = og_title.attrs.get('content', '')
        if content:
            return content.strip()
    
    return ""


def detect_collection_page(url: str, soup: BeautifulSoup) -> Tuple[bool, str, dict]:
    """
    Detect if page is a collection/category page showing multiple products.
    
    MANDATORY: Must have 5+ product links (primary signal)
    PLUS at least ONE of: collection keywords, layout classes, or URL indicators
    
    Returns:
        Tuple of (is_collection, collection_title, detection_signals)
    """
    detection_signals = {
        'product_links': 0,
        'collection_keywords': 0,
        'layout_classes': 0,
        'url_indicators': 0
    }
    
    product_links = count_product_links(soup)
    detection_signals['product_links'] = product_links
    
    # MANDATORY: Must have at least 5 product links
    if product_links < 5:
        return False, "", detection_signals
    
    # Count additional signals
    supporting_signals = 0
    
    collection_keywords = count_collection_keywords(soup)
    detection_signals['collection_keywords'] = collection_keywords
    if collection_keywords >= 2:
        supporting_signals += 1
    
    has_layout = check_collection_layout(soup)
    detection_signals['layout_classes'] = 1 if has_layout else 0
    if has_layout:
        supporting_signals += 1
    
    has_url_indicator = check_collection_url(url, soup)
    detection_signals['url_indicators'] = 1 if has_url_indicator else 0
    if has_url_indicator:
        supporting_signals += 1
    
    # Require product links + at least one supporting signal
    is_collection = supporting_signals >= 1
    collection_title = ""
    
    if is_collection:
        collection_title = extract_collection_title(soup)
    
    return is_collection, collection_title, detection_signals


def count_product_links(soup: BeautifulSoup) -> int:
    """Count product-like links or cards on the page."""
    count = 0
    
    for link in soup.find_all('a', href=True):
        href = link.get('href', '').lower()
        link_class = ' '.join(link.get('class', [])).lower()
        
        for pattern in PRODUCT_LINK_PATTERNS:
            if pattern in href or pattern in link_class:
                count += 1
                break
    
    for div in soup.find_all('div', class_=True):
        div_class = ' '.join(div.get('class', [])).lower()
        if any(pattern in div_class for pattern in ['product-card', 'item-card', 'product-item']):
            count += 1
    
    return count


def count_collection_keywords(soup: BeautifulSoup) -> int:
    """Count collection-related keywords in visible text. Non-destructive."""
    count = 0
    
    # Work on a copy to avoid mutating the original soup
    soup_copy = BeautifulSoup(str(soup), 'html.parser')
    for script in soup_copy(['script', 'style']):
        script.decompose()
    
    text = soup_copy.get_text().lower()
    
    for keyword in COLLECTION_TEXT_KEYWORDS:
        if keyword.lower() in text:
            count += 1
    
    return count


def check_collection_layout(soup: BeautifulSoup) -> bool:
    """Check for grid/gallery layout classes."""
    page_html = str(soup).lower()
    
    for layout_class in COLLECTION_LAYOUT_CLASSES:
        if layout_class in page_html:
            return True
    
    return False


def check_collection_url(url: str, soup: BeautifulSoup) -> bool:
    """Check URL and meta tags for collection indicators."""
    url_lower = url.lower()
    
    for keyword in COLLECTION_URL_KEYWORDS:
        if keyword in url_lower:
            return True
    
    for meta in soup.find_all('meta', content=True):
        content = meta.get('content', '').lower()
        for keyword in COLLECTION_URL_KEYWORDS:
            if keyword in content:
                return True
    
    return False


def extract_collection_title(soup: BeautifulSoup) -> str:
    """
    Extract meaningful title for collection page.
    Priority: H1 > H2 > Banner text with collection keywords
    """
    h1 = soup.find('h1')
    if h1:
        title = h1.get_text().strip()
        if title and len(title) > 0:
            return title
    
    h2 = soup.find('h2')
    if h2:
        title = h2.get_text().strip()
        if title and len(title) > 0:
            return title
    
    for div in soup.find_all(['div', 'section'], class_=True):
        div_class = ' '.join(div.get('class', [])).lower()
        if any(keyword in div_class for keyword in ['banner', 'header', 'hero', 'title', 'heading']):
            text = div.get_text().strip()
            if text and len(text) > 0 and len(text) < 100:
                for keyword in COLLECTION_TEXT_KEYWORDS:
                    if keyword in text.lower():
                        return text
    
    og_title = soup.find('meta', property='og:title')
    if og_title and og_title.get('content'):
        title = og_title['content'].strip()
        if title and len(title) > 0:
            return title
    
    title_tag = soup.find('title')
    if title_tag:
        title = title_tag.get_text().strip()
        if title and len(title) > 0:
            return title.split('|')[0].strip().split('-')[0].strip()
    
    return "Collection"
