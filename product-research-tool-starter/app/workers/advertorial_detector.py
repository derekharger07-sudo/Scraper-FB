"""
Advertorial Detection Module

Detects if a landing page is an advertorial (sponsored content that mimics editorial articles).
Only runs when both product_page and survey_page detection return null.
"""

import re
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse


class AdvertorialDetector:
    """
    Three-pass advertorial detection system with heuristic scoring.
    Returns: advertorial_label, score_total, signals, merchant_domains, explanation
    """
    
    # Multilingual disclosure lexicon
    DISCLOSURE_PHRASES = {
        'en': ['sponsored', 'paid post', 'partner content', 'brand story', 'advertisement', 
               'advertorial', 'in partnership with', 'presented by'],
        'es': ['patrocinado', 'contenido patrocinado', 'en colaboración con', 'publicidad'],
        'fr': ['sponsorisé', 'contenu sponsorisé', 'en partenariat avec', 'publicité'],
        'de': ['gesponsert', 'gesponserter beitrag', 'in partnerschaft mit', 'werbung'],
        'it': ['sponsorizzato', 'contenuto sponsorizzato', 'in collaborazione con', 'pubblicità'],
        'pt': ['patrocinado', 'conteúdo patrocinado', 'em parceria com', 'publicidade'],
        'nl': ['gesponsord', 'gesponsorde content', 'in samenwerking met', 'advertentie'],
        'sv': ['sponsrat', 'annonse'],
        'no': ['sponset', 'annonse'],
        'da': ['sponsoreret', 'annonce'],
        'fi': ['kaupallinen yhteistyö', 'mainos'],
        'pl': ['materiał sponsorowany', 'reklama', 'we współpracy z'],
        'ru': ['спонсируемый', 'рекламный материал', 'при поддержке'],
        'ar': ['محتوى برعاية', 'إعلان', 'بالشراكة مع'],
        'zh': ['赞助', '广告', '合作推广']
    }
    
    # CTA keywords
    CTA_KEYWORDS = [
        'buy now', 'shop now', 'get yours', 'try', 'claim', 'learn more',
        'order', 'check price', 'see offer', 'add to cart', 'purchase'
    ]
    
    # Affiliate/redirect hosts
    AFFILIATE_HOSTS = [
        'awin1.com', 'impact.com', 'rakuten', 'linksynergy', 'shareasale.com',
        'cj.com', 'clickbank.net', 'digistore24', 'hop.clickbank.net',
        'lktr.se', 'giddyup.io', 'go2cloud', 't.productlink.io', 'dpam.link'
    ]
    
    # Affiliate URL parameters
    AFFILIATE_PARAMS = ['aff=', 'affiliate=', 'ref=', 'ref_=', 'tag=', 'coupon=', 'rd_param=']
    
    # Coupon/price/urgency keywords
    URGENCY_KEYWORDS = [
        '% off', '$', 'use code', 'expires', 'ends today', 'limited time',
        'free shipping', 'new customer', 'discount', 'sale'
    ]
    
    # Listicle/editorial hybrid patterns
    LISTICLE_PATTERNS = [
        r'top \d+ reasons', r'how .+ changed my', r'we tried .+—here', 
        r'doctor explains', r'expert explains'
    ]
    
    @staticmethod
    def detect(html_content: str, url: str) -> Dict:
        """
        Main detection entry point.
        
        Args:
            html_content: Full HTML content of the page
            url: Page URL
            
        Returns:
            Dict with: advertorial_label, score_total, signals, merchant_domains, explanation
        """
        if not html_content or len(html_content) < 300:
            return {
                'advertorial_label': 'not_advertorial',
                'score_total': 0,
                'signals': [],
                'merchant_domains': [],
                'explanation': 'Insufficient content for analysis'
            }
        
        # Pass 0: DOM prep
        dom_data = AdvertorialDetector._prepare_dom(html_content, url)
        
        # Pass 1: Heuristic scoring
        score, signals, merchant_domains = AdvertorialDetector._heuristic_scoring(dom_data)
        
        # Pass 1.5: Guardrails
        score, signals = AdvertorialDetector._apply_guardrails(score, signals, dom_data)
        
        # Early exit if score too low
        if score < 6:
            return {
                'advertorial_label': 'not_advertorial',
                'score_total': score,
                'signals': signals,
                'merchant_domains': merchant_domains,
                'explanation': 'No strong advertorial signals detected'
            }
        
        # Pass 2: Borderline adjudication (only for scores 6-8)
        if 6 <= score <= 8:
            score, signals = AdvertorialDetector._borderline_adjudication(
                score, signals, dom_data, merchant_domains
            )
        
        # Final classification
        if score >= 9:
            label = 'advertorial'
            explanation = 'Strong advertorial signals: sponsored disclosure, CTAs, and affiliate links'
        elif 6 <= score <= 8:
            label = 'likely_advertorial'
            explanation = 'Multiple advertorial indicators detected'
        else:
            label = 'not_advertorial'
            explanation = 'Insufficient advertorial signals'
        
        return {
            'advertorial_label': label,
            'score_total': score,
            'signals': signals,
            'merchant_domains': merchant_domains,
            'explanation': explanation
        }
    
    @staticmethod
    def _prepare_dom(html_content: str, url: str) -> Dict:
        """Pass 0: Extract and normalize DOM data."""
        # Remove scripts and styles
        visible_text = re.sub(r'<script[^>]*>.*?</script>', '', html_content, flags=re.DOTALL | re.IGNORECASE)
        visible_text = re.sub(r'<style[^>]*>.*?</style>', '', visible_text, flags=re.DOTALL | re.IGNORECASE)
        visible_text = re.sub(r'<[^>]+>', ' ', visible_text)
        visible_text = re.sub(r'\s+', ' ', visible_text).strip()
        
        # Extract headings
        headings = []
        for tag in ['h1', 'h2', 'h3', 'h4']:
            pattern = f'<{tag}[^>]*>(.*?)</{tag}>'
            matches = re.findall(pattern, html_content, re.IGNORECASE | re.DOTALL)
            headings.extend([re.sub(r'<[^>]+>', '', m).strip() for m in matches])
        
        # Extract links
        link_pattern = r'<a[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>'
        links = re.findall(link_pattern, html_content, re.IGNORECASE | re.DOTALL)
        
        # Count words and paragraphs
        word_count = len(visible_text.split())
        paragraph_count = html_content.lower().count('<p')
        
        # Detect language (simple heuristic)
        lang = AdvertorialDetector._detect_language(visible_text)
        
        # Check for article tag
        has_article_tag = bool(re.search(r'<article[^>]*>', html_content, re.IGNORECASE))
        
        # Check for byline/date
        has_byline = bool(re.search(r'by\s+[A-Z][a-z]+\s+[A-Z][a-z]+', visible_text))
        
        # Check for share widgets
        has_share_widget = bool(re.search(r'(addthis|sharethis|socialwarfare|addtoany)', html_content, re.IGNORECASE))
        
        # Check for comments
        has_comments = bool(re.search(r'(disqus|fb-comments|comment-form)', html_content, re.IGNORECASE))
        
        return {
            'visible_text': visible_text,
            'visible_text_lower': visible_text.lower(),
            'headings': headings,
            'links': links,
            'word_count': word_count,
            'paragraph_count': paragraph_count,
            'lang': lang,
            'has_article_tag': has_article_tag,
            'has_byline': has_byline,
            'has_share_widget': has_share_widget,
            'has_comments': has_comments,
            'html_lower': html_content.lower(),
            'url': url
        }
    
    @staticmethod
    def _detect_language(text: str) -> str:
        """Simple language detection based on common words."""
        text_lower = text.lower()[:1000]  # Sample first 1000 chars
        
        # Check for common words in each language
        if any(word in text_lower for word in ['the', 'and', 'this', 'that']):
            return 'en'
        elif any(word in text_lower for word in ['el', 'la', 'los', 'las', 'de']):
            return 'es'
        elif any(word in text_lower for word in ['le', 'la', 'les', 'de', 'et']):
            return 'fr'
        elif any(word in text_lower for word in ['der', 'die', 'das', 'und']):
            return 'de'
        else:
            return 'en'  # Default to English
    
    @staticmethod
    def _heuristic_scoring(dom_data: Dict) -> Tuple[int, List[Dict], List[str]]:
        """Pass 1: Compute heuristic score based on features."""
        score = 0
        signals = []
        merchant_domains = []
        
        # A) Article scaffolding (+2 each; max +4)
        scaffolding_score = 0
        if dom_data['has_article_tag'] and dom_data['word_count'] >= 600 and dom_data['paragraph_count'] >= 8:
            scaffolding_score += 2
            signals.append({
                'id': 'article_scaffolding',
                'weight': 2,
                'evidence': f"<article> tag with {dom_data['word_count']} words and {dom_data['paragraph_count']} paragraphs"
            })
        
        if dom_data['has_byline']:
            scaffolding_score += 2
            signals.append({
                'id': 'byline_present',
                'weight': 2,
                'evidence': 'Byline detected near H1'
            })
        
        if dom_data['has_share_widget']:
            scaffolding_score = min(scaffolding_score + 2, 4)
            signals.append({
                'id': 'share_widget',
                'weight': 2,
                'evidence': 'Share block present (AddThis/ShareThis)'
            })
        
        if dom_data['has_comments']:
            scaffolding_score = min(scaffolding_score + 2, 4)
            signals.append({
                'id': 'comments_widget',
                'weight': 2,
                'evidence': 'Comments widget present (Disqus/FB)'
            })
        
        score += min(scaffolding_score, 4)
        
        # B) Sponsored/paid disclosures (hard signal)
        disclosure_phrases = AdvertorialDetector.DISCLOSURE_PHRASES.get(dom_data['lang'], 
                                                                        AdvertorialDetector.DISCLOSURE_PHRASES['en'])
        for phrase in disclosure_phrases:
            if phrase in dom_data['visible_text_lower']:
                # Check if it's in header/top area (first 500 chars)
                if phrase in dom_data['visible_text_lower'][:500]:
                    score += 6
                    signals.append({
                        'id': 'disclosure_header',
                        'weight': 6,
                        'evidence': f"Disclosure phrase '{phrase}' found in header"
                    })
                    break
                else:
                    score += 4
                    signals.append({
                        'id': 'disclosure_inline',
                        'weight': 4,
                        'evidence': f"Disclosure phrase '{phrase}' found inline"
                    })
                    break
        
        # C) Affiliate/redirect patterns
        affiliate_count = 0
        for href, anchor in dom_data['links']:
            # Check affiliate hosts
            for aff_host in AdvertorialDetector.AFFILIATE_HOSTS:
                if aff_host in href.lower():
                    affiliate_count += 1
                    domain = AdvertorialDetector._extract_domain(href)
                    if domain and domain not in merchant_domains:
                        merchant_domains.append(domain)
                    break
            
            # Check affiliate params
            for param in AdvertorialDetector.AFFILIATE_PARAMS:
                if param in href.lower():
                    affiliate_count += 1
                    domain = AdvertorialDetector._extract_domain(href)
                    if domain and domain not in merchant_domains:
                        merchant_domains.append(domain)
                    break
        
        if affiliate_count > 0:
            affiliate_score = min(affiliate_count, 5)
            score += affiliate_score
            signals.append({
                'id': 'affiliate_links',
                'weight': affiliate_score,
                'evidence': f"{affiliate_count} affiliate/redirect links found"
            })
            
            # Concentration bonus
            if len(merchant_domains) > 0:
                total_outbound = len([h for h, _ in dom_data['links'] if AdvertorialDetector._is_external(h, dom_data['url'])])
                if total_outbound > 0:
                    concentration = len([h for h, _ in dom_data['links'] if merchant_domains[0] in h]) / total_outbound
                    if concentration >= 0.8:
                        score += 5
                        signals.append({
                            'id': 'merchant_concentration_high',
                            'weight': 5,
                            'evidence': f"80%+ links point to {merchant_domains[0]}"
                        })
                    elif concentration >= 0.6:
                        score += 3
                        signals.append({
                            'id': 'merchant_concentration_medium',
                            'weight': 3,
                            'evidence': f"60%+ links point to {merchant_domains[0]}"
                        })
        
        # D) CTA density & placement
        cta_count = 0
        for keyword in AdvertorialDetector.CTA_KEYWORDS:
            cta_count += dom_data['visible_text_lower'].count(keyword)
        
        if cta_count >= 5:
            score += 5
            signals.append({
                'id': 'cta_density_high',
                'weight': 5,
                'evidence': f"{cta_count} CTAs found (high density)"
            })
        elif cta_count >= 3:
            score += 3
            signals.append({
                'id': 'cta_density_medium',
                'weight': 3,
                'evidence': f"{cta_count} CTAs found"
            })
        
        # E) Brand/domain mismatch
        page_domain = AdvertorialDetector._extract_domain(dom_data['url'])
        brand_mentions = {}
        words = dom_data['visible_text'].split()
        for i, word in enumerate(words):
            if word[0].isupper() and len(word) > 3:
                brand_mentions[word] = brand_mentions.get(word, 0) + 1
        
        for brand, count in brand_mentions.items():
            if count >= 10 and page_domain and brand.lower() not in page_domain.lower():
                score += 3
                signals.append({
                    'id': 'brand_mismatch',
                    'weight': 3,
                    'evidence': f"Brand '{brand}' mentioned {count} times, differs from domain"
                })
                break
        
        # F) Coupon/price/urgency lexicon
        urgency_count = 0
        for keyword in AdvertorialDetector.URGENCY_KEYWORDS:
            urgency_count += dom_data['visible_text_lower'].count(keyword)
        
        if urgency_count >= 3:
            score += 3
            signals.append({
                'id': 'urgency_keywords',
                'weight': 3,
                'evidence': f"{urgency_count} urgency/coupon keywords found"
            })
        elif urgency_count > 0:
            score += 1
            signals.append({
                'id': 'urgency_keywords_low',
                'weight': 1,
                'evidence': f"{urgency_count} urgency/coupon keywords found"
            })
        
        # G) Listicle/hybrid patterns
        listicle_matches = 0
        for pattern in AdvertorialDetector.LISTICLE_PATTERNS:
            if re.search(pattern, dom_data['visible_text_lower']):
                listicle_matches += 1
        
        if listicle_matches > 0:
            score += 2
            signals.append({
                'id': 'listicle_pattern',
                'weight': 2,
                'evidence': f"{listicle_matches} listicle/editorial patterns found"
            })
        
        # H) "As seen on" or "Before/After"
        if re.search(r'(as seen on|featured in)', dom_data['visible_text_lower']):
            score += 1
            signals.append({
                'id': 'as_seen_on',
                'weight': 1,
                'evidence': 'Trust strip detected (as seen on / featured in)'
            })
        
        if re.search(r'(before.*after|before & after)', dom_data['visible_text_lower']):
            score += 2
            signals.append({
                'id': 'before_after',
                'weight': 2,
                'evidence': 'Before/after pattern detected'
            })
        
        # I) Structured data (JSON-LD)
        if re.search(r'application/ld\+json.*sponsor', dom_data['html_lower'], re.DOTALL):
            score += 2
            signals.append({
                'id': 'structured_data_sponsor',
                'weight': 2,
                'evidence': 'JSON-LD schema with sponsor field'
            })
        
        # J) Content-recommendation scripts
        if re.search(r'(taboola|outbrain)', dom_data['html_lower']):
            score += 1
            signals.append({
                'id': 'content_recommendation',
                'weight': 1,
                'evidence': 'Taboola/Outbrain widget detected'
            })
        
        return score, signals, merchant_domains
    
    @staticmethod
    def _apply_guardrails(score: int, signals: List[Dict], dom_data: Dict) -> Tuple[int, List[Dict]]:
        """Pass 1.5: Apply negative scores to reduce false positives."""
        
        # Check for pure news/editorial without CTAs
        has_cta_signal = any(s['id'].startswith('cta_') for s in signals)
        has_affiliate_signal = any(s['id'].startswith('affiliate_') for s in signals)
        
        if not has_cta_signal and not has_affiliate_signal:
            # Check for internal link dominance
            external_links = [h for h, _ in dom_data['links'] if AdvertorialDetector._is_external(h, dom_data['url'])]
            internal_links = [h for h, _ in dom_data['links'] if not AdvertorialDetector._is_external(h, dom_data['url'])]
            
            if len(internal_links) > len(external_links) * 2:
                score -= 3
                signals.append({
                    'id': 'editorial_cues',
                    'weight': -3,
                    'evidence': 'Pure editorial content (many internal links, no CTAs)'
                })
        
        # Check for category/home pages
        if re.search(r'(grid|card|excerpt|post-list)', dom_data['html_lower']) and dom_data['word_count'] < 400:
            score -= 4
            signals.append({
                'id': 'category_page',
                'weight': -4,
                'evidence': 'Category/home page pattern detected'
            })
        
        # Check for developer/docs patterns
        if re.search(r'(<code|<pre|```)', dom_data['html_lower']) and dom_data['word_count'] > 500:
            code_blocks = len(re.findall(r'(<code|<pre)', dom_data['html_lower']))
            if code_blocks > 3 and not has_cta_signal:
                score -= 3
                signals.append({
                    'id': 'documentation_page',
                    'weight': -3,
                    'evidence': f'{code_blocks} code blocks, likely documentation'
                })
        
        return score, signals
    
    @staticmethod
    def _borderline_adjudication(score: int, signals: List[Dict], dom_data: Dict, 
                                  merchant_domains: List[str]) -> Tuple[int, List[Dict]]:
        """Pass 2: Borderline adjudication for scores 6-8."""
        
        # Check for byline proximity to brand mention
        if dom_data['has_byline']:
            first_500 = dom_data['visible_text'][:500]
            disclosure_phrases = AdvertorialDetector.DISCLOSURE_PHRASES.get(dom_data['lang'], 
                                                                            AdvertorialDetector.DISCLOSURE_PHRASES['en'])
            for phrase in disclosure_phrases:
                if phrase in first_500.lower():
                    score += 2
                    signals.append({
                        'id': 'byline_sponsor_proximity',
                        'weight': 2,
                        'evidence': 'Byline area contains sponsor mention'
                    })
                    break
        
        # Check merchant link concentration (simplified - no actual fetching)
        if len(merchant_domains) > 0:
            external_links = [h for h, _ in dom_data['links'] if AdvertorialDetector._is_external(h, dom_data['url'])]
            merchant_links = [h for h in external_links if any(m in h for m in merchant_domains)]
            
            if len(external_links) >= 5 and len(merchant_links) >= 3:
                score += 2
                signals.append({
                    'id': 'link_flow_concentration',
                    'weight': 2,
                    'evidence': f'{len(merchant_links)}/{len(external_links)} external links point to merchant'
                })
        
        return score, signals
    
    @staticmethod
    def _extract_domain(url: str) -> Optional[str]:
        """Extract registrable domain from URL."""
        try:
            parsed = urlparse(url)
            domain = parsed.netloc or parsed.path.split('/')[0]
            domain = domain.replace('www.', '')
            return domain if domain else None
        except:
            return None
    
    @staticmethod
    def _is_external(link_url: str, page_url: str) -> bool:
        """Check if a link is external to the page domain."""
        page_domain = AdvertorialDetector._extract_domain(page_url)
        link_domain = AdvertorialDetector._extract_domain(link_url)
        
        if not link_domain or not page_domain:
            return False
        
        return link_domain != page_domain
