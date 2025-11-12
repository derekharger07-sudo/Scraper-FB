"""
CJ Dropshipping Detection
Lightweight detector that scans HTML source for CJ Dropshipping indicators
"""

import re
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def detect_cj_dropshipping(html_content: str) -> bool:
    """
    Detect if a product page is sourced from CJ Dropshipping.
    
    Scans raw HTML for:
    1. The text "cjdropshipping" anywhere in the source
    2. SKU patterns like "sku":"CJ..." (e.g., "CJYD254124101AZ")
    
    Args:
        html_content: Raw HTML source code
        
    Returns:
        True if CJ Dropshipping is detected, False otherwise
    """
    if not html_content or len(html_content) < 100:
        return False
    
    # Convert to lowercase for case-insensitive search
    html_lower = html_content.lower()
    
    # Check 1: Look for "cjdropshipping" text anywhere
    if "cjdropshipping" in html_lower:
        logger.info("✅ CJ Dropshipping detected: 'cjdropshipping' found in HTML")
        return True
    
    # Check 2: Look for SKU pattern "sku":"CJ..." (case-insensitive)
    # Matches patterns like:
    # - "sku":"CJYD254124101AZ"
    # - "sku": "CJ1234567890"
    # - 'sku':'CJABCDEF123'
    sku_pattern = r'["\']sku["\']\s*:\s*["\']CJ[A-Z0-9]+["\']'
    if re.search(sku_pattern, html_content, re.IGNORECASE):
        logger.info("✅ CJ Dropshipping detected: SKU pattern 'CJ...' found in HTML")
        return True
    
    return False


if __name__ == "__main__":
    """Test CJ Dropshipping detector"""
    
    print("=" * 80)
    print("CJ Dropshipping Detector Test")
    print("=" * 80)
    print()
    
    # Test case 1: CJ text found
    test_html_1 = """
    <html>
        <head><title>Product Page</title></head>
        <body>
            <div>Powered by CJDropshipping</div>
        </body>
    </html>
    """
    result_1 = detect_cj_dropshipping(test_html_1)
    print(f"Test 1 (CJ text): {result_1} {'✅' if result_1 else '❌'}")
    print()
    
    # Test case 2: SKU pattern found
    test_html_2 = """
    <html>
        <script>
            var product = {
                "name": "Test Product",
                "sku": "CJYD254124101AZ",
                "price": 29.99
            };
        </script>
    </html>
    """
    result_2 = detect_cj_dropshipping(test_html_2)
    print(f"Test 2 (SKU pattern): {result_2} {'✅' if result_2 else '❌'}")
    print()
    
    # Test case 3: No CJ indicators
    test_html_3 = """
    <html>
        <head><title>Product Page</title></head>
        <body>
            <div class="product">
                <h1>Regular Product</h1>
                <p>SKU: ABC123456</p>
            </div>
        </body>
    </html>
    """
    result_3 = detect_cj_dropshipping(test_html_3)
    print(f"Test 3 (No CJ): {result_3} {'✅' if not result_3 else '❌'}")
    print()
    
    # Test case 4: CJ in different case
    test_html_4 = """
    <html>
        <body>
            <footer>Supplier: CjDropShipping.com</footer>
        </body>
    </html>
    """
    result_4 = detect_cj_dropshipping(test_html_4)
    print(f"Test 4 (Mixed case): {result_4} {'✅' if result_4 else '❌'}")
