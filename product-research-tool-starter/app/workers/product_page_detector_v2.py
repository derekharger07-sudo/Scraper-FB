"""
Product Page Detection V2 — Product-First Triage (Structural Approach)

This detector runs FIRST before survey and advertorial detection.
Only returns True on HIGH confidence structural signals (cart forms, JSON-LD, variants).
Returns False to defer to survey/advertorial detectors when uncertain.
"""

import re
import json
from typing import Optional, Dict, List, Tuple
from urllib.parse import urlparse


class ProductPageDetectorV2:
    """
    Structural product page detection using e-commerce platform patterns.
    Gentle and precise - only returns True on clear product page structure.
    """
    
    # Survey phrases (for pre-guard - same as survey detector)
    SURVEY_PHRASES = [
        "take our quiz", "personalized plan", "start quiz", "calculate your",
        "step 1 of", "next question", "take the quiz", "start assessment", "start the quiz"
    ]
    
    # Survey URL keywords (for pre-guard)
    SURVEY_URL_KEYWORDS = ["quiz", "assessment", "onboarding", "flow", "funnel"]
    
    # Editorial disclosure phrases (multilingual)
    EDITORIAL_DISCLOSURES = [
        "sponsored", "advertorial", "partner content", "paid post",
        "this is an advertisement", "brand story", "presented by"
    ]
    
    @staticmethod
    def detect(html_content: str, url: str) -> bool:
        """
        Main detection entry point.
        
        Args:
            html_content: Full HTML content
            url: Page URL
            
        Returns:
            True if HIGH confidence product page, False to defer to other detectors
        """
        if not html_content:
            return False
        
        html_lower = html_content.lower()
        
        # PASS 0: Fast Pre-Guards
        defer_reason = ProductPageDetectorV2._pre_guards(html_content, html_lower, url)
        if defer_reason:
            # print(f"  ⏭️  Product detector deferred: {defer_reason}")
            return False
        
        # Check if editorial-leaning (stricter thresholds)
        editorial_leaning = ProductPageDetectorV2._is_editorial_leaning(html_content, html_lower)
        
        # PASS 1: Structural Product Signals
        score, signals = ProductPageDetectorV2._structural_signals(html_content, html_lower)
        
        # PASS 2: Hard Defers (anti-patterns)
        defer_antipattern = ProductPageDetectorV2._hard_defers(html_content, html_lower, url, signals)
        if defer_antipattern:
            # print(f"  ⏭️  Product detector deferred: {defer_antipattern}")
            return False
        
        # Decision Logic
        has_p1 = signals.get('P1', 0) > 0  # Cart form
        has_p2 = signals.get('P2', 0) >= 5  # Full Product JSON-LD with offers
        has_p4 = signals.get('P4', 0) > 0  # Price-cart proximity
        
        # Path 1: Cart form + (Price proximity OR Product schema)
        if has_p1 and (has_p4 or has_p2):
            # print(f"  ✅ Product detected (Path 1): Cart form + price/schema")
            return True
        
        # Path 2: Full Product schema + (Cart form OR Price proximity)
        if has_p2 and (has_p1 or has_p4):
            # print(f"  ✅ Product detected (Path 2): Product schema + cart/price")
            return True
        
        # Path 3: High score fallback (only if not editorial-leaning)
        if score >= 10 and not editorial_leaning:
            # print(f"  ✅ Product detected (Path 3): High score {score}")
            return True
        
        # Defer to survey/advertorial detectors
        return False
    
    @staticmethod
    def _pre_guards(html_content: str, html_lower: str, url: str) -> Optional[str]:
        """Pass 0: Fast pre-guards to avoid false positives."""
        
        # Extract visible text (remove scripts/styles)
        visible_text = re.sub(r'<script[^>]*>.*?</script>', '', html_content, flags=re.DOTALL | re.IGNORECASE)
        visible_text = re.sub(r'<style[^>]*>.*?</style>', '', visible_text, flags=re.DOTALL | re.IGNORECASE)
        visible_text = re.sub(r'<[^>]+>', ' ', visible_text)
        visible_text_lower = visible_text.lower()
        
        # Guard 1: Survey phrases in visible text
        for phrase in ProductPageDetectorV2.SURVEY_PHRASES:
            if phrase in visible_text_lower:
                return f"Survey phrase detected: '{phrase}'"
        
        # Guard 2: Survey keywords in URL
        url_lower = url.lower() if url else ""
        for keyword in ProductPageDetectorV2.SURVEY_URL_KEYWORDS:
            if keyword in url_lower:
                return f"Survey URL keyword: '{keyword}'"
        
        return None
    
    @staticmethod
    def _is_editorial_leaning(html_content: str, html_lower: str) -> bool:
        """Check if page has editorial shell characteristics."""
        
        # Check for <article> tag
        has_article = bool(re.search(r'<article[^>]*>', html_lower))
        
        # Count visible words (rough estimate)
        visible_text = re.sub(r'<[^>]+>', ' ', html_content)
        word_count = len(visible_text.split())
        
        # Check for byline/date patterns
        has_byline = bool(re.search(r'by\s+[A-Z][a-z]+\s+[A-Z][a-z]+', html_content))
        
        # Editorial if: article tag + high word count OR byline present
        if has_article and word_count >= 600:
            return True
        if has_byline:
            return True
        
        return False
    
    @staticmethod
    def _structural_signals(html_content: str, html_lower: str) -> Tuple[int, Dict[str, int]]:
        """Pass 1: Detect structural product signals with scoring."""
        
        score = 0
        signals = {}
        
        # P1: Cart form targeting native cart endpoints (+5, max +7)
        cart_score = 0
        
        # Shopify patterns
        if re.search(r'action[^>]*="/cart/add"', html_lower) or \
           re.search(r'<button[^>]*name="add"', html_lower) or \
           re.search(r'<input[^>]*name="id"[^>]*type="hidden"', html_lower):
            cart_score += 5
        
        # WooCommerce patterns
        if re.search(r'class="single_add_to_cart_button"', html_lower) or \
           re.search(r'<form[^>]*class="cart"', html_lower) or \
           re.search(r'wc-ajax=add_to_cart', html_lower):
            cart_score += 5
        
        # BigCommerce/Magento patterns
        if re.search(r'data-product-id=', html_lower) or \
           re.search(r'action="[^"]*add-to-cart', html_lower):
            cart_score += 5
        
        signals['P1'] = min(cart_score, 7)
        score += signals['P1']
        
        # P2: Product JSON-LD with real offers (+5 if full, +3 if partial)
        jsonld_score = ProductPageDetectorV2._detect_product_jsonld(html_content)
        signals['P2'] = jsonld_score
        score += jsonld_score
        
        # P3: Variant/option selectors (+2)
        if (re.search(r'<select[^>]*name="[^"]*size', html_lower) or \
            re.search(r'<select[^>]*name="[^"]*color', html_lower) or \
            re.search(r'data-variant-id=', html_lower)) and \
           (re.search(r'data-product-id=', html_lower) or re.search(r'name="id"', html_lower)):
            signals['P3'] = 2
            score += 2
        
        # P4: Price-Cart proximity (+3)
        # Look for price patterns near cart/purchase keywords
        if ProductPageDetectorV2._price_cart_proximity(html_content):
            signals['P4'] = 3
            score += 3
        
        # S1: Quantity input (+1)
        if re.search(r'<input[^>]*type="number"[^>]*name="[^"]*quantity', html_lower) or \
           re.search(r'<input[^>]*name="quantity"', html_lower):
            signals['S1'] = 1
            score += 1
        
        # S2: Shipping/returns block (+1)
        if re.search(r'(shipping|returns|warranty)[^<]{0,50}(policy|info|details)', html_lower):
            signals['S2'] = 1
            score += 1
        
        # S3: Product media gallery (+1)
        if re.search(r'(product-gallery|product-images|thumbnails|zoom)', html_lower):
            signals['S3'] = 1
            score += 1
        
        # S4: Stock state (+1)
        if re.search(r'(in stock|out of stock|only \d+ left|available|unavailable)', html_lower):
            signals['S4'] = 1
            score += 1
        
        # F1: Shopify fingerprints (+2)
        if re.search(r'shopify', html_lower) and \
           (re.search(r'ShopifyAnalytics', html_content) or \
            re.search(r'shopify-payment-button', html_lower)):
            signals['F1'] = 2
            score += 2
        
        # F2: WooCommerce fingerprints (+2)
        if re.search(r'woocommerce', html_lower) and \
           re.search(r'class="[^"]*woocommerce-Price-amount', html_lower):
            signals['F2'] = 2
            score += 2
        
        # F3: Other platform markers (+1)
        if re.search(r'(bigcommerce|magento|squarespace-commerce)', html_lower):
            signals['F3'] = 1
            score += 1
        
        return score, signals
    
    @staticmethod
    def _detect_product_jsonld(html_content: str) -> int:
        """Detect Product JSON-LD schema and score it."""
        
        # Find all JSON-LD blocks
        jsonld_pattern = r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>'
        matches = re.findall(jsonld_pattern, html_content, re.DOTALL | re.IGNORECASE)
        
        for match in matches:
            try:
                data = json.loads(match)
                
                # Handle @graph format
                if isinstance(data, dict) and '@graph' in data:
                    for item in data['@graph']:
                        if item.get('@type') == 'Product':
                            # Check for offers with price
                            offers = item.get('offers')
                            if offers and (offers.get('price') or offers.get('priceCurrency')):
                                return 5  # Full Product with offers
                            return 3  # Product without offers
                
                # Handle direct Product format
                if isinstance(data, dict) and data.get('@type') == 'Product':
                    offers = data.get('offers')
                    if offers and (offers.get('price') or offers.get('priceCurrency')):
                        return 5  # Full Product with offers
                    return 3  # Product without offers
                    
            except (json.JSONDecodeError, AttributeError, TypeError):
                continue
        
        return 0
    
    @staticmethod
    def _price_cart_proximity(html_content: str) -> bool:
        """Check if price tokens appear near cart/purchase elements."""
        
        # Look for price patterns (currency symbols + numbers)
        price_pattern = r'([$€£¥]\s*\d+[.,]?\d*|\d+[.,]?\d*\s*[$€£¥])'
        
        # Look for cart/purchase keywords
        cart_keywords = ['add to cart', 'add to bag', 'buy now', 'purchase', 'checkout']
        
        # Simple heuristic: if both exist in HTML, assume proximity
        # (More sophisticated DOM-based proximity check would require parsing)
        has_price = bool(re.search(price_pattern, html_content))
        has_cart = any(keyword in html_content.lower() for keyword in cart_keywords)
        
        return has_price and has_cart
    
    @staticmethod
    def _hard_defers(html_content: str, html_lower: str, url: str, signals: Dict) -> Optional[str]:
        """Pass 2: Hard defers (anti-patterns that force deferral)."""
        
        # Check if we have strong product structure signals
        has_strong_structure = signals.get('P1', 0) > 0 or signals.get('P2', 0) >= 5
        
        # G1: CTA-only without structure
        has_cta = bool(re.search(r'(buy|shop|order|claim)[\s\w]*now', html_lower))
        has_any_structure = has_strong_structure or signals.get('P4', 0) > 0
        
        if has_cta and not has_any_structure:
            return "CTA-only without cart structure"
        
        # G2: External-merchant concentration
        # (Simplified - check for affiliate link patterns)
        # ⚠️ ONLY defer if we DON'T have strong product structure (cart/schema)
        if not has_strong_structure:
            affiliate_patterns = [
                r'awin1\.com', r'impact\.com', r'rakuten', r'shareasale\.com',
                r'clickbank\.net', r'go\.[^/]+/track'
            ]
            affiliate_count = sum(1 for pattern in affiliate_patterns if re.search(pattern, html_lower))
            
            if affiliate_count >= 2:
                return "High affiliate link concentration"
        
        # G3: Collection/grid context
        # Look for multiple product cards (only defer if no strong structure)
        if not has_strong_structure:
            product_card_indicators = len(re.findall(r'class="[^"]*product-card', html_lower))
            if product_card_indicators >= 3:
                return "Multiple product cards detected (collection page)"
        
        # G4: Editorial disclosure (only defer if no strong structure)
        visible_text = re.sub(r'<[^>]+>', ' ', html_content)
        visible_lower = visible_text.lower()
        
        if not has_strong_structure:
            for disclosure in ProductPageDetectorV2.EDITORIAL_DISCLOSURES:
                if disclosure in visible_lower:
                    return f"Editorial disclosure: '{disclosure}'"
        
        # G5: Long editorial shell without strong structure
        # (This one already checks for P1/P2, so it's fine as-is)
        word_count = len(visible_text.split())
        has_article = bool(re.search(r'<article[^>]*>', html_lower))
        
        if word_count >= 600 and has_article and not has_strong_structure:
            return "Long editorial content without product structure"
        
        return None
