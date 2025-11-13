"""
Printful Supplier Detection
Lightweight detector that scans HTML source for Printful indicators
"""

import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def detect_printful(html_content: str) -> bool:
    """
    Detect if a product page is sourced from Printful.
    
    Scans raw HTML for the text "printful" or "printiful" anywhere in the source (case-insensitive).
    
    Args:
        html_content: Raw HTML source code
        
    Returns:
        True if Printful is detected, False otherwise
    """
    if not html_content or len(html_content) < 20:
        return False
    
    # Convert to lowercase for case-insensitive search
    html_lower = html_content.lower()
    
    # Look for "printful" or "printiful" text anywhere
    if "printful" in html_lower or "printiful" in html_lower:
        logger.info("✅ Printful detected: 'printful' or 'printiful' found in HTML")
        return True
    
    return False


if __name__ == "__main__":
    """Test Printful detector"""
    
    print("=" * 80)
    print("Printful Detector Test")
    print("=" * 80)
    print()
    
    # Test case 1: Printful text found (correct spelling)
    test_html_1 = """
    <html>
        <head><title>Product Page</title></head>
        <body>
            <div>Powered by Printful</div>
        </body>
    </html>
    """
    result_1 = detect_printful(test_html_1)
    print(f"Test 1 (Printful correct spelling): {result_1} {'✅' if result_1 else '❌'}")
    print()
    
    # Test case 2: Printiful text found (alternative spelling)
    test_html_2 = """
    <html>
        <script>
            var supplier = "PRINTIFUL";
        </script>
    </html>
    """
    result_2 = detect_printful(test_html_2)
    print(f"Test 2 (PRINTIFUL alternative): {result_2} {'✅' if result_2 else '❌'}")
    print()
    
    # Test case 3: No Printful indicators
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
    result_3 = detect_printful(test_html_3)
    print(f"Test 3 (No Printful): {result_3} {'✅' if not result_3 else '❌'}")
    print()
    
    # Test case 4: Printful in URL
    test_html_4 = """
    <html>
        <body>
            <a href="https://www.printful.com/product/123">View on Printful</a>
        </body>
    </html>
    """
    result_4 = detect_printful(test_html_4)
    print(f"Test 4 (Printful in URL): {result_4} {'✅' if result_4 else '❌'}")
    print()
    
    # Test case 5: Mixed case
    test_html_5 = """
    <html>
        <footer>Supplier: PrInTfUl.com</footer>
    </html>
    """
    result_5 = detect_printful(test_html_5)
    print(f"Test 5 (Mixed case): {result_5} {'✅' if result_5 else '❌'}")
