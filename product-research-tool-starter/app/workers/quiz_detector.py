"""
Quiz and Onboarding Funnel Detection Module

Detects when a landing page is a quiz or onboarding funnel instead of a traditional product page.
Uses multiple signals: URL patterns, visible text, script names, and page structure.
"""

import re
from typing import Tuple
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


def detect_quiz_page(url: str, html: str) -> Tuple[bool, str, dict]:
    """
    Detect if a landing page is a quiz or onboarding funnel.
    
    Args:
        url: Landing page URL
        html: HTML content of the page
    
    Returns:
        Tuple of (is_quiz, page_type, detection_details)
        - is_quiz: True if quiz/funnel detected
        - page_type: "quiz_page" or "product_page"
        - detection_details: Dict with detection signals for debugging
    """
    soup = BeautifulSoup(html, 'html.parser')
    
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
