"""
Page Classification Module

Detects landing page types: product pages, quiz/funnel pages, or collection/category pages.
Uses multiple signals: URL patterns, visible text, scripts, page structure, and layout.
"""

import re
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


def detect_page_type(url: str, html: str) -> Tuple[str, str, dict]:
    """
    Classify landing page as product, quiz, or collection page.
    
    Args:
        url: Landing page URL
        html: HTML content of the page
    
    Returns:
        Tuple of (page_type, collection_title, detection_details)
        - page_type: "product_page", "quiz_page", or "collection_page"
        - collection_title: Extracted title for collection pages, empty string otherwise
        - detection_details: Dict with detection signals for debugging
    """
    soup = BeautifulSoup(html, 'html.parser')
    
    is_collection, collection_title, collection_signals = detect_collection_page(url, soup)
    if is_collection:
        return "collection_page", collection_title, collection_signals
    
    is_quiz, quiz_signals = detect_quiz_funnel(url, soup)
    if is_quiz:
        return "quiz_page", "", quiz_signals
    
    return "product_page", "", {}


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
    """Check visible text and buttons for quiz-related phrases."""
    count = 0
    
    for script in soup(['script', 'style']):
        script.decompose()
    
    text = soup.get_text().lower()
    
    for pattern in VISIBLE_TEXT_PATTERNS:
        if pattern.lower() in text:
            count += 1
    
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
    """Count collection-related keywords in visible text."""
    count = 0
    
    for script in soup(['script', 'style']):
        script.decompose()
    
    text = soup.get_text().lower()
    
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
